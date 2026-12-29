"""Tests of the chain on made-up files. Exit code 1 if any check fails.

    python3 test/run_tests.py [--code <folder with run_all.py>] [--checks out/checks.txt]

Checks (each prints its pair of numbers):
  T1 the switches that the paper states have the paper's values (paper_facts.json, not code/);
  T2 the panel of code/ equals, cell by cell, the plain panel of test/reference.py (small and large made-up files);
  T3 rows before and after the drops of singletons and all-zero groups, counted here independently;
  T4 coefficient and clustered SE equal those of statsmodels' Poisson GLM with full dummy sets (small file);
  T5 percent effect and rate ratio follow from the statsmodels coefficient;
  T6 on the large file the estimate lies near the effect planted by the generator, with its sign.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from reference import reference_panel, FACTS  # noqa: E402

RESULTS = []


def check(name, ok, detail):
    RESULTS.append((name, bool(ok), detail))
    print("%s %s: %s" % ("PASS" if ok else "FAIL", name, detail))


def fake(name, creators, series, seed):
    d = os.path.join(HERE, name)
    if not os.path.exists(os.path.join(d, "TRUTH.json")):
        subprocess.run([sys.executable, os.path.join(HERE, "make_fake.py"), d, "--creators", str(creators),
                        "--series", str(series), "--seed", str(seed)], check=True, stdout=subprocess.DEVNULL)
    return d


def run(code, inputs, out, sets):
    cmd = [sys.executable, os.path.join(code, "run_all.py"), inputs, "--out", out, "--write-panel"]
    for s in sets:
        cmd += ["--set", s]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return None, None, r.stderr[-400:]
    return json.load(open(os.path.join(out, "main.json"))), pd.read_csv(os.path.join(out, "panel.csv.gz"), dtype={"user_id": str}), ""


def drops(df, y):
    keep = pd.Series(True, index=df.index)
    while True:
        before = keep.sum()
        for g in ("user_id", "fe2"):
            sub = df[keep]
            n = sub.groupby(g)[y].transform("size")
            t = sub.groupby(g)[y].transform("sum")
            keep.loc[sub.index[(n == 1) | (t == 0)]] = False
        if keep.sum() == before:
            return df[keep]


def panel_compare(tag, ours, ref):
    if ours is None:
        check("T2 panel " + tag, False, "code did not run")
        return
    o = {(r.user_id, r.month): (r.posts, r.nonai_posts, r.illustrator, r.main_ip, r.after)
         for r in ours.itertuples(index=False)}
    diff = sum(1 for k in set(o) | set(ref) if o.get(k) != ref.get(k))
    check("T2 panel " + tag, diff == 0, "cells ours %d, reference %d, cells that differ %d" % (len(o), len(ref), diff))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default=os.path.join(os.path.dirname(HERE), "code"))
    ap.add_argument("--checks", default=None)
    a = ap.parse_args()
    small = fake("fake_small", 500, 12, 2)
    large = fake("fake_large", 15000, 30, 1)
    tmp = tempfile.mkdtemp(prefix="t5171-", dir=HERE)

    st = json.load(open(os.path.join(a.code, "settings.json")))
    for k in ("sample_start", "sample_end", "launch_month", "min_creators_per_ip"):
        check("T1 setting " + k, st[k] == FACTS[k], "settings %s, paper %s" % (st[k], FACTS[k]))
    check("T1 setting illustrator rule", st["illustrator_share_strictly_above"] == 0.5, "strictly above %s" % st["illustrator_share_strictly_above"])

    # small file, 10 creators per IP so that it has several clusters
    res_s, pan_s, err = run(a.code, small, os.path.join(tmp, "s"), ["min_creators_per_ip=10"])
    ref_s = reference_panel(small, 10)
    panel_compare("small", pan_s, ref_s)
    res_l, pan_l, err_l = run(a.code, large, os.path.join(tmp, "l"), [])
    ref_l = reference_panel(large, FACTS["min_creators_per_ip"])
    panel_compare("large", pan_l, ref_l)

    rdf = pd.DataFrame([(k[0], k[1]) + v for k, v in ref_s.items()],
                       columns=["user_id", "month", "posts", "nonai_posts", "illustrator", "main_ip", "after"])
    rdf["treat"] = rdf["illustrator"] * rdf["after"]
    rdf["fe2"] = rdf["main_ip"] + "_" + rdf["month"]
    kept = drops(rdf, "posts").reset_index(drop=True)
    if res_s is None:
        check("T3 rows", False, "code did not run: " + err)
    else:
        check("T3 rows before drops", res_s["n_creator_months_before_drops"] == len(rdf),
              "ours %d, reference %d" % (res_s["n_creator_months_before_drops"], len(rdf)))
        check("T3 rows after drops", res_s["n_obs"] == len(kept), "ours %d, reference %d" % (res_s["n_obs"], len(kept)))

    import statsmodels.api as sm
    D1 = pd.get_dummies(kept["user_id"], dtype=float)
    D2 = pd.get_dummies(kept["fe2"], dtype=float)
    firsts = kept.sort_values("month").groupby("main_ip")["fe2"].first()
    D2 = D2.drop(columns=list(firsts))                       # one redundancy per IP (creators nested in IPs)
    Xd = pd.concat([kept[["treat"]].astype(float), D1, D2], axis=1).to_numpy()
    groups = pd.factorize(kept["main_ip"])[0]
    G = groups.max() + 1
    fit = sm.GLM(kept["posts"].to_numpy(float), Xd, family=sm.families.Poisson()).fit(
        cov_type="cluster", cov_kwds={"groups": groups, "use_correction": False}, tol=1e-12, maxiter=300)
    b_sm, se_sm = fit.params[0], fit.bse[0]
    res_n, _, _ = run(a.code, small, os.path.join(tmp, "n"), ["min_creators_per_ip=10", "small_sample=none"])
    if res_s is None or res_n is None:
        check("T4", False, "code did not run")
    else:
        b = res_s["coefficient_illustrator_x_after"]
        check("T4 coefficient vs statsmodels", abs(b - b_sm) < 1e-6 * max(1, abs(b_sm)), "ours %.8f, statsmodels %.8f" % (b, b_sm))
        se0 = res_n["clustered_se"]
        check("T4 clustered SE (no correction) vs statsmodels", abs(se0 - se_sm) < 1e-6 * se_sm, "ours %.8f, statsmodels %.8f" % (se0, se_sm))
        se1 = res_s["clustered_se"]
        want = se_sm * np.sqrt(G / (G - 1.0))
        check("T4 clustered SE x sqrt(G/(G-1))", abs(se1 - want) < 1e-6 * want, "ours %.8f, statsmodels x factor %.8f (G=%d)" % (se1, want, G))
        p = res_s["percent_effect_100_exp_b_minus_1"]
        check("T5 percent effect", abs(p - 100 * (np.exp(b_sm) - 1)) < 1e-4, "ours %.6f, from statsmodels %.6f" % (p, 100 * (np.exp(b_sm) - 1)))
        r = res_s["incidence_rate_ratio_exp_b"]
        check("T5 rate ratio", abs(r - np.exp(b_sm)) < 1e-6, "ours %.8f, from statsmodels %.8f" % (r, np.exp(b_sm)))
    truth = json.load(open(os.path.join(large, "TRUTH.json")))["effect"]
    if res_l is None:
        check("T6 planted effect", False, "code did not run: " + err_l)
    else:
        bl = res_l["coefficient_illustrator_x_after"]
        check("T6 planted effect (large file)", abs(bl - truth) < 0.06 and np.sign(bl) == np.sign(truth),
              "ours %.4f, planted %.4f, band 0.06" % (bl, truth))

    # T7 (added at the second check): the drops must be repeated until none is left. On this hand-made panel the
    # first pass drops the lone row of group g1, which leaves creator c1 with one row; only a second pass drops it.
    import importlib.util
    spec = importlib.util.spec_from_file_location("ppml_t7", os.path.join(a.code, "ppml.py"))
    pm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pm)
    y7 = np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0])
    c7 = np.array([0, 0, 1, 1, 2, 2])           # creators c1, c1, c2, c2, c3, c3
    g7 = np.array([0, 1, 1, 2, 2, 1])           # groups g1, g2, g2, g3, g3, g2
    k7 = pm.drop_rows(y7, [c7, g7])
    check("T7 repeated drops (hand-made panel)", list(k7) == [False, False, True, True, True, True],
          "rows kept ours %d, expected 4" % int(np.sum(k7)))

    subprocess.run(["rm", "-rf", tmp])
    n_fail = sum(1 for r in RESULTS if not r[1])
    if a.checks:
        with open(a.checks, "w") as f:
            f.write("Checks on made-up files (no number here is a number of the paper)\n")
            for name, ok, detail in RESULTS:
                f.write("%s\t%s\t%s\n" % ("passed" if ok else "FAILED", name, detail))
            f.write("total\t%d checks, %d failed\n" % (len(RESULTS), n_fail))
    print("%d checks, %d failed" % (len(RESULTS), n_fail))
    sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()

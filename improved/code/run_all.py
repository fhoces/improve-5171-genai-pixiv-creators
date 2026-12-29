"""One command for the whole chain: post records -> creator-month panel -> Poisson difference in differences
(Table 3, Panel A, column 1 of the paper).

    python3 code/run_all.py <inputs folder> [--out out] [--settings code/settings.json] [--set key=value ...]
                            [--ip-map llm] [--write-panel]

<inputs folder> holds the post file and the two IP tables named in settings.json. The tag-to-IP table is the output of the
authors' language-model steps (Appendix B.1 steps 1 to 3, checked by hand). --ip-map file (the default) reads it;
--ip-map llm is the place where such a step would run: it calls no model here and stops.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import panel as pn  # noqa: E402
import ppml  # noqa: E402


def load_settings(path, sets):
    with open(path) as f:
        s = json.load(f)
    for kv in sets:
        k, v = kv.split("=", 1)
        if k not in s:
            raise SystemExit("unknown setting: " + k)
        old = s[k]
        if isinstance(old, bool):
            v = v.lower() in ("1", "true", "yes")
        elif isinstance(old, int):
            v = int(v)
        elif isinstance(old, float):
            v = float(v)
        s[k] = v
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("--out", default="out")
    ap.add_argument("--settings", default=os.path.join(HERE, "settings.json"))
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--ip-map", default="file", choices=["file", "llm"])
    ap.add_argument("--write-panel", action="store_true")
    a = ap.parse_args()
    s = load_settings(a.settings, a.set)
    if a.ip_map == "llm":
        raise SystemExit("--ip-map llm: the language-model classification of tags (Appendix B.1) is not run here; "
                         "no model is called. Supply the checked tag table as a file.")
    paths = [os.path.join(a.inputs, s[k]) for k in ("posts_file", "tag_ip_file", "ip_series_file")]
    for p in paths:
        if not os.path.exists(p):
            raise SystemExit("missing input: " + p)
    os.makedirs(a.out, exist_ok=True)

    panel, info = pn.build_panel(*paths, s)
    if a.write_panel:
        panel.to_csv(os.path.join(a.out, "panel.csv.gz"), index=False)
    if s["cluster"] != "main_ip":
        raise SystemExit("cluster: only 'main_ip' is written (Table 3 notes)")
    y = panel[s["outcome"]].to_numpy()
    fit = ppml.fepois(y, panel[["treat"]].to_numpy(), [panel["user_id"].to_numpy(),
                      (panel["main_ip"] + "_" + panel["month"]).to_numpy()], panel["main_ip"].to_numpy(),
                      small_sample=s["small_sample"], singletons=s["drop_singletons"], separated=s["drop_separated"],
                      tol=s["tolerance"])
    b, se = float(fit["beta"][0]), float(fit["se"][0])
    res = {"coefficient_illustrator_x_after": b, "clustered_se": se,
           "percent_effect_100_exp_b_minus_1": 100.0 * (np.exp(b) - 1.0), "incidence_rate_ratio_exp_b": float(np.exp(b)),
           "n_obs": fit["n"], "n_creator_months_before_drops": fit["n_before_drops"], "clusters": fit["clusters"],
           "pseudo_r2": float(fit["pseudo_r2"]), "iterations": fit["iterations"], "outcome": s["outcome"]}
    res.update(info)
    with open(os.path.join(a.out, "main.json"), "w") as f:
        json.dump(res, f, indent=1)
    with open(os.path.join(a.out, "main.txt"), "w") as f:
        f.write("Illustrator x After AI (Table 3, Panel A, column 1 on the authors' data; here on the files given)\n")
        for k, v in res.items():
            f.write("%s\t%s\n" % (k, v))
    print("coefficient %.6f  se %.6f  percent %.3f  N %d  clusters %d" % (b, se, res["percent_effect_100_exp_b_minus_1"],
                                                                          fit["n"], fit["clusters"]))


if __name__ == "__main__":
    main()

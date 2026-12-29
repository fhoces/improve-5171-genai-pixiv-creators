"""Plant one error at a time in a copy of code/ and run the tests on the copy. Every planted error must make them fail.

    python3 test/planted.py [--report out/planted.txt]
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(os.path.dirname(HERE), "code")

PLANTS = [
    ("P1 launch month November 2022", "settings.json", '"launch_month": "2022-10"', '"launch_month": "2022-11"'),
    ("P2 illustrators and comic artists swapped", "panel.py",
     'illustrator = (share > s["illustrator_share_strictly_above"]).astype(int)',
     'illustrator = (share <= s["illustrator_share_strictly_above"]).astype(int)'),
    ("P3 months with no posts dropped", "panel.py",
     'panel = pd.DataFrame({"user_id": users, "month": months})',
     'panel = counts[["user_id", "month"]].copy()'),
    ("P4 rate ratio exp(b) reported as the coefficient", "run_all.py",
     '"coefficient_illustrator_x_after": b,', '"coefficient_illustrator_x_after": float(np.exp(b)),'),
    ("P5 coefficient reported as the percent effect", "run_all.py",
     '100.0 * (np.exp(b) - 1.0)', '100.0 * b'),
    ("P6 clustering missing (robust by observation)", "ppml.py",
     'np.add.at(S, cl, scores)', 'S = scores.copy()'),
    ("P7 creator at exactly 50 percent classed as illustrator", "panel.py",
     'illustrator = (share > s["illustrator_share_strictly_above"])',
     'illustrator = (share >= s["illustrator_share_strictly_above"])'),
    ("P8 sample start not applied (April 2020 on)", "panel.py",
     'df = df[(df["month"] >= start) & (df["month"] <= end)].copy()', 'df = df[(df["month"] <= end)].copy()'),
    ("P9 entrants kept (taken as illustrators)", "panel.py",
     'incumbents = pre["user_id"].unique()', 'incumbents = df["user_id"].unique()'),
    ("P10 ugoira kept, counted as illustrations", "panel.py",
     'df = df[df["category"] != cc["ugoira"]]', 'df["category"] = df["category"].replace(cc["ugoira"], cc["illustration"])'),
    ("P11 main IP from all posts, not pre-launch posts", "panel.py",
     '    tag_to_series = read_maps(', '    pre = df.copy()\n    tag_to_series = read_maps('),
    # Q1 to Q7: planted at the second check, by a different agent
    ("Q1 panel spans the whole window, not first to last post", "panel.py",
     'span = counts.groupby("user_id")["month"].agg(["min", "max"])',
     'span = counts.groupby("user_id")["month"].agg(["min", "max"]); span["min"] = start; span["max"] = end'),
    ("Q2 IP cut with >= instead of >", "panel.py",
     'keep = set(size[size > s["min_creators_per_ip"]].index)', 'keep = set(size[size >= s["min_creators_per_ip"]].index)'),
    ("Q3 month taken in UTC, stamps are Japan time", "panel.py",
     'df["month"] = df["timestamp"].str.slice(0, 7).map(month_index)',
     'df["month"] = pd.to_datetime(df["timestamp"], utc=True).dt.strftime("%Y-%m").map(month_index)'),
    ("Q4 drops of singletons and all-zero groups done once, not repeated", "ppml.py",
     '        if not changed:\n            return keep', '        return keep'),
    ("Q5 illustrator share from all window posts, not pre-launch posts", "panel.py",
     'share = pre.groupby("user_id")["is_illust"].mean()', 'share = df.groupby("user_id")["is_illust"].mean()'),
    ("Q6 small-sample factor applied to the standard error, not the variance", "ppml.py",
     'V *= G / (G - 1.0)', 'V *= (G / (G - 1.0)) ** 2'),
    ("Q7 IP size counted by any pre-launch post in the series, not by main IP", "panel.py",
     'size = main_ip.value_counts()', 'size = pre.drop_duplicates(["user_id", "ip"])["ip"].value_counts()'),
]
EXTRA = {"P9 entrants kept (taken as illustrators)": ("panel.py", 'panel["user_id"].map(illustrator).astype(int)',
                                                      'panel["user_id"].map(illustrator).fillna(1).astype(int)')}
EXTRA_FILL = ('panel["main_ip"] = panel["user_id"].map(main_ip)', 'panel["main_ip"] = panel["user_id"].map(main_ip).fillna("OtherIP")')


def plant(dst, fname, old, new):
    p = os.path.join(dst, fname)
    s = open(p).read()
    if s.count(old) != 1:
        raise SystemExit("planting failed, text not found once in %s: %s" % (fname, old))
    open(p, "w").write(s.replace(old, new))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=None)
    a = ap.parse_args()
    lines, bad = [], 0
    for name, fname, old, new in PLANTS:
        dst = tempfile.mkdtemp(prefix="plant-", dir=HERE)
        shutil.copytree(CODE, os.path.join(dst, "code"), ignore=shutil.ignore_patterns("__pycache__"))
        cdir = os.path.join(dst, "code")
        plant(cdir, fname, old, new)
        if name in EXTRA:
            plant(cdir, *EXTRA[name])
            plant(cdir, "panel.py", *EXTRA_FILL)
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_tests.py"), "--code", cdir], capture_output=True, text=True)
        fails = [l for l in r.stdout.splitlines() if l.startswith("FAIL")]
        crashed = "code did not run" in r.stdout
        ok = r.returncode != 0
        bad += 0 if ok else 1
        lines.append("%s\t%s\t%s" % ("caught" if ok else "NOT CAUGHT", name,
                                     ("; ".join(f.split(":")[0][5:] for f in fails) or "none") + (" (the run stopped)" if crashed else "")))
        print(lines[-1])
        shutil.rmtree(dst)
    lines.append("total\t%d planted, %d not caught" % (len(PLANTS), bad))
    print(lines[-1])
    if a.report:
        open(a.report, "w").write("Planted errors, each in a copy of code/, tests run on the copy\n" + "\n".join(lines) + "\n")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()

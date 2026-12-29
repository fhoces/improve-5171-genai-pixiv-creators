"""Made-up post records of the shape the paper describes (section 2.2), with the two IP tables of Appendix B.1.

Every share, size and effect below is a round number of ours. None is a value printed in the paper; the planted effect is
EFFECT (on the log scale) and is written to TRUTH.json for the tests.

    python3 test/make_fake.py <out folder> --creators 15000 --seed 1
Writes posts.csv (rows in upload order, post ids rising with time; blank comments and tags as in a scraped file),
tag_ip.tsv, ip_series.tsv, TRUTH.json.
"""
import argparse
import csv
import json
import os

import numpy as np

EFFECT = -0.25          # our planted effect of the launch on illustrators
COMIC_SHARE = 0.12      # creators who mostly post comics
FIRST, LAST = (2020, 4), (2023, 6)   # the months the collected data cover (section 2.2 gives April 2020 to June 2023)
LAUNCH = (2022, 10)


def mi(y, m):
    return y * 12 + m - 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--creators", type=int, default=15000)
    ap.add_argument("--series", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.out, exist_ok=True)
    first, last, launch = mi(*FIRST), mi(*LAST), mi(*LAUNCH)
    months = np.arange(first, last + 1)

    # IP world: series S01.. with one to three titles each; each title has character tags and a title tag.
    series_names = ["S%02d" % k for k in range(1, a.series + 1)]
    titles, tag_rows, series_rows, series_tags = [], [], [], {}
    for s in series_names:
        k = rng.integers(1, 4)
        series_tags[s] = []
        for j in range(k):
            t = s if j == 0 else "%s Part %d" % (s, j + 1)
            titles.append(t)
            series_rows.append((t, s))
            for tag in ["title_%s_%d" % (s, j)] + ["char_%s_%d_%d" % (s, j, c) for c in range(3)]:
                tag_rows.append((tag, t))
                series_tags[s].append(tag)
    generic = ["generic_%03d" % k for k in range(150)]
    # popularity of series (a few large ones) and IP-month shocks
    pop = 1.0 / np.arange(1, a.series + 1) ** 1.1
    pop /= pop.sum()
    shock = {s: rng.normal(0, 0.15, len(months)) for s in series_names + ["Original"]}
    season = 0.1 * np.sin(2 * np.pi * (months % 12) / 12.0)

    rows = []
    truth_type = {}
    n_tie = 0
    for i in range(a.creators):
        uid = str(int(rng.integers(10**6, 10**8)) * 10 + i % 10)
        while uid in truth_type:
            uid = str(int(uid) + 7)
        comic = rng.random() < COMIC_SHARE
        truth_type[uid] = "comic" if comic else "illustrator"
        p_comic = 0.75 if comic else 0.03
        original = rng.random() < 0.3
        main_s = "Original" if original else series_names[rng.choice(a.series, p=pop)]
        start = int(rng.integers(first - 12, last + 1))
        length = int(rng.geometric(1 / 14.0))
        end = min(start + length, last)
        start = max(start, first)
        alpha = rng.normal(np.log(4.0), 0.5)
        adopter = rng.random() < 0.006
        tie = rng.random() < 0.01 and start < launch - 2
        n_tie += int(tie)
        for t in range(start, end + 1):
            ti = t - first
            lam = np.exp(alpha + shock[main_s][ti] + season[ti] + (EFFECT if (not comic and t >= launch) else 0.0))
            n = rng.poisson(lam)
            cats = (rng.random(n) < p_comic).astype(int)
            if tie and t < launch:                           # exactly half illustrations before the launch
                n = n + n % 2
                cats = np.array([0, 1] * (n // 2), dtype=int)
            for k in range(n):
                cat = cats[k]
                if rng.random() < 0.01 and not (tie and t < launch):
                    cat = 2                                   # ugoira
                is_orig = main_s == "Original" and rng.random() < 0.9
                tags = list(rng.choice(generic, size=rng.integers(1, 5), replace=False))
                if not is_orig:
                    if rng.random() < 0.05:
                        pass                                  # fan post with no IP tag
                    else:
                        s_here = main_s if (main_s != "Original" and rng.random() < 0.85) else series_names[rng.choice(a.series, p=pop)]
                        tags += list(rng.choice(series_tags[s_here], size=rng.integers(1, 3), replace=False))
                        if rng.random() < 0.1:
                            other = series_names[rng.choice(a.series, p=pop)]
                            tags.append(str(rng.choice(series_tags[other])))
                rng.shuffle(tags)
                if rng.random() < 0.02:
                    tags = []
                ai = "2" if (t >= launch and ((adopter and rng.random() < 0.8) or rng.random() < 0.003)) else "1"
                if t < mi(2022, 4) and rng.random() < 0.5:
                    ai = "0"                                  # older posts carry no AI field value
                day = int(rng.integers(1, 29))
                sec = int(rng.integers(0, 86400))
                ts = "%04d-%02d-%02dT%02d:%02d:%02d+09:00" % (t // 12, t % 12 + 1, day, sec // 3600, sec % 3600 // 60, sec % 60)
                rows.append([ts, uid, str(cat), "1" if is_orig else "0", ai, "|".join(tags)])
    rows.sort(key=lambda r: (r[0], r[1]))
    with open(os.path.join(a.out, "posts.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["illustId", "illustTitle", "illustType", "userId", "createDate", "tags", "illustComment",
                    "viewCount", "bookmarkCount", "aiType", "isOriginal"])
        pid = 80000000
        for ts, uid, cat, orig, ai, tags in rows:
            pid += int(rng.integers(1, 40))
            views = int(rng.lognormal(6, 1.2))
            bm = int(views * rng.beta(1, 12))
            comment = "" if rng.random() < 0.4 else "comment %d" % rng.integers(1000)
            w.writerow([pid, "title %d" % rng.integers(10**5), cat, uid, ts, tags, comment, views, bm, ai, orig])
    with open(os.path.join(a.out, "tag_ip.tsv"), "w") as f:
        f.write("tag\tip_title\n")
        for tag, t in tag_rows:
            f.write("%s\t%s\n" % (tag, t))
        for g in generic[:20]:
            f.write("%s\t\n" % g)                             # tags judged not IP-related: blank title
    with open(os.path.join(a.out, "ip_series.tsv"), "w") as f:
        f.write("ip_title\tseries\n")
        for t, s in series_rows:
            f.write("%s\t%s\n" % (t, s))
    with open(os.path.join(a.out, "TRUTH.json"), "w") as f:
        json.dump({"effect": EFFECT, "creators": a.creators, "posts": len(rows), "tie_creators": n_tie,
                   "seed": a.seed}, f, indent=1)
    print("posts", len(rows), "creators", a.creators, "tie creators", n_tie)


if __name__ == "__main__":
    main()

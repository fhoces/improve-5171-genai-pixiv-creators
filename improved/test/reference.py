"""A second, plain implementation of the panel, written from log/frozen.txt and the paper only (not from code/).
Plain Python loops over the csv rows; the paper's facts come from paper_facts.json in this folder, not from code/settings.json.
"""
import csv
import json
import os
from collections import Counter, defaultdict

FACTS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper_facts.json")))


def ym(s):
    return int(s[:4]), int(s[5:7])


def add(m, k):
    y, mo = m
    t = y * 12 + mo - 1 + k
    return t // 12, t % 12 + 1


def reference_panel(folder, min_creators):
    start, end, launch = ym(FACTS["sample_start"]), ym(FACTS["sample_end"]), ym(FACTS["launch_month"])
    tag_title = {}
    with open(os.path.join(folder, "tag_ip.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["ip_title"]:
                tag_title[r["tag"]] = r["ip_title"]
    title_series = {}
    with open(os.path.join(folder, "ip_series.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            title_series[r["ip_title"]] = r["series"]
    posts = defaultdict(list)
    with open(os.path.join(folder, "posts.csv")) as f:
        for r in csv.DictReader(f):
            if r["illustType"] == "2":                      # ugoira out (footnote 12)
                continue
            m = ym(r["createDate"])
            if m < start or m > end:                        # sample window (section 2.3.1)
                continue
            posts[r["userId"]].append((r["createDate"], int(r["illustId"]), m, r["illustType"], r["aiType"],
                                       r["isOriginal"], r["tags"]))
    creators = {}
    for u, ps in posts.items():
        pre = sorted(p for p in ps if p[2] < launch)
        if not pre:                                         # entrants out (section 2.3)
            continue
        n_ill = sum(1 for p in pre if p[3] == "0")
        illustrator = 1 if n_ill / len(pre) > 0.5 else 0    # strictly more than half (section 2.3.2)
        ips = []
        for p in pre:
            if p[5] == "1":
                ips.append("Original")
                continue
            ser = [title_series.get(tag_title[t], tag_title[t]) for t in (p[6].split("|") if p[6] else []) if t in tag_title]
            if not ser:
                ips.append("OtherIP")
                continue
            c = Counter(ser)
            top = max(c.values())
            ips.append([x for x in ser if c[x] == top][0])
        c = Counter(ips)
        top = max(c.values())
        main = [x for x in ips if c[x] == top][0]           # ties: the one seen first in time
        creators[u] = (illustrator, main)
    size = Counter(v[1] for v in creators.values())
    rows = {}
    for u, (ill, main) in creators.items():
        if main != "Original" and size[main] <= min_creators:
            main = "OtherIP"
        ms = Counter(p[2] for p in posts[u])
        nonai = Counter(p[2] for p in posts[u] if p[4] != "2")
        lo, hi = min(ms), max(ms)
        m = lo
        while m <= hi:
            rows[(u, "%04d-%02d" % m)] = (ms.get(m, 0), nonai.get(m, 0), ill, main, 1 if m >= launch else 0)
            m = add(m, 1)
    return rows

"""From post records to the creator-month panel of the paper (sections 2.3 to 2.3.2, Appendix B.1).

Plain steps:
  1. read the posts; drop ugoira (footnote 12); keep the sample window (section 2.3.1, footnote 13);
  2. incumbents: creators with a post before the launch month inside the window (section 2.3);
  3. illustrator: more than half of the pre-launch posts are illustrations, else comic artist (section 2.3.2);
  4. each pre-launch post gets an IP from the tag tables (the output of the language-model steps of Appendix B.1);
     the creator's main IP is the most frequent one; IPs with too few creators become "OtherIP" (Appendix B.1 step 4);
  5. the panel runs from the creator's first to last month with a post; months between with no post are zeros.
"""
import numpy as np
import pandas as pd


def month_index(ym):
    """'2022-10' -> integer months since year 0, so that months can be counted."""
    y, m = ym.split("-")
    return int(y) * 12 + int(m) - 1


def month_label(i):
    return "%04d-%02d" % (i // 12, i % 12 + 1)


def read_posts(path, s):
    c = s["columns"]
    need = [c[k] for k in ("post_id", "user_id", "timestamp", "category", "ai_flag", "original_flag", "tags")]
    df = pd.read_csv(path, dtype=str, keep_default_na=False, usecols=need)
    df = df.rename(columns={v: k for k, v in c.items() if not k.startswith("_")})
    if s["month_of_post"] != "as_recorded":
        raise SystemExit("month_of_post: only 'as_recorded' is written (the month printed in the timestamp)")
    df["month"] = df["timestamp"].str.slice(0, 7).map(month_index)
    return df


def read_maps(tag_ip_path, ip_series_path):
    t = pd.read_csv(tag_ip_path, sep="\t", dtype=str, keep_default_na=False)
    tag_to_title = dict(zip(t["tag"], t["ip_title"]))
    r = pd.read_csv(ip_series_path, sep="\t", dtype=str, keep_default_na=False)
    title_to_series = dict(zip(r["ip_title"], r["series"]))
    return {tag: title_to_series.get(title, title) for tag, title in tag_to_title.items() if title != ""}


def post_ip(tags, original, tag_to_series, s):
    if original:
        return "Original"
    found = [tag_to_series[t] for t in tags if t in tag_to_series]
    if not found:
        if s["unmapped_fan_post"] == "OtherIP":
            return "OtherIP"
        raise SystemExit("unmapped_fan_post: only 'OtherIP' is written")
    if s["post_ip_rule"] != "most_tags_then_first":
        raise SystemExit("post_ip_rule: only 'most_tags_then_first' is written")
    counts = {}
    for x in found:
        counts[x] = counts.get(x, 0) + 1
    top = max(counts.values())
    return next(x for x in found if counts[x] == top)


def build_panel(posts_path, tag_ip_path, ip_series_path, s):
    df = read_posts(posts_path, s)
    cc = s["category_codes"]
    n_read = len(df)
    if s["drop_ugoira"]:
        df = df[df["category"] != cc["ugoira"]]
    start, end, launch = month_index(s["sample_start"]), month_index(s["sample_end"]), month_index(s["launch_month"])
    df = df[(df["month"] >= start) & (df["month"] <= end)].copy()
    unknown = set(df["category"]) - {cc["illustration"], cc["comic"]}
    if unknown:
        raise SystemExit("categories not in category_codes: %s" % sorted(unknown)[:5])
    df["is_illust"] = (df["category"] == cc["illustration"]).astype(int)
    df["is_ai"] = (df["ai_flag"] == s["ai_flag_value"]).astype(int)

    pre = df[df["month"] < launch]
    incumbents = pre["user_id"].unique()
    df = df[df["user_id"].isin(incumbents)]
    pre = df[df["month"] < launch].copy()

    share = pre.groupby("user_id")["is_illust"].mean()
    illustrator = (share > s["illustrator_share_strictly_above"]).astype(int)

    tag_to_series = read_maps(tag_ip_path, ip_series_path)
    sep = s["tag_separator"]
    pre["ip"] = [post_ip(t.split(sep) if t else [], o == s["original_flag_value"], tag_to_series, s)
                 for t, o in zip(pre["tags"], pre["original_flag"])]
    if s["main_ip_tie"] != "earliest_post":
        raise SystemExit("main_ip_tie: only 'earliest_post' is written")
    pre["pid"] = pd.to_numeric(pre["post_id"], errors="coerce")
    pre = pre.sort_values(["user_id", "timestamp", "pid"])
    cnt = pre.groupby(["user_id", "ip"]).size().rename("n").reset_index()
    first = pre.groupby(["user_id", "ip"]).cumcount() == 0
    order = pre[first][["user_id", "ip"]].copy()
    order["rank"] = order.groupby("user_id").cumcount()
    cnt = cnt.merge(order, on=["user_id", "ip"])
    cnt = cnt.sort_values(["user_id", "n", "rank"], ascending=[True, False, True])
    main_ip = cnt.drop_duplicates("user_id").set_index("user_id")["ip"]
    size = main_ip.value_counts()
    keep = set(size[size > s["min_creators_per_ip"]].index) | {"Original"}
    main_ip = main_ip.where(main_ip.isin(keep), "OtherIP")

    if not s["keep_ai_adopters"]:
        post = df[df["month"] >= launch]
        ai_share = post.groupby("user_id")["is_ai"].mean()
        adopters = set(ai_share[ai_share > s["ai_adopter_share_strictly_above"]].index)
        df = df[~df["user_id"].isin(adopters)]

    counts = df.groupby(["user_id", "month"]).agg(posts=("post_id", "size"),
                                                  ai=("is_ai", "sum")).reset_index()
    counts["nonai_posts"] = counts["posts"] - counts["ai"]
    span = counts.groupby("user_id")["month"].agg(["min", "max"])
    lengths = (span["max"] - span["min"] + 1).to_numpy()
    users = np.repeat(span.index.to_numpy(), lengths)
    months = np.concatenate([np.arange(a, b + 1) for a, b in zip(span["min"], span["max"])])
    panel = pd.DataFrame({"user_id": users, "month": months})
    panel = panel.merge(counts[["user_id", "month", "posts", "nonai_posts"]], on=["user_id", "month"], how="left")
    panel[["posts", "nonai_posts"]] = panel[["posts", "nonai_posts"]].fillna(0).astype(int)
    panel["illustrator"] = panel["user_id"].map(illustrator).astype(int)
    panel["main_ip"] = panel["user_id"].map(main_ip)
    panel["after"] = (panel["month"] >= launch).astype(int)
    panel["treat"] = panel["illustrator"] * panel["after"]
    panel["month"] = panel["month"].map(month_label)
    info = {"posts_read": n_read, "posts_in_window_incumbents": len(df), "incumbents": len(incumbents),
            "illustrators": int(illustrator.sum()), "comic_artists": int((1 - illustrator).sum()),
            "ip_categories": int(main_ip.nunique()), "creator_months": len(panel)}
    return panel, info

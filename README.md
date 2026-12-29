# Improvement of "Does Generative AI Crowd Out Human Creators? Evidence from Pixiv" (Kim, Jin and Lee)

NBER Working Paper 34733, January 2026.

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, that goes from post records of the shape the paper describes to the creator-month panel and the Poisson difference in
differences of Table 3, Panel A, column 1. The code has run only on made-up files; it has never run on the authors' data. Everything is in
`improved/`. It holds none of the authors' materials and no input data.

## Where to get the original materials

- **The paper**: https://doi.org/10.3386/w34733 (NBER). The authors published no code and no data for it. Section 2 of the report lists the
  places searched.
- **Post records of Pixiv, April 2020 to June 2023**: collected from the platform by the authors in December 2023; not published.
- **Tag to IP title table and IP title to series table** (Appendix B.1 of the paper): made by the authors with language models and checked by
  hand; not published.

## Running

Python 3 with numpy, pandas and scipy; the tests also use statsmodels. From `improved/`:

    python3 code/run_all.py <inputs folder> --out out   # the chain, on a folder with the post file and the two tag tables
    python3 test/run_tests.py                            # makes the made-up files from their seeds, runs the 16 checks
    python3 test/planted.py                              # plants 18 errors one at a time; each must make the tests fail

The column names of the post file are guesses; map them to the real names in `improved/code/settings.json`, where every other choice is a
named switch too.

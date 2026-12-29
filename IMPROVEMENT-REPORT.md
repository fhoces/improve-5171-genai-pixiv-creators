# Improvement report: Generative AI and human creators on Pixiv

| | |
|---|---|
| Study | Does Generative AI Crowd Out Human Creators? Evidence from Pixiv |
| Authors | Sueyoul Kim, Ginger Zhe Jin and Eungik Lee, 2026 |
| Version used | NBER Working Paper 34733, January 2026, https://doi.org/10.3386/w34733 |
| Census score before | 3 of 7: the method is described in detail (all posts of an illustration platform collected by the authors, a monthly panel of creators, a Poisson difference in differences with its fixed effects); no code or data published |
| Census score after | 4 of 7: code written from the paper, from post records to the main estimate, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 29 December 2026 |
| Done by | Claude Opus 5.5, under the census project's improvement protocol |
| Cost | 5.56 dollars at API list prices: 2.68 for the searches, the code and its checks and 2.88 for the second check and this repository |

## 1. Summary
The authors published no code and no data, and the post records they collected from Pixiv are not public. This repository adds code of ours, written from the paper, that goes from post records of the shape the paper describes to the creator-month panel and the Poisson difference in differences of Table 3, Panel A, column 1 (illustrators against comic artists after the launch of the NovelAI image generator in October 2022). The code was tested only on made-up files, so the new score says that the method can now be run as code, not that the paper's number was obtained again.

## 2. What the authors published
The paper and its online appendix. No code, no data, no data statement. Searched on 29 December 2026: GitHub (two searches by title words, no repository; the first author's account holds its website and four PDFs, no code or data), Zenodo (two records, neither of this study), the first author's website and the third author's website (links to the paper only). DataCite answered with an error and could not be searched. At the time of the census score (26 December 2026) the NBER page of the paper, opened in a browser, linked no code or data; OSF and Harvard Dataverse could not be searched.

## 3. What was improved
`code/` holds the chain. `panel.py` reads the post records, drops animated posts (ugoira), keeps April 2021 to March 2023, keeps incumbents (a post before October 2022), classes each creator as an illustrator when more than half of the pre-launch posts are illustrations, gives each pre-launch post an IP from the two tag tables of Appendix B.1, takes the creator's main IP, folds IPs with 1,000 creators or fewer into "OtherIP", and builds the panel from each creator's first to last month with a post, with zeros in the months between. `ppml.py` estimates the Poisson regression with creator fixed effects and main-IP by month fixed effects, standard errors clustered by main IP. `run_all.py` runs both and writes the coefficient, its standard error, the percent effect 100 x (exp(b) - 1) and the rate ratio exp(b), each under its own label.

The tag tables come from the authors' language-model steps with hand checks (Appendix B.1). The code reads them as files; the option `--ip-map llm` marks where such a step would run, and it calls no model.

`code/settings.json` holds every choice as a named switch. `test/` holds a generator of made-up files, a second plain implementation of the panel, the tests and the planted errors.

## 4. How it was checked
All checks ran on made-up files only (`out/checks.txt`, 16 checks, all passed).
- The panel of our code equals, cell by cell, a second plain implementation written apart from it (3,052 cells on the small file, 91,423 on the large one).
- Rows before and after the drop of singletons and all-zero groups match a separate count.
- On the small file, our coefficient and clustered standard error equal those of the Poisson model of the statsmodels library with full sets of dummies, to within one part in a million.
- On the large file, the estimate (-0.220) lies near the effect planted by the generator (-0.25). This is a check of sign and size only; the exact checks are the ones above. Most of the gap comes from the generator: about 1 percent of its creators post exactly half illustrations before the launch, so the rule of the paper classes them as comic artists although the generator gives them the illustrators' effect. With these creators left out, the estimate is -0.246.
- The generator's posting rate was raised once, after the first run on made-up files gave -0.118 against the planted -0.25, from about one post a month to about four. At low rates the panel rule of the paper (a creator's span ends at the last post) pulls the estimate toward zero, because the first and last months of a span always hold a post. A test at the second check confirmed this: with every made-up creator active through the whole window and about one post a month, the span rule gives -0.166 and a panel over the whole window gives -0.206; at about four posts a month the two differ by 0.003. The change concerns the made-up files only, and the tolerance of 0.06 was set after the run at the higher rate.
- A hand-made panel of six rows checks that the drop of singletons and all-zero groups is repeated until none is left (added at the second check).
- Eighteen planted errors, each in a copy of the code, all made the tests fail (`out/planted.txt`). Eleven were planted at the build: the launch month moved to November 2022, illustrators and comic artists swapped, months with no posts dropped, the rate ratio reported as the coefficient, the coefficient reported as the percent effect, clustering left out, a creator at exactly half classed as an illustrator, the sample start not applied, entrants kept, ugoira counted as illustrations, and the main IP taken from all posts. Seven were planted at the second check: the panel stretched over the whole window, the IP cut at 1,000 creators or more instead of more than 1,000, the month taken in UTC instead of Japan time, the drops done once only, the illustrator share taken from all posts, the small-sample factor put on the standard error instead of the variance, and the IP size counted by any post in the series. The drops done once passed the first fifteen checks; the hand-made panel was added for it.
- A run from a clean copy, with the made-up files made again from their seeds, gave the same results.
- Second check, by a different agent: its own program, written from the paper and the frozen note only before the code of the build was opened, gave the same panel in every cell and the same coefficient, standard error and counts on the small made-up file (-0.236653, standard error 0.019101, 3,052 rows before drops and 3,044 after, with the cut at 1,000 creators; -0.267917, 0.028465 with the cut at 10).

## 5. What it does not do
It gives no number of the paper: the authors' post records are not public, and we collected no posts from the platform. It does not run the language-model steps that turn tags into IPs. It does not cover the event study (equation 1), the commercial split (Panel B) or the results on bookmarks. Results on made-up files mean nothing about Pixiv.

## 6. Choices the paper does not state
Each choice is a switch in `code/settings.json`; the list with places in the paper is `out/choices.tsv`.
- AI adopters are kept. This is our reading, and the paper leaves it open. The text says in two places that the main analysis focuses on incumbents who did not adopt AI. Table 3 is titled for incumbent creators, and its column 2 has 931 fewer observations than column 1. A creator whose every post in the window is marked as AI drops out of column 2 only. Adopters kept in the sample can explain the gap, but so can creators who posted only before the launch, all marked as AI, who are not adopters by the paper's definition. The count does not settle it. Switch `keep_ai_adopters` (false drops creators whose posts after the launch are more than half AI, the paper's definition of an adopter).
- Table 1 counts 7,392,832 incumbent creator-months, Table 3 uses 7,186,593, and the paper does not explain the gap. Our default drops creators seen in one month only and groups whose outcome is all zero, as the Stata command ppmlhdfe does by default; the paper does not name its software, so this is a reading. These drops move the count, not the coefficient. Switch `drop_singletons`.
- A post with tags of several IPs takes the IP with most tags. A fan-based post with no known tag goes to "OtherIP". A tie for a creator's main IP goes to the IP posted first.
- The month of a post is the month printed in its timestamp.
- The small-sample factor of the clustered variance is G/(G-1); the software of the authors is not named.
- The column names of the post file are guesses, mapped in the settings.

## 7. How to get the data
The post records were collected from Pixiv by the authors in December 2023 and are not public. The two tag tables were made by the authors and are not public. Anyone holding comparable records can map their columns in `code/settings.json`. This repository holds no data; the made-up files are made again by `test/make_fake.py`.

## 8. How to run it
Python 3 with numpy, pandas and scipy; the tests also use statsmodels (versions used: numpy 1.26.4, pandas 2.2.3, statsmodels 0.14.6). From the folder `improved/`:
- `python3 code/run_all.py <inputs folder> --out out` runs the chain on a folder holding the post file and the two tag tables.
- `python3 test/run_tests.py` makes the made-up files from their seeds and runs the 16 checks (about 20 seconds).
- `python3 test/planted.py` plants the eighteen errors one at a time and shows that each is caught.

## 9. Files
No `original/` folder: the authors published no code or data.
`improved/`: `code/` (the chain and its settings), `test/` (generator of made-up files, second implementation of the panel, the paper's stated settings for the tests, tests, planted errors), `out/` (checks, planted errors, the list of choices, a run on the large made-up file), `inputs/` (what each input is and that none is public).

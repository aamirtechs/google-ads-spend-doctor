# google-ads-spend-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/google-ads-spend-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/google-ads-spend-doctor/issues)

A zero-dependency Python CLI that audits a Google Ads
search terms, keyword or campaign CSV export offline. It
answers the question every advertiser asks at month end:
which rows ate the budget and gave nothing back? It ranks
zero-conversion spend with a running total, flags cost per
conversion far above the account median, finds duplicate
keywords bidding against themselves, broad match waste,
low quality scores with real spend, paused rows still
showing cost, and device or location segments with spend
and no conversions. It also builds a suggested negative
keyword list from zero-conversion search terms.

It runs on your own machine, in CI, or inside an agency
script, with no account access, no API key and no network.
Ad data never leaves the file. That matters because the
usual free alternative, a grader tool, needs account
access and doubles as a lead funnel.

## Why this exists

Wasted spend is the normal state of a Google Ads account,
not the exception. WordStream 2025 data across about
15,666 accounts, reported by several 2026 audit guides,
found average waste of about 1,127 dollars a month on
non-converting clicks, about 29 percent of accounts with
zero conversions in 90 days, and 25 percent with no
negative keywords at all. A separate study summary of
133 million dollars of spend put median zero-conversion
search term spend at 39.4 percent of visible spend.

Read those numbers with care: WordStream's sample is
accounts that ran its free grader, so it skews toward
accounts with problems, and the figures describe that
sample, not every advertiser. Even discounted heavily,
they say the same thing this tool is built for. A large
share of spend sits in rows nobody has looked at, and an
export plus ten seconds of arithmetic finds most of it.

Sources: https://bananamarketings.com/blog/ppc-audit ,
https://kratly.ai/blog/google-ads-wasted-spend/ ,
https://aidevexpert.com/google-ads-waste-audit-small-business-budget-leaks/
and https://ivitskiy.com/blog/en/google-ads-audit-diagnostic-tree/

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install google-ads-spend-doctor
```

Or run it straight from the source checkout:

```bash
python3 google_ads_spend_doctor.py samples/sample.csv
```

## Input

One row per search term, keyword or campaign. Required
columns: `clicks`, `cost`, `conversions`. Optional
columns the checks use when present: `campaign`,
`ad_group`, `keyword`, `search_term`, `match_type`,
`impressions`, `conversion_value`, `ctr`, `avg_cpc`,
`quality_score`, `status`, `device`, `location`.

Header matching is case-insensitive and accepts the
Google Ads UI export spellings too, for example
`Ad group`, `Search term`, `Match type`, `Impr.`,
`Avg. CPC`, `Conv. value`, `Quality Score` and
`Cost (USD)`.

For Google Ads Editor keyword exports, the reader also accepts
`Keyword type`, `Criterion type` and `Type`. If the match type
column is absent, it reads `[red shoes]` as exact, `"red shoes"`
as phrase and `red shoes` as broad. The quotes for phrase match
must be part of the cell value (written as `"""red shoes"""` in
CSV). An explicit match type column takes precedence, even if a
cell is blank. Include clicks, cost and conversions in the export.

Two export quirks are handled and reported, never folded
into the numbers silently. Title and date range rows
above the real header are skipped and counted, and
`Total` rows at the bottom are skipped and counted, so
totals are never double counted. Currency symbols and
thousands separators in cost are accepted (`$1,250.00`),
`--` means no data, and fractional conversions from data
driven attribution (0.5 conversions) are real
conversions, never treated as zero.

CTR may be written as a percent (`5.00%` or `5`) or as a
decimal fraction (`0.05`). A bare value below 1 is read
as a fraction; exactly `1` is read as 1 percent.

## Usage

```bash
# Audit a search terms export (exit 1 if any error is found)
python3 google_ads_spend_doctor.py search-terms.csv

# CI gate: fail on warnings too
python3 google_ads_spend_doctor.py export.csv --strict

# Stricter waste bar, and judge CPA against your own target
python3 google_ads_spend_doctor.py export.csv --min-waste 25 --min-clicks 20 --target-cpa 40

# Write the suggested negative keyword list
python3 google_ads_spend_doctor.py export.csv --negatives-out negatives.csv

# Machine-readable findings for a fixing spreadsheet
python3 google_ads_spend_doctor.py export.csv --format csv --out findings.csv
python3 google_ads_spend_doctor.py export.csv --json
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `csv_file` | required | Google Ads CSV export path |
| `--format text\|json\|csv` | `text` | Report format; csv is one finding per row |
| `--json` | off | Shortcut for `--format json` |
| `--check` | off | CI gate: exit 1 when any error is found |
| `--strict` | off | Exit 1 on warnings as well as errors |
| `--fail-on error\|warning\|never` | `error` | Fail level; `--strict` and `--check` override it |
| `--min-waste COST` | `50` | Cost threshold for zero-conversion and segment findings, the negative list and the word summary |
| `--min-clicks CLICKS` | `10` | Minimum clicks before a zero-conversion row is an error |
| `--target-cpa COST` | twice median | Flag rows whose cost per conversion is above this |
| `--negatives-out FILE` | none | Write the suggested negative keyword list to this CSV file |
| `--verbose` | off | Show every finding, not just examples |
| `--max-examples N` | `3` | Example findings per check code in text mode |
| `--out FILE` | stdout | Write the report to a file |

Exit codes: 0 clean at the fail level, 1 findings at or
above the fail level, 2 file or usage error (missing
file, or missing clicks, cost or conversions columns, so
the file is not a Google Ads export).

## Example

Real output from the bundled messy sample
(`samples/sample.csv`, 18 rows after skipping 2 preamble
rows and 1 total row):

```text
google-ads-spend-doctor 1.0.0
Rows: 18
Health score: 46/100
Errors: 8  Warnings: 9
Skipped: 2 preamble row(s) above the header, 1 total row(s)

Cost: 2173.00  Impressions: 15400  Clicks: 698  Conversions: 43.5  Conversion value: 6980.00
CTR 4.53 percent  Avg. CPC 3.11  Cost per conversion 49.95  Median row CPA 25.00  ROAS 3.21
Zero-conversion spend: 308.00 across 7 row(s), 14.17 percent of cost. Broad match share of that waste: 79.55 percent

Top zero-conversion rows by wasted cost:
  free running shoes cost 120.00 clicks 80 running 120.00 (5.52 percent of spend)
  cheap sneakers near me cost 75.00 clicks 60 running 195.00 (8.97 percent of spend)
  shoe repair diy cost 50.00 clicks 25 running 245.00 (11.27 percent of spend)
  view cost cost 25.00 clicks 0 running 270.00 (12.43 percent of spend)
  value only cost 20.00 clicks 20 running 290.00 (13.35 percent of spend)
  mystery clicks cost 10.00 clicks 5 running 300.00 (13.81 percent of spend)
  shoe laces cost 8.00 clicks 8 running 308.00 (14.17 percent of spend)

Suggested negative keywords (zero conversions, cost at or above 50.00):
  free running shoes cost 120.00 clicks 80
  cheap sneakers near me cost 75.00 clicks 60
  shoe repair diy cost 50.00 clicks 25
```

The word summary and campaign and device breakdowns follow, then
every finding with its row, the search term or keyword,
what is wrong, and a fix hint. The sample exits 1.

The other bundled samples:

* `samples/clean.csv`: 6 rows, 0 errors, 0 warnings,
  health 100/100, exit 0. Cost 450.00, 22 conversions,
  zero-conversion spend 0.00.
* `samples/warnings-only.csv`: 5 rows, 0 errors,
  4 warnings (a duplicate keyword across ad groups, a
  quality score of 3 with 80.00 of spend, a paused row
  still showing cost, and a cost per conversion of
  120.00 against a 25.00 median), health 84/100, exit 0
  by default and exit 1 with `--strict`.

## What it checks

Errors:

* `zero_conversion_spend`: a row at or above
  `--min-waste` cost (default 50) and `--min-clicks`
  clicks (default 10) with zero conversions. Fractional
  conversions count as conversions. The message gives
  the row's share of account spend in the file.
* `clicks_without_impressions`: clicks with zero
  impressions, which cannot happen in a real export.
* `clicks_exceed_impressions`: more clicks than
  impressions, a CTR over 100 percent.
* `ctr_over_100`: the CTR column itself says over
  100 percent.
* `cost_without_clicks`: spend with zero clicks in a
  search export.
* `conversions_without_clicks`: conversions with zero
  clicks, the classic broken or double fired tracking
  smell.
* `negative_value`: negative impressions, clicks, cost
  or conversions.
* `quality_score_out_of_range`: a quality score outside
  1 to 10.
* `invalid_number`: a metric cell that is not a number.
  Currency symbols and thousands separators are fine.
* `bad_row`: more cells than the header, the sign of an
  unquoted comma shifting the columns.

Warnings:

* `high_cost_per_conversion`: cost per conversion above
  `--target-cpa`, or above twice the account median row
  CPA when no target is set (needs at least 3 converting
  rows; exactly at the threshold passes).
* `duplicate_keyword`: the same keyword and match type
  running in more than one ad group, the account bidding
  against itself. Same ad group and different match type
  are fine and never flagged.
* `broad_match_waste`: broad match is at least half of
  all zero-conversion spend and at least `--min-waste`
  in absolute terms.
* `low_quality_score`: quality score 4 or below with
  spend at or above `--min-waste`.
* `paused_with_cost`: status paused, removed or similar
  but the row still shows cost in the period.
* `segment_no_conversions`: a device or location
  segment with spend at or above `--min-waste` and zero
  conversions across all its rows.
* `conversion_value_without_conversions`: value with no
  conversion count, an attribution settings mismatch.
* `ctr_mismatch`, `avg_cpc_mismatch`: the reported rate
  disagrees with the raw columns, so one column came
  from a different date range or segment.
* `missing_cost`: blank cost counted as zero spend.
* `missing_label`: spend with no search term, keyword or
  campaign name to trace it to.
* `unknown_match_type`: a match type that is not broad,
  phrase or exact.

The summary also prints total cost, impressions, clicks,
conversions and conversion value, overall CTR, average
CPC, cost per conversion, median row CPA and ROAS, the
top ten zero-conversion rows by wasted cost with a
running total and share of spend, the suggested negative
keyword list, and per campaign and per device or
location breakdowns.

The negative keyword list holds zero-conversion search
terms whose summed cost is at or above `--min-waste`
(exactly at the threshold is included), deduplicated by
term across ad groups and sorted by cost. Keyword rows
are used instead when the file has no search term
column. `--negatives-out` writes it as CSV with a
suggested exact match type, ready to review before
uploading. Review it first: a term can be zero
conversion in this window and still be the right traffic.

### Words shared across search terms

The text report and `summary.ngram_waste` in JSON list the
top ten words by combined cost at or above `--min-waste`.
Only search terms with positive cost and an explicit zero
conversion count contribute. For example, three searches
containing `free` at 20 each show `free` at 60 even though
each search falls below the default threshold of 50.

Words are case-insensitive runs of at least three letters.
Each distinct word receives the row's cost and clicks once,
so totals for different words can overlap. This summary does
not affect findings, the health score or `--negatives-out`.

## Health score

```text
health = max(0, 100 - (100 * errors + 20 * warnings) // rows)
```

One error per row scores 0. A clean file scores 100. The
score is a triage number for comparing exports over
time, not a grade.

## Judgment calls

* Zero-conversion spend is an error, not a warning, once
  it passes both thresholds: it is the finding the tool
  exists for, and a CI gate should fail on it. Rows below
  either threshold still appear in the wasted cost list,
  they just do not fail the run. The clicks threshold
  keeps small samples from being judged; lower it for
  small accounts, raise it for big ones.
* The negative list uses the cost threshold only, with no
  clicks minimum. A term that already burned the money
  is worth reviewing as a negative however few clicks it
  took. Exactly at the threshold is included.
* High CPA is judged against twice the median row CPA,
  not the mean, so one expensive row cannot raise the
  bar for itself. With fewer than 3 converting rows the
  median is meaningless and the check stays off unless
  `--target-cpa` is set.
* Blank and `--` metrics count as zero for sums and
  checks, because that is what they mean in a Google Ads
  export, but a blank cost still warns: zero spend should
  be written as 0.
* A leading bound marker such as `< 10` impressions is
  read as the bound value. It is approximate, and the
  alternative of dropping the row would hide real spend.
* Optional columns that are absent entirely switch their
  checks off instead of flagging every row: no `device`
  column means no segment check, and likewise for
  `location`, `quality_score`, `status`, `match_type`,
  `ctr`, `avg_cpc` and `conversion_value`.
* Preamble and total rows are counted in the report, so
  a skipped row is never a silent surprise. A row is a
  total row when its campaign, ad group, keyword or
  search term starts with the word Total.

## Development

```bash
python3 -m unittest discover -s tests
```

118 tests, zero dependencies. Samples live in
`samples/` and are covered by the test suite, so the
numbers in this README cannot drift silently.

## License

MIT. Copyright (c) 2026 Amir Hussain.

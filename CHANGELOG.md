# Changelog

## Unreleased

* Show the top words in zero-conversion search terms by
  combined cost, with clicks, in text and JSON (`summary.ngram_waste`).

## 1.0.0 - 2026-12-15

Initial release.

* Offline audit of one Google Ads search terms, keyword
  or campaign CSV export, one row per search term,
  keyword or campaign. Header matching is
  case-insensitive and accepts Google Ads UI spellings
  such as Ad group, Search term, Impr., Avg. CPC,
  Conv. value and Cost (USD). A file missing clicks,
  cost or conversions is rejected with exit 2.
* Export quirks handled and counted in the report: title
  and date range preamble rows above the real header,
  Total rows at the bottom, currency symbols and
  thousands separators in cost, `--` for no data,
  fractional conversions from data driven attribution
  treated as real conversions, CTR as percent or decimal
  fraction.
* Errors: zero-conversion spend at or above
  `--min-waste` and `--min-clicks`, clicks with zero
  impressions, clicks exceeding impressions, CTR over
  100 percent, cost with zero clicks, conversions with
  zero clicks, negative metric values, quality score
  outside 1 to 10, invalid numbers, rows with more cells
  than the header.
* Warnings: cost per conversion above `--target-cpa` or
  twice the account median row CPA, duplicate keyword
  plus match type across ad groups, broad match at least
  half of zero-conversion spend, quality score 4 or
  below with real spend, paused or removed rows still
  showing cost, device or location segments with spend
  and no conversions, conversion value with zero
  conversions, CTR and avg. CPC disagreeing with the raw
  columns, blank cost, spend with no label, unknown
  match type.
* Report: rows, health score (100 minus (100 times
  errors plus 20 times warnings) divided by rows,
  floored at 0), skipped preamble and total row counts,
  total cost, impressions, clicks, conversions and
  conversion value, CTR, avg. CPC, cost per conversion,
  median row CPA, ROAS, zero-conversion spend and its
  share of cost, broad match share of waste, top ten
  zero-conversion rows with running total and share of
  spend, suggested negative keyword list, per campaign
  and per device or location breakdowns, top five fix
  codes, findings grouped by code with row, label,
  message and fix hint.
* Flags: `--format text|json|csv`, `--json`, `--check`,
  `--strict`, `--fail-on error|warning|never`,
  `--min-waste`, `--min-clicks`, `--target-cpa`,
  `--negatives-out`, `--verbose`, `--max-examples`,
  `--out`. Exit codes 0 clean at the fail level,
  1 findings at or above it, 2 file or usage error.
* Samples: `samples/clean.csv` (6 rows, health 100,
  exit 0), `samples/warnings-only.csv` (5 rows, 0
  errors, 4 warnings, health 84, exit 0 by default and
  1 with `--strict`), `samples/sample.csv` (18 rows
  after 2 preamble rows and 1 total row are skipped,
  8 errors, 9 warnings, health 46, exit 1).
* Judgment calls: zero-conversion spend past both
  thresholds is an error so a CI gate fails on it; the
  negative list uses the cost threshold only and
  includes exact threshold equality; high CPA uses
  twice the median row CPA and needs 3 converting rows;
  blank and `--` metrics count as zero but blank cost
  warns; absent optional columns switch their checks
  off.
* Zero dependencies, Python 3.9 or newer. 111 tests.

# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a search term n-gram waste report

Title: Group zero-conversion search terms by shared words

Description: Single search terms often sit below the
`--min-waste` threshold while the word they share, for
example "free" or "jobs", burns far more across dozens of
terms. Add a section that splits zero-conversion search
terms into single words, sums cost and clicks per word,
and lists the top words above the threshold. These are
the broad negatives worth adding first. Reuse the parsed
rows and skip words shorter than three letters.

Difficulty: Easy

Acceptance criteria: a fixture with three small
zero-conversion terms sharing one word reports that word
once with the summed cost; converting terms never
contribute; the clean, warnings-only and sample files
report exactly as before apart from the new section;
JSON gains an `ngram_waste` block; README and CHANGELOG
note the section; tests cover the shared word, a word
below threshold and a converting term with the word.

## 2. Support the Google Ads Editor export shape

Title: Accept Google Ads Editor CSV headers

Description: Google Ads Editor exports use their own
column names and write match type into the keyword text
itself, for example `[running shoes]` for exact and
`"running shoes"` for phrase. Accept the Editor header
spellings through the existing alias map, and when the
match type column is absent, derive it from the keyword
brackets and quotes so the duplicate and broad match
checks still work.

Difficulty: Medium

Acceptance criteria: an Editor-shaped fixture audits
with the same findings as the equivalent UI export;
bracketed and quoted keywords map to exact and phrase;
a present match type column always wins over the derived
one; existing samples report exactly as before; tests
cover each bracket shape and the column-wins case.

## 3. Add a second-file diff mode

Title: Add a diff mode comparing two exports

Description: Add a `--diff OLD.csv` flag that compares
two exports by campaign, ad group and search term or
keyword, and reports rows added, rows removed, and rows
whose cost, clicks or conversions moved by more than a
configurable percent. Month over month exports then
answer "what changed since last audit" without a
spreadsheet session. The normal audit of the new file
still runs.

Difficulty: Medium

Acceptance criteria: diffing the sample against the
clean file lists added and removed rows; a row whose
cost doubled is reported with old and new values; JSON
gains a `diff` block; running without `--diff` is
byte-identical to today; tests cover added, removed,
changed and unchanged.

## 4. Flag impression share lost to budget or rank

Title: Warn on campaigns losing impression share

Description: Campaign exports can carry Search lost IS
(budget) and Search lost IS (rank) columns, which this
tool currently ignores. When those columns exist, warn
on campaigns losing a large share, suggested default
20 percent, to budget while other campaigns in the same
file waste money on zero-conversion rows. That pairing
is the classic reallocation case: move budget from waste
to the campaign that is capped.

Difficulty: Easy

Acceptance criteria: a fixture with a budget-capped
campaign and a wasting campaign warns once and names
both; files without the columns report exactly as
before; a capped campaign with no waste anywhere stays
clean; README documents the code and the threshold;
tests cover the paired case, the no-waste case and the
absent columns.

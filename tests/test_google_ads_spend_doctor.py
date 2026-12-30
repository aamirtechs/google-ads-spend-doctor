import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import google_ads_spend_doctor as doc

HEADER = ["campaign", "ad_group", "keyword", "search_term",
          "match_type", "impressions", "clicks", "ctr",
          "avg_cpc", "cost", "conversions",
          "conversion_value", "quality_score", "status",
          "device"]
SAMPLES = os.path.join(os.path.dirname(__file__), "..",
                       "samples")


def base_row(**over):
    row = {h: "" for h in HEADER}
    row.update({
        "campaign": "Shoes", "ad_group": "Shoes A",
        "keyword": "running shoes",
        "search_term": "buy running shoes",
        "match_type": "Exact", "impressions": "1000",
        "clicks": "50", "ctr": "5.00%", "avg_cpc": "2.00",
        "cost": "100.00", "conversions": "5",
        "conversion_value": "500.00", "quality_score": "8",
        "status": "Enabled", "device": "Mobile phones",
    })
    row.update(over)
    return row


def write_csv(rows, header=HEADER, preamble=None):
    fd, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(fd, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        for line in preamble or []:
            writer.writerow(line)
        writer.writerow(header)
        for r in rows:
            if isinstance(r, dict):
                writer.writerow([r.get(h, "") for h in header])
            else:
                writer.writerow(r)
    return path


def audit_rows(rows, header=HEADER, preamble=None, **opts):
    path = write_csv(rows, header, preamble)
    try:
        loaded, _, col_for, meta = doc.load_rows(path)
    finally:
        os.unlink(path)
    full = {"preamble_rows": meta["preamble_rows"],
            "total_rows": meta["total_rows"]}
    for field in doc.FIELD_HEADERS:
        full["has_" + field + "_column"] = field in col_for
    full.update(opts)
    findings = doc.audit(loaded, full)
    return loaded, findings, full


def codes(findings):
    return [f.code for f in findings]


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = doc.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestLoadingAndParsing(unittest.TestCase):
    def test_snake_case_headers(self):
        rows, findings, _ = audit_rows([base_row()])
        self.assertEqual(len(rows), 1)
        self.assertEqual(findings, [])

    def test_google_ui_headers(self):
        header = ["Campaign", "Ad group", "Keyword",
                  "Search term", "Match type", "Impr.",
                  "Clicks", "CTR", "Avg. CPC", "Cost",
                  "Conversions", "Conv. value",
                  "Quality Score", "Status", "Device"]
        row = ["Shoes", "A", "kw", "term", "Exact", "1000",
               "50", "5.00%", "2.00", "100.00", "5", "500.00",
               "8", "Enabled", "Mobile phones"]
        rows, findings, _ = audit_rows([row], header=header)
        self.assertEqual(len(rows), 1)
        self.assertEqual(findings, [])

    def test_editor_keywords_match_ui_findings(self):
        header = ["Ad group", "Keyword text", "Clicks", "Cost",
                  "Conversions"]
        rows, findings, _ = audit_rows([
            ["A", "[red shoes]", 20, 50, 1],
            ["B", "[red shoes]", 20, 50, 1],
            ["C", '"red shoes"', 20, 50, 1],
            ["D", "blue shoes", 20, 100, 0],
        ], header=header)
        ui, expected, _ = audit_rows([
            ["A", "red shoes", 20, 50, 1, "Exact"],
            ["B", "red shoes", 20, 50, 1, "Exact"],
            ["C", "red shoes", 20, 50, 1, "Phrase"],
            ["D", "blue shoes", 20, 100, 0, "Broad"],
        ], header=header + ["Match type"])
        self.assertEqual([(r["keyword"], r["_match_type"]) for r in rows],
                         [(r["keyword"], r["_match_type"]) for r in ui])
        self.assertEqual([f.as_dict() for f in findings],
                         [f.as_dict() for f in expected])
        self.assertEqual(codes(findings).count("duplicate_keyword"), 1)
        self.assertIn("broad_match_waste", codes(findings))

    def test_editor_explicit_type_wins_even_when_blank(self):
        for column in ("Match type", "Keyword type", "Criterion type", "Type"):
            with self.subTest(column=column):
                header = ["Keyword", column, "Clicks", "Cost", "Conversions"]
                rows, _, _ = audit_rows([
                    ["[red shoes]", "Phrase", 1, 2, 1],
                    ['"blue shoes"', "", 1, 2, 1],
                ], header=header)
                self.assertEqual([r["_match_type"] for r in rows],
                                 ["phrase", None])

    def test_editor_does_not_infer_missing_or_partial_keywords(self):
        rows, _, _ = audit_rows(
            [[term, 1, 2, 1] for term in ("", "  ", "[broken", 'broken"', "[]")],
            header=["Keyword", "Clicks", "Cost", "Conversions"])
        self.assertTrue(all(r["_match_type"] is None for r in rows))

    def test_campaign_type_is_not_a_keyword_match_type(self):
        rows, findings, _ = audit_rows(
            [["Shoes", "Search", 1, 2, 1]],
            header=["Campaign", "Type", "Clicks", "Cost", "Conversions"])
        self.assertIsNone(rows[0]["_match_type"])
        self.assertNotIn("unknown_match_type", codes(findings))

    def test_cost_header_with_currency_note(self):
        header = ["campaign", "clicks", "Cost (USD)",
                  "conversions"]
        rows, _, _ = audit_rows(
            [["Shoes", "50", "100.00", "5"]], header=header)
        self.assertEqual(rows[0]["cost"], "100.00")

    def test_preamble_rows_skipped_and_counted(self):
        preamble = [["Search terms report"],
                    ["December 1, 2026 - December 14, 2026"]]
        rows, _, opts = audit_rows([base_row()],
                                   preamble=preamble)
        self.assertEqual(len(rows), 1)
        self.assertEqual(opts["preamble_rows"], 2)
        self.assertEqual(rows[0]["_row"], 4)

    def test_total_row_skipped_and_counted(self):
        total = base_row(campaign="Total", keyword="",
                         search_term="", cost="999.00")
        rows, findings, opts = audit_rows([base_row(), total])
        self.assertEqual(len(rows), 1)
        self.assertEqual(opts["total_rows"], 1)
        self.assertEqual(findings, [])

    def test_total_with_colon_skipped(self):
        total = base_row(campaign="Total: Shoes", cost="999")
        rows, _, opts = audit_rows([base_row(), total])
        self.assertEqual(len(rows), 1)
        self.assertEqual(opts["total_rows"], 1)

    def test_blank_rows_ignored(self):
        rows, findings, _ = audit_rows(
            [base_row(), [""] * len(HEADER), base_row(
                keyword="other", search_term="other term")])
        self.assertEqual(len(rows), 2)
        self.assertEqual(findings, [])

    def test_missing_required_column_raises(self):
        path = write_csv([["Shoes", "50"]],
                         header=["campaign", "clicks"])
        try:
            with self.assertRaises(doc.UsageError):
                doc.load_rows(path)
        finally:
            os.unlink(path)

    def test_empty_file_raises(self):
        fd, path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        try:
            with self.assertRaises(doc.UsageError):
                doc.load_rows(path)
        finally:
            os.unlink(path)

    def test_missing_file_exit_2(self):
        code, _, err = run_main(["/no/such/file.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_currency_symbol_and_thousands(self):
        value, err = doc.parse_number("$1,250.00")
        self.assertFalse(err)
        self.assertEqual(value, Decimal("1250.00"))

    def test_euro_symbol(self):
        value, err = doc.parse_number("€75.50")
        self.assertFalse(err)
        self.assertEqual(value, Decimal("75.50"))

    def test_parentheses_negative(self):
        value, err = doc.parse_number("(25.00)")
        self.assertFalse(err)
        self.assertEqual(value, Decimal("-25.00"))

    def test_double_dash_is_blank(self):
        self.assertEqual(doc.parse_number("--"), (None, False))
        self.assertEqual(doc.parse_number(""), (None, False))

    def test_bound_marker_value(self):
        value, err = doc.parse_number("< 10")
        self.assertFalse(err)
        self.assertEqual(value, Decimal("10"))

    def test_invalid_number_finding(self):
        _, findings, _ = audit_rows([base_row(cost="lots")])
        self.assertIn("invalid_number", codes(findings))

    def test_ctr_percent_sign(self):
        value, err = doc.parse_ctr("5.00%")
        self.assertFalse(err)
        self.assertEqual(value, Decimal("5.00"))

    def test_ctr_decimal_fraction(self):
        value, _ = doc.parse_ctr("0.05")
        self.assertEqual(value, Decimal("5.00"))

    def test_ctr_bare_number_is_percent(self):
        value, _ = doc.parse_ctr("5")
        self.assertEqual(value, Decimal("5"))

    def test_ctr_exactly_one_is_one_percent(self):
        value, _ = doc.parse_ctr("1")
        self.assertEqual(value, Decimal("1"))

    def test_ctr_zero(self):
        value, _ = doc.parse_ctr("0.00%")
        self.assertEqual(value, Decimal("0.00"))

    def test_extra_cells_bad_row(self):
        row = [base_row()[h] for h in HEADER] + ["oops"]
        _, findings, _ = audit_rows([row])
        self.assertIn("bad_row", codes(findings))

    def test_short_row_does_not_crash(self):
        _, findings, _ = audit_rows([["Shoes", "A", "kw"]])
        self.assertIsInstance(findings, list)

    def test_header_only_file_is_clean(self):
        path = write_csv([])
        try:
            code, out, _ = run_main([path])
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        self.assertIn("Rows: 0", out)
        self.assertIn("Health score: 100/100", out)


class TestZeroConversionWaste(unittest.TestCase):
    def waste_row(self, **over):
        defaults = {"conversions": "0",
                    "conversion_value": "0.00"}
        defaults.update(over)
        return base_row(**defaults)

    def test_zero_conversion_spend_is_error(self):
        _, findings, _ = audit_rows([self.waste_row()])
        self.assertIn("zero_conversion_spend", codes(findings))
        sev = [f.severity for f in findings
               if f.code == "zero_conversion_spend"][0]
        self.assertEqual(sev, "error")

    def test_below_min_waste_not_flagged(self):
        _, findings, _ = audit_rows([self.waste_row(
            cost="49.99", avg_cpc="1.00")])
        self.assertNotIn("zero_conversion_spend",
                         codes(findings))

    def test_exactly_min_waste_flagged(self):
        _, findings, _ = audit_rows([self.waste_row(
            cost="50.00", avg_cpc="1.00")])
        self.assertIn("zero_conversion_spend", codes(findings))

    def test_below_min_clicks_not_flagged(self):
        _, findings, _ = audit_rows([self.waste_row(
            clicks="9", impressions="180", avg_cpc="11.11")])
        self.assertNotIn("zero_conversion_spend",
                         codes(findings))

    def test_exactly_min_clicks_flagged(self):
        _, findings, _ = audit_rows([self.waste_row(
            clicks="10", impressions="200", avg_cpc="10.00")])
        self.assertIn("zero_conversion_spend", codes(findings))

    def test_fractional_conversions_not_zero(self):
        _, findings, _ = audit_rows([base_row(
            conversions="0.5", conversion_value="90.00")])
        self.assertNotIn("zero_conversion_spend",
                         codes(findings))

    def test_tiny_fractional_conversions_not_zero(self):
        _, findings, _ = audit_rows([base_row(
            conversions="0.01", conversion_value="2.00")])
        self.assertNotIn("zero_conversion_spend",
                         codes(findings))

    def test_zero_cost_zero_conversions_not_flagged(self):
        _, findings, _ = audit_rows([self.waste_row(
            cost="0.00", clicks="0", impressions="100",
            ctr="0.00%", avg_cpc="--")])
        self.assertNotIn("zero_conversion_spend",
                         codes(findings))

    def test_custom_min_waste(self):
        _, findings, _ = audit_rows(
            [self.waste_row(cost="30.00", avg_cpc="0.60")],
            min_waste=Decimal("25"))
        self.assertIn("zero_conversion_spend", codes(findings))

    def test_custom_min_clicks(self):
        _, findings, _ = audit_rows(
            [self.waste_row(clicks="5", impressions="100",
                            avg_cpc="20.00")],
            min_clicks=5)
        self.assertIn("zero_conversion_spend", codes(findings))

    def test_share_of_spend_in_message(self):
        rows = [base_row(), self.waste_row(
            keyword="junk", search_term="junk term")]
        _, findings, _ = audit_rows(rows)
        msg = [f.message for f in findings
               if f.code == "zero_conversion_spend"][0]
        self.assertIn("50.00 percent", msg)

    def test_wasted_rows_sorted_with_running_total(self):
        rows = [
            self.waste_row(keyword="a", search_term="a term",
                           cost="60.00", avg_cpc="1.20"),
            self.waste_row(keyword="b", search_term="b term",
                           cost="120.00", avg_cpc="2.40"),
            base_row(),
        ]
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        top = summary["top_wasted_rows"]
        self.assertEqual([t["label"] for t in top],
                         ["b term", "a term"])
        self.assertEqual(top[0]["running_total"], "120.00")
        self.assertEqual(top[1]["running_total"], "180.00")

    def test_waste_share_summary(self):
        rows = [base_row(cost="300.00", avg_cpc="6.00"),
                self.waste_row()]
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual(summary["zero_conversion_cost"],
                         "100.00")
        self.assertEqual(summary["waste_share_percent"],
                         "25.00")

    def test_zero_cost_account_no_division_by_zero(self):
        rows = [base_row(cost="0.00", clicks="0",
                         impressions="100", ctr="0.00%",
                         avg_cpc="--", conversions="0",
                         conversion_value="0.00")]
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual(summary["total_cost"], "0.00")
        self.assertEqual(summary["waste_share_percent"],
                         "0.00")
        self.assertEqual(summary["health_score"], 100)


class TestNgramWaste(unittest.TestCase):
    def test_shared_word_across_small_search_terms(self):
        path = write_csv([
            ["Free red", "20", "1", "0"],
            ["free-blue", "20", "2", "0.0"],
            ["free FREE bag", "20", "3", "0"],
            ["free extra", "90", "4", "0.5"],
        ], header=["search_term", "cost", "clicks", "conversions"])
        self.addCleanup(os.unlink, path)
        code, out, _ = run_main([path, "--json", "--min-waste", "60"])
        self.assertEqual(code, 0)
        summary = json.loads(out)["summary"]
        self.assertEqual(summary["ngram_waste"], [
            {"word": "free", "cost": "60.00", "clicks": "6"}])
        self.assertEqual(summary["negative_candidates"], [])
        _, text, _ = run_main([path])
        self.assertIn("  free cost 60.00 clicks 6", text)
        _, out, _ = run_main([path, "--json", "--min-waste", "61"])
        self.assertEqual(json.loads(out)["summary"]["ngram_waste"], [])

    def test_only_explicit_zero_conversion_search_terms(self):
        rows = [base_row(conversions=value)
                for value in ("", "--", "bad", "-1", "1")]
        rows.append(base_row(search_term="", conversions="0"))
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual(summary["ngram_waste"], [])

    def test_short_words_and_cost_ties(self):
        rows = [base_row(search_term="by café, zoo ²²²", conversions="0"),
                base_row(search_term="zoo hat", conversions="0")]
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual([w["word"] for w in summary["ngram_waste"]],
                         ["zoo", "café", "hat"])


class TestNegatives(unittest.TestCase):
    def candidates(self, rows, min_waste=Decimal("50")):
        loaded, _, _ = audit_rows(rows)
        return doc.negative_candidates(loaded, min_waste)

    def waste(self, term, cost, **over):
        defaults = {"search_term": term, "keyword": term,
                    "conversions": "0",
                    "conversion_value": "0.00", "cost": cost}
        defaults.update(over)
        return base_row(**defaults)

    def test_exact_threshold_included(self):
        result = self.candidates([self.waste("diy repair",
                                             "50.00")])
        self.assertEqual([e["term"] for e in result],
                         ["diy repair"])

    def test_below_threshold_excluded(self):
        result = self.candidates([self.waste("diy repair",
                                             "49.99")])
        self.assertEqual(result, [])

    def test_converting_term_excluded(self):
        result = self.candidates([base_row(cost="500.00")])
        self.assertEqual(result, [])

    def test_fractional_conversion_term_excluded(self):
        result = self.candidates([base_row(
            conversions="0.5", cost="500.00")])
        self.assertEqual(result, [])

    def test_duplicate_terms_summed(self):
        rows = [self.waste("Free Shoes", "30.00"),
                self.waste("free shoes", "25.00",
                           ad_group="Shoes B")]
        result = self.candidates(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["cost"], Decimal("55.00"))

    def test_sorted_by_cost_descending(self):
        rows = [self.waste("small waste", "60.00"),
                self.waste("big waste", "200.00")]
        result = self.candidates(rows)
        self.assertEqual([e["term"] for e in result],
                         ["big waste", "small waste"])

    def test_keyword_fallback_without_search_terms(self):
        header = [h for h in HEADER if h != "search_term"]
        rows = [self.waste("junk keyword", "80.00")]
        loaded, _, _ = audit_rows(rows, header=header)
        result = doc.negative_candidates(loaded,
                                         Decimal("50"))
        self.assertEqual([e["term"] for e in result],
                         ["junk keyword"])


class TestIntegrityChecks(unittest.TestCase):
    def test_clicks_without_impressions(self):
        _, findings, _ = audit_rows([base_row(
            impressions="0", clicks="5", ctr="--",
            cost="10.00", avg_cpc="2.00", conversions="0",
            conversion_value="0.00")])
        self.assertIn("clicks_without_impressions",
                      codes(findings))

    def test_clicks_exceed_impressions(self):
        _, findings, _ = audit_rows([base_row(
            impressions="40", clicks="50", ctr="--")])
        self.assertIn("clicks_exceed_impressions",
                      codes(findings))

    def test_ctr_over_100(self):
        _, findings, _ = audit_rows([base_row(ctr="150.00%")])
        self.assertIn("ctr_over_100", codes(findings))

    def test_ctr_exactly_100_ok(self):
        _, findings, _ = audit_rows([base_row(
            impressions="50", clicks="50", ctr="100.00%")])
        self.assertNotIn("ctr_over_100", codes(findings))
        self.assertNotIn("clicks_exceed_impressions",
                         codes(findings))

    def test_ctr_mismatch(self):
        _, findings, _ = audit_rows([base_row(ctr="9.00%")])
        self.assertIn("ctr_mismatch", codes(findings))

    def test_ctr_within_tolerance_ok(self):
        _, findings, _ = audit_rows([base_row(ctr="5.40%")])
        self.assertNotIn("ctr_mismatch", codes(findings))

    def test_ctr_decimal_fraction_matches(self):
        _, findings, _ = audit_rows([base_row(ctr="0.05")])
        self.assertNotIn("ctr_mismatch", codes(findings))

    def test_cost_without_clicks(self):
        _, findings, _ = audit_rows([base_row(
            clicks="0", ctr="0.00%", avg_cpc="--",
            cost="25.00", conversions="0",
            conversion_value="0.00")])
        self.assertIn("cost_without_clicks", codes(findings))

    def test_conversions_without_clicks(self):
        _, findings, _ = audit_rows([base_row(
            clicks="0", ctr="0.00%", avg_cpc="--",
            cost="0.00", conversions="2")])
        self.assertIn("conversions_without_clicks",
                      codes(findings))

    def test_conversion_value_without_conversions(self):
        _, findings, _ = audit_rows([base_row(
            conversions="0", conversion_value="80.00",
            cost="20.00", avg_cpc="0.40")])
        self.assertIn(
            "conversion_value_without_conversions",
            codes(findings))

    def test_avg_cpc_mismatch(self):
        _, findings, _ = audit_rows([base_row(
            avg_cpc="9.99")])
        self.assertIn("avg_cpc_mismatch", codes(findings))

    def test_avg_cpc_within_tolerance_ok(self):
        _, findings, _ = audit_rows([base_row(
            avg_cpc="2.05")])
        self.assertNotIn("avg_cpc_mismatch", codes(findings))

    def test_negative_cost(self):
        _, findings, _ = audit_rows([base_row(cost="-5.00")])
        self.assertIn("negative_value", codes(findings))

    def test_negative_clicks(self):
        _, findings, _ = audit_rows([base_row(clicks="-3")])
        self.assertIn("negative_value", codes(findings))

    def test_quality_score_out_of_range(self):
        _, findings, _ = audit_rows([base_row(
            quality_score="42")])
        self.assertIn("quality_score_out_of_range",
                      codes(findings))

    def test_quality_score_zero_ignored(self):
        _, findings, _ = audit_rows([base_row(
            quality_score="0")])
        self.assertEqual(findings, [])

    def test_quality_score_dashes_ignored(self):
        _, findings, _ = audit_rows([base_row(
            quality_score="--")])
        self.assertEqual(findings, [])

    def test_missing_cost_warning(self):
        _, findings, _ = audit_rows([base_row(cost="",
                                              avg_cpc="--")])
        self.assertIn("missing_cost", codes(findings))

    def test_missing_label_warning(self):
        _, findings, _ = audit_rows([base_row(
            campaign="", keyword="", search_term="")])
        self.assertIn("missing_label", codes(findings))

    def test_unknown_match_type(self):
        _, findings, _ = audit_rows([base_row(
            match_type="Fuzzy")])
        self.assertIn("unknown_match_type", codes(findings))

    def test_match_type_with_match_suffix(self):
        _, findings, _ = audit_rows([base_row(
            match_type="Exact match")])
        self.assertEqual(findings, [])


class TestQualityAndStructure(unittest.TestCase):
    def test_low_quality_score_with_spend(self):
        _, findings, _ = audit_rows([base_row(
            quality_score="3")])
        self.assertIn("low_quality_score", codes(findings))

    def test_quality_score_four_is_low(self):
        _, findings, _ = audit_rows([base_row(
            quality_score="4")])
        self.assertIn("low_quality_score", codes(findings))

    def test_quality_score_five_ok(self):
        _, findings, _ = audit_rows([base_row(
            quality_score="5")])
        self.assertNotIn("low_quality_score", codes(findings))

    def test_low_quality_score_small_spend_ok(self):
        _, findings, _ = audit_rows([base_row(
            quality_score="2", cost="10.00", avg_cpc="0.20")])
        self.assertNotIn("low_quality_score", codes(findings))

    def test_paused_with_cost(self):
        _, findings, _ = audit_rows([base_row(status="Paused")])
        self.assertIn("paused_with_cost", codes(findings))

    def test_removed_with_cost(self):
        _, findings, _ = audit_rows([base_row(
            status="Removed")])
        self.assertIn("paused_with_cost", codes(findings))

    def test_paused_zero_cost_ok(self):
        _, findings, _ = audit_rows([base_row(
            status="Paused", cost="0.00", clicks="0",
            impressions="100", ctr="0.00%", avg_cpc="--",
            conversions="0", conversion_value="0.00")])
        self.assertNotIn("paused_with_cost", codes(findings))

    def test_duplicate_keyword_across_ad_groups(self):
        rows = [base_row(),
                base_row(ad_group="Shoes B",
                         search_term="running shoes sale")]
        _, findings, _ = audit_rows(rows)
        self.assertIn("duplicate_keyword", codes(findings))

    def test_duplicate_same_ad_group_ok(self):
        rows = [base_row(),
                base_row(search_term="running shoes sale")]
        _, findings, _ = audit_rows(rows)
        self.assertNotIn("duplicate_keyword", codes(findings))

    def test_duplicate_different_match_type_ok(self):
        rows = [base_row(),
                base_row(ad_group="Shoes B",
                         match_type="Broad",
                         search_term="running shoes sale")]
        _, findings, _ = audit_rows(rows)
        self.assertNotIn("duplicate_keyword", codes(findings))

    def test_duplicate_normalizes_case_and_spaces(self):
        rows = [base_row(keyword="Running  Shoes"),
                base_row(ad_group="Shoes B",
                         keyword="running shoes",
                         search_term="sale")]
        _, findings, _ = audit_rows(rows)
        self.assertIn("duplicate_keyword", codes(findings))

    def converting(self, keyword, cost, conv):
        cpc = Decimal(cost) / 50
        return base_row(keyword=keyword, search_term=keyword,
                        cost=cost, conversions=conv,
                        avg_cpc=str(cpc))

    def test_high_cpa_vs_median(self):
        rows = [self.converting("a", "100.00", "5"),
                self.converting("b", "100.00", "5"),
                self.converting("c", "100.00", "5"),
                self.converting("d", "200.00", "1")]
        _, findings, _ = audit_rows(rows)
        self.assertIn("high_cost_per_conversion",
                      codes(findings))

    def test_cpa_exactly_at_threshold_ok(self):
        rows = [self.converting("a", "100.00", "5"),
                self.converting("b", "100.00", "5"),
                self.converting("c", "100.00", "5"),
                self.converting("d", "40.00", "1")]
        _, findings, _ = audit_rows(rows)
        self.assertNotIn("high_cost_per_conversion",
                         codes(findings))

    def test_target_cpa_overrides_median(self):
        rows = [self.converting("a", "100.00", "5")]
        _, findings, _ = audit_rows(
            rows, target_cpa=Decimal("15"))
        self.assertIn("high_cost_per_conversion",
                      codes(findings))

    def test_target_cpa_exactly_met_ok(self):
        rows = [self.converting("a", "100.00", "5")]
        _, findings, _ = audit_rows(
            rows, target_cpa=Decimal("20"))
        self.assertNotIn("high_cost_per_conversion",
                         codes(findings))

    def test_median_cpa_needs_three_rows(self):
        rows = [self.converting("a", "100.00", "5"),
                self.converting("b", "500.00", "1")]
        _, findings, _ = audit_rows(rows)
        self.assertNotIn("high_cost_per_conversion",
                         codes(findings))

    def broad_waste_rows(self, broad_cost, exact_cost):
        return [
            base_row(keyword="broad kw", search_term="broad",
                     match_type="Broad", cost=broad_cost,
                     avg_cpc=str(Decimal(broad_cost) / 50),
                     conversions="0", conversion_value="0.00"),
            base_row(keyword="exact kw", search_term="exact",
                     cost=exact_cost,
                     avg_cpc=str(Decimal(exact_cost) / 50),
                     conversions="0", conversion_value="0.00"),
        ]

    def test_broad_match_waste(self):
        _, findings, _ = audit_rows(
            self.broad_waste_rows("150.00", "50.00"))
        self.assertIn("broad_match_waste", codes(findings))

    def test_broad_share_below_half_ok(self):
        _, findings, _ = audit_rows(
            self.broad_waste_rows("60.00", "140.00"))
        self.assertNotIn("broad_match_waste", codes(findings))

    def test_broad_waste_below_min_waste_ok(self):
        _, findings, _ = audit_rows(
            self.broad_waste_rows("40.00", "10.00"))
        self.assertNotIn("broad_match_waste", codes(findings))

    def test_device_segment_no_conversions(self):
        rows = [base_row(),
                base_row(keyword="tablet kw",
                         search_term="tablet term",
                         device="Tablets", cost="75.00",
                         avg_cpc="1.50", conversions="0",
                         conversion_value="0.00")]
        _, findings, _ = audit_rows(rows)
        self.assertIn("segment_no_conversions",
                      codes(findings))

    def test_location_segment_no_conversions(self):
        header = HEADER + ["location"]
        row = base_row(keyword="loc kw", search_term="loc",
                       cost="80.00", avg_cpc="1.60",
                       conversions="0",
                       conversion_value="0.00")
        row["location"] = "Nevada"
        _, findings, _ = audit_rows([base_row(), row],
                                    header=header)
        seg = [f for f in findings
               if f.code == "segment_no_conversions"]
        self.assertTrue(any("Nevada" in f.label
                            for f in seg))

    def test_segment_with_conversions_ok(self):
        _, findings, _ = audit_rows([base_row(
            device="Tablets")])
        self.assertNotIn("segment_no_conversions",
                         codes(findings))

    def test_segment_below_min_waste_ok(self):
        rows = [base_row(keyword="t", search_term="t term",
                         device="Tablets", cost="30.00",
                         avg_cpc="0.60", conversions="0",
                         conversion_value="0.00")]
        _, findings, _ = audit_rows(rows)
        self.assertNotIn("segment_no_conversions",
                         codes(findings))

    def test_no_device_column_no_segment_check(self):
        header = [h for h in HEADER if h != "device"]
        rows = [base_row(cost="80.00", avg_cpc="1.60",
                         conversions="0",
                         conversion_value="0.00")]
        _, findings, _ = audit_rows(rows, header=header)
        self.assertNotIn("segment_no_conversions",
                         codes(findings))


class TestCliAndSamples(unittest.TestCase):
    def sample_path(self, name):
        return os.path.join(SAMPLES, name)

    def test_clean_sample(self):
        code, out, _ = run_main([self.sample_path("clean.csv")])
        self.assertEqual(code, 0)
        self.assertIn("Rows: 6", out)
        self.assertIn("Health score: 100/100", out)
        self.assertIn("Errors: 0  Warnings: 0", out)

    def test_messy_sample(self):
        code, out, _ = run_main(
            [self.sample_path("sample.csv")])
        self.assertEqual(code, 1)
        self.assertIn("Rows: 18", out)
        self.assertIn("Health score: 46/100", out)
        self.assertIn("Errors: 8  Warnings: 9", out)
        self.assertIn("Skipped: 2 preamble row(s)", out)
        self.assertIn("1 total row(s)", out)
        self.assertIn("Zero-conversion spend: 308.00", out)

    def test_warnings_only_sample(self):
        code, out, _ = run_main(
            [self.sample_path("warnings-only.csv")])
        self.assertEqual(code, 0)
        self.assertIn("Rows: 5", out)
        self.assertIn("Health score: 84/100", out)
        self.assertIn("Errors: 0  Warnings: 4", out)

    def test_warnings_only_strict_fails(self):
        code, _, _ = run_main(
            [self.sample_path("warnings-only.csv"),
             "--strict"])
        self.assertEqual(code, 1)

    def test_warnings_only_check_passes(self):
        code, _, _ = run_main(
            [self.sample_path("warnings-only.csv"),
             "--check"])
        self.assertEqual(code, 0)

    def test_fail_on_never(self):
        code, _, _ = run_main([self.sample_path("sample.csv"),
                               "--fail-on", "never"])
        self.assertEqual(code, 0)

    def test_fail_on_warning(self):
        code, _, _ = run_main(
            [self.sample_path("warnings-only.csv"),
             "--fail-on", "warning"])
        self.assertEqual(code, 1)

    def test_json_output(self):
        code, out, _ = run_main([self.sample_path("sample.csv"),
                                 "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data["tool"],
                         "google-ads-spend-doctor")
        self.assertEqual(data["summary"]["rows"], 18)
        self.assertEqual(data["summary"]["errors"], 8)
        self.assertEqual(
            data["summary"]["findings_by_code"]
            ["zero_conversion_spend"], 3)
        self.assertEqual(
            len(data["summary"]["negative_candidates"]), 3)
        self.assertTrue(data["findings"])

    def test_csv_format(self):
        code, out, _ = run_main([self.sample_path("sample.csv"),
                                 "--format", "csv"])
        self.assertEqual(code, 1)
        lines = out.strip().splitlines()
        self.assertEqual(
            lines[0], "severity,code,row,label,message,fix")
        self.assertEqual(len(lines), 1 + 17)

    def test_out_file(self):
        fd, out_path = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        try:
            code, out, _ = run_main(
                [self.sample_path("clean.csv"),
                 "--out", out_path])
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            with open(out_path, encoding="utf-8") as fh:
                self.assertIn("Health score: 100/100",
                              fh.read())
        finally:
            os.unlink(out_path)

    def test_negatives_out_file(self):
        fd, neg_path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        try:
            code, _, _ = run_main(
                [self.sample_path("sample.csv"),
                 "--negatives-out", neg_path])
            self.assertEqual(code, 1)
            with open(neg_path, newline="",
                      encoding="utf-8") as fh:
                rows = list(csv.reader(fh))
            self.assertEqual(rows[0][0], "negative_keyword")
            self.assertEqual(
                [r[0] for r in rows[1:]],
                ["free running shoes",
                 "cheap sneakers near me",
                 "shoe repair diy"])
            self.assertEqual(rows[3][4], "50.00")
        finally:
            os.unlink(neg_path)

    def test_negatives_out_empty_still_writes_header(self):
        fd, neg_path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        try:
            code, _, _ = run_main(
                [self.sample_path("clean.csv"),
                 "--negatives-out", neg_path])
            self.assertEqual(code, 0)
            with open(neg_path, encoding="utf-8") as fh:
                lines = fh.read().strip().splitlines()
            self.assertEqual(len(lines), 1)
        finally:
            os.unlink(neg_path)

    def test_min_waste_flag_changes_negatives(self):
        code, out, _ = run_main(
            [self.sample_path("sample.csv"), "--json",
             "--min-waste", "100"])
        data = json.loads(out)
        terms = [n["term"] for n in
                 data["summary"]["negative_candidates"]]
        self.assertEqual(terms, ["free running shoes"])

    def test_target_cpa_flag(self):
        code, out, _ = run_main(
            [self.sample_path("clean.csv"), "--json",
             "--target-cpa", "10"])
        data = json.loads(out)
        self.assertEqual(
            data["summary"]["findings_by_code"]
            ["high_cost_per_conversion"], 6)
        self.assertEqual(code, 0)

    def test_health_formula(self):
        rows = [base_row(status="Paused"),
                base_row(keyword="b", search_term="b term")]
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual(summary["warnings"], 1)
        self.assertEqual(summary["health_score"], 90)

    def test_per_campaign_summary(self):
        rows = [base_row(),
                base_row(campaign="Hats", keyword="hats",
                         search_term="hats", cost="50.00",
                         avg_cpc="1.00", conversions="0",
                         conversion_value="0.00")]
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        by_name = {c["campaign"]: c
                   for c in summary["per_campaign"]}
        self.assertEqual(
            by_name["Hats"]["zero_conversion_cost"], "50.00")
        self.assertEqual(by_name["Hats"]
                         ["waste_share_percent"], "100.00")

    def test_segment_summary(self):
        loaded, findings, opts = audit_rows([base_row()])
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual(summary["segments"]["device"][0]
                         ["value"], "Mobile phones")

    def test_top_wasted_capped_at_ten(self):
        rows = []
        for i in range(12):
            rows.append(base_row(
                keyword="kw%d" % i,
                search_term="term %d" % i, cost="60.00",
                avg_cpc="1.20", conversions="0",
                conversion_value="0.00"))
        loaded, findings, opts = audit_rows(rows)
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual(len(summary["top_wasted_rows"]), 10)
        self.assertEqual(summary["zero_conversion_rows"], 12)

    def test_summary_rates(self):
        loaded, findings, opts = audit_rows([base_row()])
        summary = doc.summarize(loaded, findings, opts)
        self.assertEqual(summary["ctr_percent"], "5.00")
        self.assertEqual(summary["avg_cpc"], "2.00")
        self.assertEqual(summary["cost_per_conversion"],
                         "20.00")
        self.assertEqual(summary["roas"], "5.00")

    def test_version_flag(self):
        out = io.StringIO()
        with redirect_stdout(out):
            with self.assertRaises(SystemExit) as ctx:
                doc.main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("google-ads-spend-doctor 1.0.0",
                      out.getvalue())

    def test_verbose_shows_all_findings(self):
        rows = [base_row(keyword="kw%d" % i,
                         search_term="term %d" % i,
                         status="Paused") for i in range(5)]
        path = write_csv(rows)
        try:
            _, out, _ = run_main([path, "--verbose"])
            _, out_short, _ = run_main([path])
        finally:
            os.unlink(path)
        self.assertNotIn("and 2 more", out)
        self.assertIn("and 2 more", out_short)


if __name__ == "__main__":
    unittest.main()

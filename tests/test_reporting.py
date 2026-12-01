import csv
import io
from unittest import TestCase

from datapulse.quality import Finding, Rule, Validation
from datapulse.reporting import report_csv


class ReportTests(TestCase):
    def test_export_preserves_counts_and_escapes_formula_headers(self):
        result = Validation(None, 8, 1, (Finding("r1", Rule("email", (0,)), 4, 1, None),))
        report = report_csv(result, ("=1+2",))
        entry, = csv.DictReader(io.StringIO(report))
        self.assertEqual(entry["Columns"], "'=1+2")
        self.assertEqual(entry["Eligible rows"], "4")
        self.assertEqual(entry["Failed rows"], "1")
        self.assertEqual(entry["Failure rate (%)"], "25.00")

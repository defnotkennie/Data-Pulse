from pathlib import Path
from unittest import TestCase

from datapulse.intake import read_csv
from datapulse.quality import Rule, profile, validate
from datapulse.spark import local_spark, to_dataframe


class QualityTests(TestCase):
    def test_demo_counts_and_overlapping_failures(self):
        demo = Path(__file__).resolve().parents[1] / "data" / "demo.csv"
        dataset = read_csv(demo.read_bytes())
        spark = local_spark()
        self.addCleanup(spark.stop)
        frame = to_dataframe(spark, dataset)
        rows, columns = profile(frame, dataset.headers)
        self.assertEqual(rows, 8)
        self.assertEqual((columns[0].distinct, columns[1].missing), (6, 1))
        result = validate(frame, (
            Rule("duplicate_row"), Rule("duplicate_key", (0,)), Rule("required", (1,)),
            Rule("email", (2,)), Rule("date", (3,)), Rule("decimal", (4,)),
        ))
        self.assertEqual(result.affected_rows, 7)
        self.assertEqual([item.failed_rows for item in result.findings], [2, 4, 1, 1, 1, 1])
        self.assertEqual([item.groups for item in result.findings[:2]], [1, 2])
        self.assertEqual(validate(frame, ()).affected_rows, 0)

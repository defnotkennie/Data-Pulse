from pathlib import Path
from unittest import TestCase

from datapulse.intake import read_csv
from datapulse.spark import local_spark, to_dataframe


class SparkIntakeTests(TestCase):
    def test_demo_preserves_its_fields_in_spark(self):
        demo = Path(__file__).resolve().parents[1] / "data" / "demo.csv"
        dataset = read_csv(demo.read_bytes())
        spark = local_spark()
        self.addCleanup(spark.stop)

        frame = to_dataframe(spark, dataset)
        self.assertEqual(frame.count(), 8)
        self.assertEqual(frame.where(frame.c0 == "00101").count(), 2)
        self.assertEqual(frame.where(frame.c1 == "").count(), 1)

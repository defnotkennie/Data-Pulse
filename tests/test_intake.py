from pathlib import Path
from unittest import TestCase

from datapulse.intake import CsvInputError, read_csv


class IntakeTests(TestCase):
    def test_demo_loads_as_text(self):
        demo = Path(__file__).resolve().parents[1] / "data" / "demo.csv"
        dataset = read_csv(demo.read_bytes())
        self.assertEqual(len(dataset.records), 8)
        self.assertEqual(dataset.records[0][0], "00101")
        self.assertEqual(dataset.records[4][1], "")

    def test_preserves_bom_quoted_newlines_and_whitespace(self):
        dataset = read_csv(b'\xef\xbb\xbfid,note\r\n001," a, b\r\nc "\r\n')
        self.assertEqual(dataset.headers, ("id", "note"))
        self.assertEqual(dataset.records, (("001", " a, b\r\nc "),))

    def test_rejects_invalid_uploads(self):
        for source, message in (
            (b"", "header"),
            (b"a,A\n1,2", "unique"),
            (b"a,b\n1", "1 field\\."),
            (b'a\n"unterminated', "quoting"),
            (b"a\n\xff", "UTF-8"),
        ):
            with self.subTest(source=source), self.assertRaisesRegex(CsvInputError, message):
                read_csv(source)

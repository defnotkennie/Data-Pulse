import csv
import io
import os
from contextlib import nullcontext
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from datapulse.reporting import report_csv


class DashboardTests(TestCase):
    def test_bundled_demo_shows_quality_results(self):
        app = Path(__file__).resolve().parents[1] / "app.py"
        view = AppTest.from_file(str(app), default_timeout=120).run()
        self.assertFalse(view.exception)
        next(button for button in view.button if button.label == "Run validation").click()
        view.run()
        self.assertFalse(view.exception)
        self.assertFalse(view.error)
        self.assertEqual({metric.label: metric.value for metric in view.metric}, {
            "Rows checked": "8", "Affected rows": "7", "Rule failures": "10",
        })
        self.assertEqual(view.get("download_button")[0].label, "Download validation report")
        dataset = view.session_state["dataset"][1]
        result = view.session_state["analysis"][2]
        entries = csv.DictReader(io.StringIO(report_csv(result, dataset.headers)))
        self.assertEqual(sum(int(entry["Failed rows"]) for entry in entries), 10)
        view.selectbox[0].select(2).run()
        self.assertFalse(view.exception)
        self.assertEqual(len(view.dataframe[-1].value), 1)

        live = os.getenv("DATAPULSE_TEST_OLLAMA") == "1"
        model = nullcontext() if live else patch(
            "datapulse.kenny.Client", side_effect=ConnectionError("offline")
        )
        with model:
            next(button for button in view.button if button.label == "Generate Kenny's summary").click()
            view.run()
        self.assertFalse(view.exception)
        self.assertIn("7 of 8 rows", view.text[1].value)
        self.assertIn("Local Ollama" if live else "Local templates", [item.value for item in view.caption])

        view.get("file_uploader")[0].upload("invalid.csv", b"id,email\n1", "text/csv")
        view.run()
        self.assertFalse(view.exception)
        self.assertIn("has 1 field. Expected 2.", view.error[0].value)
        self.assertFalse(view.metric)

        view.get("file_uploader")[0].clear().upload("custom.csv", b"id,name\n0001,Lee\n0001,Lee", "text/csv")
        view.run()
        next(button for button in view.button if button.label == "Run validation").click()
        view.run()
        self.assertFalse(view.exception)
        self.assertFalse(view.error)
        self.assertEqual({metric.label: metric.value for metric in view.metric}, {
            "Rows checked": "2", "Affected rows": "2", "Rule failures": "2",
        })
        self.assertEqual(view.dataframe[-1].value["id"].tolist(), ["0001", "0001"])
        self.assertFalse(view.text)

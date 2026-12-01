from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest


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
        view.selectbox[0].select(2).run()
        self.assertFalse(view.exception)
        self.assertEqual(len(view.dataframe[-1].value), 1)

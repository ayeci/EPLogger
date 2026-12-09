"""Verify dashboard read endpoints via Flask's test client, without live data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import app


class DashboardJSONTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.csv_path = Path(directory.name) / "sample.csv"
        csv_patch = patch("api.PUBLIC_CSV", str(self.csv_path))
        csv_patch.start()
        self.addCleanup(csv_patch.stop)
        self.client = app.test_client()

    def get_json(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/json")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertNotIn("Access-Control-Allow-Origin", response.headers)

        def reject_nonfinite(value):
            self.fail(f"Unexpected non-JSON number: {value}")

        return json.loads(response.get_data(as_text=True), parse_constant=reject_nonfinite)

    def test_empty_endpoints(self):
        self.assertEqual(self.get_json("/api.py")["labels"], [])
        self.assertEqual(self.get_json("/api_analysis.py")["monthly_labels"], [])

    def test_data_and_date_filter(self):
        self.csv_path.write_text(
            "date,time,gen,cons,sell,buy,charge,discharge,蓄電残量(SOC)[%]\n"
            "2026/01/03,12:00,1,2,0.1,1,0.1,0.2,\n"
            "2026/01/04,12:00,2,3,0.2,1,0.1,0.2,41\n",
            encoding="utf-8-sig",
        )
        graph = self.get_json("/api.py?since=20260104&until=20260104")
        self.assertEqual(graph["labels"], ["01/04 12:00"])
        self.assertNotIn("debug_weather_path", graph)
        self.assertNotIn("debug_weather_exists", graph)
        analysis = self.get_json("/api_analysis.py")
        self.assertEqual(analysis["monthly_labels"], ["2026-01"])

    def test_non_finite_aggregates_are_json_null(self):
        self.csv_path.write_text(
            "date,time,gen,cons,sell,buy,charge,discharge,蓄電残量(SOC)[%]\n"
            "2026/01/03,12:00,1,2,0.1,1,0.1,0.2,\n",
            encoding="utf-8-sig",
        )
        analysis = self.get_json("/api_analysis.py")
        self.assertIsNone(analysis["hourly_soc"][12])
        self.assertIsNone(analysis["summary"]["soc_max_avg"])


if __name__ == "__main__":
    unittest.main()

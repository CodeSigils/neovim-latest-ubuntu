"""Protect release jobs from skipped ancestors in GitHub Actions."""

import unittest
from pathlib import Path

import yaml


class ReleaseJobConditionsTests(unittest.TestCase):
    def test_post_publication_jobs_override_default_success_guard(self) -> None:
        workflow = yaml.safe_load(
            (Path(__file__).resolve().parent.parent / ".github/workflows/build.yml").read_text()
        )
        for job in ("verify-published", "report-success"):
            with self.subTest(job=job):
                self.assertIn("always()", workflow["jobs"][job]["if"])
        failure_condition = workflow["jobs"]["report-failure"]["if"]
        self.assertIn("needs.verify-published.result == 'skipped'", failure_condition)
        self.assertIn("needs.release.result == 'success'", failure_condition)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ml.check_environment import inspect_environment


class EnvironmentCheckTests(unittest.TestCase):
    def test_reports_missing_nvidia_utility_and_pytorch_without_crashing(self):
        with patch("ml.check_environment.shutil.which", return_value=None), patch(
            "ml.check_environment.importlib.import_module", side_effect=ImportError
        ):
            report = inspect_environment()

        self.assertFalse(report["nvidia_smi"]["available"])
        self.assertFalse(report["pytorch"]["installed"])
        self.assertFalse(report["pytorch"]["cuda_available"])
        self.assertTrue(report["recommendations"])

    def test_reports_available_space_for_existing_data_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("ml.check_environment.shutil.which", return_value=None), patch(
                "ml.check_environment.importlib.import_module", side_effect=ImportError
            ):
                report = inspect_environment(Path(directory))

        self.assertIsNotNone(report["storage"])
        self.assertTrue(report["storage"]["requested_path_exists"])
        self.assertGreater(report["storage"]["total_gib"], 0)
        self.assertGreaterEqual(report["storage"]["free_gib"], 0)


if __name__ == "__main__":
    unittest.main()

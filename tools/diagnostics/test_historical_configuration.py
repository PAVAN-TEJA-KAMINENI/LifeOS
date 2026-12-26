"""Offline tests for diagnostic configuration loading."""

import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, sentinel

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
SCRIPT = ROOT / "tools" / "diagnostics" / "historical_compatibility.py"


class ConfigurationTests(unittest.TestCase):
    def test_script_syntax(self):
        compile(SCRIPT.read_text(encoding="utf-8"), str(SCRIPT), "exec")

    def test_engine_uses_application_settings(self):
        module = runpy.run_path(str(SCRIPT))
        with (
            patch("app.core.config.get_settings", return_value=sentinel.settings) as settings,
            patch(
                "app.core.database.create_database_engine", return_value=sentinel.engine
            ) as engine,
        ):
            self.assertIs(module["load_engine"](), sentinel.engine)
        settings.assert_called_once_with()
        engine.assert_called_once_with(sentinel.settings)

    def test_missing_configuration_is_reported_without_message(self):
        module = runpy.run_path(str(SCRIPT))
        main = module["main"]
        from contextlib import redirect_stderr
        from io import StringIO

        from app.core.database import DatabaseConfigurationError

        def missing_configuration():
            raise DatabaseConfigurationError("private diagnostic text")

        output = StringIO()
        with (
            patch.dict(main.__globals__, {"load_engine": missing_configuration}),
            patch.object(sys, "argv", ["diagnostic"]),
            redirect_stderr(output),
        ):
            self.assertEqual(main(), 1)
        import json

        result = json.loads(output.getvalue())
        self.assertEqual(result["stage"], "configuration")
        self.assertEqual(result["exception"], "DatabaseConfigurationError")
        self.assertNotIn("private diagnostic text", output.getvalue())

    def test_driver_error_summary_omits_message(self):
        module = runpy.run_path(str(SCRIPT))

        class DriverError(Exception):
            sqlstate = "08001"

        class WrappedError(Exception):
            orig = DriverError("private diagnostic text")

        result = module["failure_summary"]("connection", WrappedError())
        self.assertEqual(result["sqlstate"], "08001")
        self.assertEqual(result["driver_exception"], "DriverError")
        self.assertNotIn("private diagnostic text", str(result))


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Exercise the adapter launcher using tiny synthetic modules, without a runtime copy."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NativeLauncherContract(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hermes-launcher-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        site = self.root / f".venv/lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages"
        site.mkdir(parents=True)
        # Only redirect fixed image paths; no installed environment is copied.
        source = (ROOT / "files/paseo-host/hermes").read_text()
        source = source.replace("PYTHON=/opt/hermes/.venv/bin/python", f"PYTHON={sys.executable}")
        source = source.replace("REPO=/opt/hermes", f"REPO={self.root}")
        source = source.replace('"/opt/hermes-paseo-dashboard-control"', json.dumps(str(self.root)))
        self.launcher = self.root / "hermes"
        self.launcher.write_text(source)
        (self.root / "hermes_cli").mkdir()
        (self.root / "hermes_cli/__init__.py").write_text("")
        (self.root / "hermes_bootstrap.py").write_text("import builtins; builtins.native_bootstrap = True\n")
        (self.root / "resource_limits.py").write_text("def configure_cpu_environment(): pass\n")
        (self.root / "hermes_cli/web_server.py").write_text(
            "import builtins; assert builtins.native_bootstrap\n"
        )
        (self.root / "dashboard_control.py").write_text(
            "def install(server): server.adapter_installed = True\n"
        )
        (self.root / "hermes_cli/main.py").write_text(
            "import hermes_bootstrap\nimport builtins,json,sys\n"
            "def main():\n"
            " assert builtins.native_bootstrap\n"
            " if sys.argv[1:2] == ['dashboard']:\n"
            "  from . import web_server\n"
            "  assert web_server.adapter_installed\n"
            " print(json.dumps(sys.argv[1:]))\n"
        )
        (self.root / "module_probe.py").write_text(
            "import json,sys; print(json.dumps(sys.argv[1:]))\n"
        )

    def run_cli(self, *args):
        return subprocess.run(
            ["sh", str(self.launcher), *args], text=True, capture_output=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )

    def test_native_module_switch_preserves_arguments(self):
        result = self.run_cli("--run-module", "module_probe", "--flag", "two words")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ["--flag", "two words"])

    def test_invalid_module_names_are_rejected(self):
        for module in ("", "-bad", "a/b", "a;print(1)", "a'bad"):
            with self.subTest(module=module):
                result = self.run_cli("--run-module", module)
                self.assertEqual(result.returncode, 2)
                self.assertIn("needs a module", result.stderr)

    def test_ordinary_commands_keep_native_bootstrap(self):
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ["--version"])

    @unittest.skipIf(os.geteuid() == 0, "Dashboard intentionally refuses root")
    def test_bootstrap_precedes_dashboard_import_and_adapter_install(self):
        result = self.run_cli("dashboard", "--port", "9119")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), ["dashboard", "--port", "9119"])


if __name__ == "__main__":
    unittest.main()

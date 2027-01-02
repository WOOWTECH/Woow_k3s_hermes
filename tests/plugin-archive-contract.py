#!/usr/bin/env python3
"""CI-only published archive/staging contract; no install, daemon or live profile.

HERMES_PASEO_ARCHIVE=<file> checks a local archive of the pinned commit instead of downloading
GitHub's archive/<commit>.tar.gz (for a candidate that is not on GitHub yet); the SHA-256 must still
equal plugins/lock.json."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "plugins/lock.json").read_text())
SPEC = importlib.util.spec_from_file_location("stage_optional_plugins", ROOT / "scripts/stage-optional-plugins.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class PublishedPluginArchiveContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="hermes-paseo-archive-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.source = Path(cls.temp.name) / "reviewed-source"
        local = os.environ.get("HERMES_PASEO_ARCHIVE")
        MODULE.stage("hermes-paseo", cls.source, Path(local) if local else None)

    def test_published_archive_receipt_is_exact_and_not_installed(self):
        receipt = json.loads((self.source / "WOOWTECH-SOURCE-RECEIPT.json").read_text())
        entry = LOCK["plugins"]["hermes-paseo"]
        for field in ("repository", "tag", "version", "commit", "archive_sha256", "runtime",
                      "runtime_manifest_sha256", "runtime_lock_sha256", "host_adapter_sha256"):
            self.assertEqual(receipt[field], entry[field])
        for field in ("installed", "enabled", "paired"):
            self.assertIs(receipt[field], False)

    def test_all_four_host_files_equal_canonical_archive(self):
        entry = LOCK["plugins"]["hermes-paseo"]
        self.assertEqual(set(entry["host_adapter_sha256"]),
                         {"hermes", "dashboard_control.py", "profile_lifecycle.py", "resource_limits.py"})
        for name, expected in entry["host_adapter_sha256"].items():
            canonical = (self.source / "host" / name).read_bytes()
            self.assertEqual(hashlib.sha256(canonical).hexdigest(), expected, name)
            self.assertEqual((ROOT / "files/paseo-host" / name).read_bytes(), canonical, name)

    def test_reviewed_runtime_manifest_pair_and_dependency_refresh(self):
        entry = LOCK["plugins"]["hermes-paseo"]
        package = self.source / "runtime/package.json"
        lockfile = self.source / "runtime/package-lock.json"
        self.assertEqual(hashlib.sha256(package.read_bytes()).hexdigest(), entry["runtime_manifest_sha256"])
        self.assertEqual(hashlib.sha256(lockfile.read_bytes()).hexdigest(), entry["runtime_lock_sha256"])
        manifest = json.loads(package.read_text())
        lock = json.loads(lockfile.read_text())
        self.assertEqual(manifest["version"], "0.11.2-r6")
        self.assertEqual(lock["version"], manifest["version"])
        self.assertEqual(manifest["dependencies"]["@getpaseo/cli"], "0.11.2")
        self.assertEqual(entry["runtime"], manifest["version"] + "-" + entry["runtime_lock_sha256"][:12])
        for name, version in (("cross-spawn", "7.1.1"), ("semver", "7.8.6"), ("ws", "8.23.4"),
                              ("hono", "4.13.28"), ("@hono/node-server", "2.1.13")):
            self.assertEqual(manifest["overrides"][name], version)
            self.assertEqual(lock["packages"]["node_modules/" + name]["version"], version)


if __name__ == "__main__":
    unittest.main(verbosity=2)

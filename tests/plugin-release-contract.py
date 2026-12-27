#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "stage-optional-plugins.py"
LOCK = json.loads((ROOT / "plugins" / "lock.json").read_text())
SPEC = importlib.util.spec_from_file_location("stage_optional_plugins", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class PluginReleaseContract(unittest.TestCase):
    def test_exact_compatibility_lock(self):
        self.assertEqual(LOCK["hermes"]["version"], "0.23.6")
        self.assertEqual(LOCK["hermes"]["commit"], "a6d60eda2aa6d0bf59189a79647ca8e35600a141")
        paseo = LOCK["plugins"]["hermes-paseo"]
        # The commit/archive/manifest pin is written once, in plugins/lock.json;
        # tests/agent-connect-pin-contract.py checks it against the published tag.
        self.assertEqual(paseo["version"], "0.1.5-rc.6")
        self.assertEqual(paseo["tag"], "v" + paseo["version"])
        self.assertRegex(paseo["commit"], r"^[0-9a-f]{40}$")
        for field in ("archive_sha256", "runtime_manifest_sha256", "runtime_lock_sha256"):
            self.assertRegex(paseo[field], r"^[0-9a-f]{64}$", field)
        self.assertEqual(paseo["runtime"], "0.11.2-r5-" + paseo["runtime_lock_sha256"][:12])
        self.assertNotIn("0.17.4", paseo["runtime"])
        omni = LOCK["plugins"]["hermes-omnigent"]
        self.assertEqual(omni["version"], "0.1.0-rc.21")
        self.assertEqual(omni["commit"], "84e0c41ce91594908a53c91fcff09123ca92f626")

    def make_archive(self, path: Path, plugin: str, version: str) -> dict:
        files = {
            "plugin.yaml": f"name: {plugin}\nversion: {version}\n".encode(),
            "runtime/package.json": b'{"version":"0.11.2-r4"}',
            "runtime/package-lock.json": b'{"version":"0.11.2-r4","lockfileVersion":3}',
            "host/hermes": b"synthetic reviewed launcher\n",
        }
        with tarfile.open(path, "w:gz") as archive:
            for name, payload in files.items():
                info = tarfile.TarInfo("source/" + name)
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
        lock_sha = hashlib.sha256(files["runtime/package-lock.json"]).hexdigest()
        return {
            "archive_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "runtime_manifest_sha256": hashlib.sha256(files["runtime/package.json"]).hexdigest(),
            "runtime_lock_sha256": lock_sha,
            "runtime": "0.11.2-r4-" + lock_sha[:12],
            "host_adapter_sha256": {"hermes": hashlib.sha256(files["host/hermes"]).hexdigest()},
        }

    def test_stages_without_profile_mutation_or_enablement(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            archive = temp / "source.tar.gz"
            fixture = self.make_archive(archive, "hermes-paseo", LOCK["plugins"]["hermes-paseo"]["version"])
            data = json.loads(json.dumps(LOCK))
            data["plugins"]["hermes-paseo"].update(fixture)
            original_loader = MODULE.load_lock
            MODULE.load_lock = lambda: data
            try:
                output = temp / "staged"
                MODULE.stage("hermes-paseo", output, archive)
                receipt = json.loads((output / "WOOWTECH-SOURCE-RECEIPT.json").read_text())
                self.assertFalse(receipt["installed"])
                self.assertFalse(receipt["enabled"])
                self.assertFalse(receipt["paired"])
                for field in ("runtime", "runtime_manifest_sha256", "runtime_lock_sha256", "host_adapter_sha256"):
                    self.assertEqual(receipt[field], fixture[field])
                with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
                    MODULE.stage("hermes-paseo", output, archive)
                with self.assertRaisesRegex(ValueError, "live Hermes profile path"):
                    MODULE.stage("hermes-paseo", temp / "plugins" / "hermes-paseo", archive)
            finally:
                MODULE.load_lock = original_loader

    def test_rejects_misrepresented_runtime_pair_or_source_hash_before_receipt(self):
        cases = (
            {"runtime": "0.11.2-r3-523d451cc096"},
            {"runtime_manifest_sha256": "0" * 64},
            {"runtime_lock_sha256": "0" * 64},
            {"runtime_lock_sha256": None},
            {"host_adapter_sha256": {"hermes": "0" * 64}},
        )
        for change in cases:
            with self.subTest(change=change), tempfile.TemporaryDirectory() as directory:
                temp = Path(directory)
                archive = temp / "source.tar.gz"
                fixture = self.make_archive(archive, "hermes-paseo", LOCK["plugins"]["hermes-paseo"]["version"])
                data = json.loads(json.dumps(LOCK))
                data["plugins"]["hermes-paseo"].update(fixture)
                data["plugins"]["hermes-paseo"].update(change)
                original_loader = MODULE.load_lock
                MODULE.load_lock = lambda: data
                try:
                    output = temp / "rejected"
                    with self.assertRaises(ValueError):
                        MODULE.stage("hermes-paseo", output, archive)
                    self.assertFalse(output.exists(), "failed verification must not publish staged source/receipt")
                finally:
                    MODULE.load_lock = original_loader


if __name__ == "__main__":
    unittest.main()

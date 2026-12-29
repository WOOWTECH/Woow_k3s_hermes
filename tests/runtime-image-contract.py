#!/usr/bin/env python3
"""CI-only functional checks inside the pinned chart image; synthetic profile only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

# Match the native launcher: activate PM before importing Dashboard dependencies.
import hermes_bootstrap

from fastapi import FastAPI
from fastapi.testclient import TestClient
from hermes_cli import web_server

sys.path.insert(0, "/opt/hermes-paseo-dashboard-control")
from dashboard_control import Control, make_router
from profile_lifecycle import prepare_profile_origin

VERSION = "0.23.6"
COMMIT = "a6d60eda2aa6d0bf59189a79647ca8e35600a141"


class RuntimeImageContract(unittest.TestCase):
    def test_pristine_image_provenance(self):
        root = Path("/opt/hermes")
        stamp = json.loads((root / "install-stamp.json").read_text())
        marker = json.loads(Path("/etc/hermes/image-provenance.json").read_text())
        # Source metadata intentionally uses 0.0.0; the install stamp is the
        # upstream runtime version authority in this release.
        self.assertEqual(stamp["baseVersion"], VERSION)
        self.assertEqual(stamp["displayVersion"], VERSION)
        self.assertFalse(stamp["dirty"])
        self.assertEqual(stamp["commit"], COMMIT)
        self.assertEqual(marker["revision"], COMMIT)

    def test_upstream_fixes_are_in_the_image(self):
        # The chart's image must carry the patched files byte-for-byte as pinned
        # in docker/patches/ (the Woow build applies them as its last layer).
        import hashlib
        pins = Path("/chart/docker/patches/upstream-fixes.post.sha256").read_text()
        self.assertEqual(Path("/etc/woow/hermes-upstream-fixes.sha256").read_text(), pins)
        for line in pins.splitlines():
            digest, relative = line.split()
            actual = hashlib.sha256((Path("/opt/hermes") / relative).read_bytes()).hexdigest()
            self.assertEqual(actual, digest, relative)

    def test_mounted_cli_and_native_module_entrypoint(self):
        command = "/opt/hermes/.venv/bin/hermes"
        version = subprocess.run([command, "--version"], capture_output=True, text=True, timeout=90)
        self.assertEqual(version.returncode, 0, version.stderr)
        self.assertIn(VERSION, version.stdout)
        module = subprocess.run([command, "--run-module", "json.tool", "--help"],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(module.returncode, 0, module.stderr)
        self.assertIn("usage:", module.stdout)

    def test_native_auth_host_capabilities_and_reload(self):
        app = FastAPI()
        signals = []
        enabled = [True]
        app.include_router(make_router(
            web_server._require_token, lambda: "https://hermes.example.invalid",
            lambda: enabled[0],
            Control(pid_reader=os.getpid, signaler=lambda *args: signals.append(args), delay=0),
        ))
        # This token belongs only to the disposable CI process. Never print it.
        headers = {web_server._SESSION_HEADER_NAME: web_server._SESSION_TOKEN,
                   "origin": "https://hermes.example.invalid", "sec-fetch-site": "same-origin"}
        with TestClient(app) as client:
            endpoint = "/api/hermes-paseo-host"
            self.assertEqual(client.get(endpoint + "/capabilities").status_code, 401)
            response = client.get(endpoint + "/capabilities", headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["supported"])
            denied = {**headers, "origin": "https://other.example.invalid"}
            self.assertEqual(client.get(endpoint + "/capabilities", headers=denied).status_code, 403)
            enabled[0] = False
            self.assertEqual(client.get(endpoint + "/capabilities", headers=headers).status_code, 403)
            enabled[0] = True
            self.assertEqual(client.post(endpoint + "/reload", headers=headers,
                                         json={"confirm": False}).status_code, 400)
            self.assertEqual(client.post(endpoint + "/reload", headers=headers,
                                         json={"confirm": True}).status_code, 202)
        self.assertEqual(len(signals), 1)

    def test_profile_origin_setup_preserves_existing_identity(self):
        home = Path(os.environ["HERMES_HOME"])
        expected = {}
        for relative in ("auth.json", "config.yaml", "plugin-data/hermes-paseo/identity.json",
                         "plugin-data/hermes-paseo/notification-device.json", "sessions/existing.json"):
            path = home / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic-preserved-state\n")
            expected[path] = path.read_bytes()
        prepare_profile_origin(home, "https://hermes.example.invalid")
        prepare_profile_origin(home, "https://hermes.example.invalid")
        for path, content in expected.items():
            self.assertEqual(path.read_bytes(), content)


if __name__ == "__main__":
    unittest.main()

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

# The upstream release the chart pins (chart 2.3.0: v1.1.2, d8778557).
LOCK = Path("/chart/plugins/lock.json")
VERSION = json.loads(LOCK.read_text())["hermes"]["version"]
COMMIT = json.loads(LOCK.read_text())["hermes"]["commit"]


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

    def test_core_is_exactly_the_pinned_upstream_release(self):
        # v1.1.2 ships the 1.0.1 Dashboard fix itself; the 0.23.6 backport pins
        # (docker/patches/ and its in-image pin file) are gone. Same check as image.yml.
        result = subprocess.run([sys.executable, "-I", "/chart/tests/upstream-release-image.py",
                                 "--lock", str(LOCK)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(COMMIT, result.stdout)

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

    def test_pyav_bundles_ffmpeg_9_1_and_local_stt_decodes(self):
        # Chart 2.3.0: docker/deps/av.txt replaces the base's PyAV 18.1.1 (FFmpeg 8.1.3, 15
        # Critical/High CVEs) with 19.1.0 (FFmpeg 9.1); docker/patches/faster-whisper-av19.py keeps
        # local speech-to-text working. The build proves the same; this re-checks the pinned image
        # as the runtime user: one PyAV, FFmpeg 9.1, and an Opus sample decodes through faster_whisper.
        import importlib.metadata
        import tempfile
        import av
        from faster_whisper.audio import decode_audio

        versions = [d.version for d in importlib.metadata.distributions()
                    if (d.metadata["Name"] or "").lower() == "av"]
        self.assertEqual(versions, ["19.1.0"])
        self.assertEqual(av.ffmpeg_version_info, "9.1")
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            sample = Path(tmp) / "stt.ogg"
            made = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                                   "-i", "sine=frequency=440:duration=2", "-c:a", "libopus", str(sample)],
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(made.returncode, 0, made.stderr)
            samples = len(decode_audio(str(sample)))
        self.assertTrue(31000 < samples < 33000, samples)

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

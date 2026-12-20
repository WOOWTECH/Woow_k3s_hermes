#!/usr/bin/env python3
"""CI/build-host only: boot the pinned image through its real entrypoint and s6.

Uses synthetic credentials, no network, no published ports and disposable Docker
volumes. Neutral CMD cases isolate the stage2 seed from gateway-run migration.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
import uuid

import yaml

ROOT = Path(__file__).resolve().parents[1]
IMAGE = json.loads((ROOT / "plugins/lock.json").read_text())["hermes"]["image"]
SEED = "HERMES_GATEWAY_BOOTSTRAP_STATE"
API_KEY = "ci-only-synthetic-gateway-api-key"
PH = ",".join(f"placeholders.{key}=synthetic-ci-value" for key in (
    "DOMAIN", "DASHBOARD_PASSWORD", "WEBUI_PASSWORD", "POSTGRES_PASSWORD",
    "MINIMAX_API_KEY", "CF_TUNNEL_TOKEN",
))

# Stdlib-only, read-only inspection: importing gateway code here could itself
# initialize state and hide a broken native startup. Never emit credentials.
PROBE = r'''
import json, os, shutil, socket, subprocess, urllib.error, urllib.request
from pathlib import Path
home = Path('/opt/data')
def up(path):
    result = subprocess.run(['/command/s6-svstat', '-o', 'up', path],
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None
def listening(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            return True
    except OSError:
        return False
def health(path, authenticated):
    headers = {'Authorization': 'Bearer ' + os.environ['API_SERVER_KEY']} if authenticated else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(
                'http://127.0.0.1:8642' + path, headers=headers), timeout=2) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except OSError:
        return None
state = home / 'gateway_state.json'
log = home / 'logs/container-boot.log'
lines = log.read_text().splitlines() if log.exists() else []
print(json.dumps({
    'launcher': shutil.which('hermes'),
    'gateway_up': up('/run/hermes-service/gateway-default'),
    'dashboard_up': up('/run/service/dashboard'),
    'dashboard_listening': listening(9119),
    'api_listening': listening(8642),
    'health': health('/health', True),
    'detailed_auth': health('/health/detailed', True),
    'detailed_anonymous': health('/health/detailed', False),
    'state': state.read_text() if state.exists() else None,
    'reconcile': [line for line in lines if ' profile=default ' in line],
}))
'''


def docker(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], check=check, capture_output=True,
                          text=True, timeout=60)


def container_spec(adapter: bool = False) -> dict:
    output = subprocess.run([
        "helm", "template", "ci-boot", str(ROOT), "-n", "ci-boot",
        "--set", "instance=ci-boot", "--set-string", PH,
        "--set", f"hermes.paseoHostAdapter.enabled={str(adapter).lower()}",
    ], check=True, capture_output=True, text=True).stdout
    deployment = next(doc for doc in yaml.safe_load_all(output)
                      if doc and doc["kind"] == "Deployment" and doc["metadata"]["name"] == "ci-boot")
    return deployment["spec"]["template"]["spec"]["containers"][0]


class RuntimeBootContract(unittest.TestCase):
    @contextmanager
    def boot(self, *, adapter=False, neutral=False, omit_seed=False, state=None):
        spec = container_spec(adapter)
        self.assertEqual(spec["image"], IMAGE)
        env = {}
        for entry in spec["env"]:
            if "value" in entry:
                env[entry["name"]] = entry["value"]
            else:
                key = entry["valueFrom"]["secretKeyRef"]["key"]
                env[entry["name"]] = {"API_SERVER_KEY": API_KEY,
                                       "MINIMAX_API_KEY": "synthetic-ci-value"}[key]
        if omit_seed:
            env.pop(SEED, None)
        else:
            self.assertEqual(env.get(SEED), "running")
        # Native test isolation: catalog/dependency downloads cannot settle
        # with --network none. This opt-out does not alter gateway run intent.
        env["HERMES_DISABLE_LAZY_INSTALLS"] = "1"
        name = "hermes-boot-contract-" + uuid.uuid4().hex
        args = ["create", "--name", name, "--network", "none", "--volume", "/opt/data",
                "--tmpfs", "/tmp:rw,exec,mode=1777"]
        for key, value in env.items():
            args += ["--env", f"{key}={value}"]
        if adapter:
            args += ["--mount", f"type=bind,source={ROOT / 'files/paseo-host'},target=/opt/hermes-paseo-dashboard-control,readonly",
                     "--mount", f"type=bind,source={ROOT / 'files/paseo-host/hermes'},target=/opt/hermes/.venv/bin/hermes,readonly"]
        # No --entrypoint, --init or --user: PID 1 and root bootstrap must be
        # the image's own, including UID/GID remap and cont-init ordering.
        args += [IMAGE, *(["sleep", "infinity"] if neutral else spec["args"])]
        try:
            docker(*args)
            if state is not None:
                with tempfile.TemporaryDirectory(prefix="hermes-boot-fixture-") as directory:
                    fixture = Path(directory) / "gateway_state.json"
                    fixture.write_text(state)
                    docker("cp", str(fixture), name + ":/opt/data/gateway_state.json")
            docker("start", name)
            yield name
        finally:
            # -v removes this test's anonymous data volume even after failures.
            docker("rm", "--force", "--volumes", name, check=False)

    def wait_for_boot(self, name: str, *, running: bool) -> dict:
        deadline = time.monotonic() + 240
        snapshot = None
        while time.monotonic() < deadline:
            status = docker("inspect", "--format", "{{.State.Status}}", name).stdout.strip()
            self.assertEqual(status, "running", f"native container exited: {status}")
            probe = docker("exec", name, "/opt/hermes/.venv/bin/python", "-P", "-c", PROBE, check=False)
            if probe.returncode == 0:
                snapshot = json.loads(probe.stdout)
                if snapshot["reconcile"]:
                    self.assertEqual(snapshot["launcher"], "/opt/hermes/bin/hermes",
                                     "rendered PATH hides the native Hermes privilege-drop shim")
                ready = (snapshot["reconcile"] and snapshot["dashboard_up"] == "true"
                         and snapshot["dashboard_listening"])
                if ready and (not running or (snapshot["gateway_up"] == "true"
                                             and snapshot["health"] == 200
                                             and snapshot["detailed_auth"] == 200)):
                    return snapshot
            time.sleep(2)
        self.fail(f"native s6 boot timed out; read-only snapshot: {snapshot}")

    def assert_running(self, snapshot: dict):
        self.assertEqual(snapshot["gateway_up"], "true")
        self.assertTrue(snapshot["api_listening"])
        self.assertEqual(snapshot["health"], 200)
        self.assertEqual(snapshot["detailed_auth"], 200)
        self.assertEqual(snapshot["detailed_anonymous"], 401)
        self.assertIn("prior_state=running action=started", snapshot["reconcile"][-1])
        self.assertEqual(json.loads(snapshot["state"])["desired_state"], "running")

    def assert_stopped(self, snapshot: dict, state: str | None, prior: str):
        self.assertEqual(snapshot["gateway_up"], "false")
        self.assertFalse(snapshot["api_listening"])
        self.assertEqual(snapshot["state"], state)
        self.assertIn(f"prior_state={prior} action=registered", snapshot["reconcile"][-1])

    def test_fresh_chart_command_starts_gateway(self):
        for adapter in (False, True):
            with self.subTest(adapter=adapter), self.boot(adapter=adapter) as name:
                self.assert_running(self.wait_for_boot(name, running=True))

    def test_fresh_neutral_command_requires_bootstrap_seed(self):
        # Removing only the seed must reproduce the down-on-fresh-volume bug;
        # `gateway run` has its own legacy migration and could mask it.
        with self.boot(neutral=True, omit_seed=True) as name:
            self.assert_stopped(self.wait_for_boot(name, running=False), None, "None")
        with self.boot(neutral=True) as name:
            self.assert_running(self.wait_for_boot(name, running=True))

    def test_existing_stopped_intent_survives_seed_and_restart(self):
        for intent in ({"gateway_state": "stopped"},
                       {"gateway_state": "running", "desired_state": "stopped"}):
            state = json.dumps({**intent, "ci_marker": "preserve-existing-intent"}) + "\n"
            with self.subTest(intent=intent), self.boot(neutral=True, state=state) as name:
                first = self.wait_for_boot(name, running=False)
                self.assert_stopped(first, state, "stopped")
                docker("restart", "--time", "10", name)
                second = self.wait_for_boot(name, running=False)
                self.assert_stopped(second, state, "stopped")
                self.assertGreater(len(second["reconcile"]), len(first["reconcile"]))


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)

#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "hermes": "5f21791f51db6a44233e4817cf7cfe733b7851e08dcc6c99dddcfc59918e8bf1",
    "dashboard_control.py": "10a3e345b62e8ebf046aeef337f1d24f636de8ac33886bd6cd1b21b1a65f6221",
    "profile_lifecycle.py": "3768bc96572512eb8040231641fe16d39611dd9e8b16153c79d31584c0ab1b55",
    "resource_limits.py": "2195c5b2c5a88f6ddc81c24fe606b6a1911b1d7a2be6f48cc7eb86350f37512d",
}
PH = (
    "placeholders.DOMAIN=example.invalid,placeholders.DASHBOARD_PASSWORD=x,"
    "placeholders.WEBUI_PASSWORD=x,placeholders.POSTGRES_PASSWORD=x,"
    "placeholders.MINIMAX_API_KEY=x,placeholders.CF_TUNNEL_TOKEN=x"
)


def render(enabled: bool, instance: str = "adapter-test", chart: Path = ROOT):
    command = [
        "helm", "template", "adapter-test", str(chart), "-n", "adapter-test",
        "--set", f"instance={instance}",
        "--set-string", PH,
    ]
    if enabled:
        command.extend(["--set", "hermes.paseoHostAdapter.enabled=true"])
    result = subprocess.run(command, check=True, text=True, capture_output=True)
    return [doc for doc in yaml.safe_load_all(result.stdout) if doc]


class PaseoHostAdapterContract(unittest.TestCase):
    def test_reviewed_files_are_byte_exact_and_auth_gated(self):
        lock = json.loads((ROOT / "plugins/lock.json").read_text())["plugins"]["hermes-paseo"]
        self.assertEqual(lock["host_adapter_sha256"], FILES)
        for name, expected in FILES.items():
            payload = (ROOT / "files" / "paseo-host" / name).read_bytes()
            self.assertEqual(hashlib.sha256(payload).hexdigest(), expected, name)
        control = (ROOT / "files/paseo-host/dashboard_control.py").read_text()
        self.assertIn("server._require_token", control)
        self.assertIn("APIRouter(prefix=PREFIX)", control)
        self.assertIn("PREFIX = '/api/hermes-paseo-host'", control)
        wrapper = (ROOT / "files/paseo-host/hermes").read_text()
        self.assertIn("/command/s6-svstat", control)
        self.assertIn("/run/service/dashboard", control)
        self.assertIn("/opt/hermes/.venv/bin/python", wrapper)
        self.assertIn("Start Dashboard as the Hermes service account", wrapper)

    def test_default_is_disabled_and_renders_nothing(self):
        documents = render(False)
        self.assertFalse(any(
            doc["kind"] == "ConfigMap"
            and doc["metadata"].get("labels", {}).get("app.kubernetes.io/component") == "paseo-host-adapter"
            for doc in documents
        ))
        deployment = next(doc for doc in documents if doc["kind"] == "Deployment" and doc["metadata"]["name"] == "adapter-test")
        pod = deployment["spec"]["template"]["spec"]
        self.assertFalse(any(volume["name"] == "hermes-paseo-host" for volume in pod["volumes"]))
        self.assertFalse(any(mount["name"] == "hermes-paseo-host" for mount in pod["containers"][0]["volumeMounts"]))

    def test_enabled_renders_immutable_reviewed_configmap_and_read_only_mounts(self):
        documents = render(True)
        configmap = next(
            doc for doc in documents
            if doc["kind"] == "ConfigMap"
            and doc["metadata"].get("labels", {}).get("app.kubernetes.io/component") == "paseo-host-adapter"
        )
        self.assertTrue(configmap["immutable"])
        self.assertEqual(set(configmap["data"]), set(FILES))
        # The pin lives only in plugins/lock.json (tests/agent-connect-pin-contract.py);
        # the rendered provenance must replay it field by field.
        lock = json.loads((ROOT / "plugins/lock.json").read_text())["plugins"]["hermes-paseo"]
        annotations = configmap["metadata"]["annotations"]
        for annotation, field in (("source-repository", "repository"), ("source-tag", "tag"),
                                  ("source-version", "version"), ("source-commit", "commit"),
                                  ("source-archive-sha256", "archive_sha256"), ("runtime-version", "runtime"),
                                  ("runtime-package-sha256", "runtime_manifest_sha256"),
                                  ("runtime-lock-sha256", "runtime_lock_sha256")):
            self.assertEqual(annotations["woowtech.io/" + annotation], lock[field], annotation)
        for name, expected in FILES.items():
            self.assertEqual(hashlib.sha256(configmap["data"][name].encode()).hexdigest(), expected, name)
        for field, name in (("host-wrapper", "hermes"), ("dashboard-control", "dashboard_control.py"),
                            ("profile-lifecycle", "profile_lifecycle.py"), ("resource-limits", "resource_limits.py")):
            self.assertEqual(annotations[f"woowtech.io/{field}-sha256"], FILES[name])
        deployment = next(doc for doc in documents if doc["kind"] == "Deployment" and doc["metadata"]["name"] == "adapter-test")
        pod = deployment["spec"]["template"]["spec"]
        volume = next(volume for volume in pod["volumes"] if volume["name"] == "hermes-paseo-host")
        self.assertEqual(volume["configMap"]["name"], configmap["metadata"]["name"])
        self.assertEqual(volume["configMap"]["defaultMode"], 0o555)
        self.assertEqual([item["key"] for item in volume["configMap"]["items"]], list(FILES))
        mounts = [mount for mount in pod["containers"][0]["volumeMounts"] if mount["name"] == "hermes-paseo-host"]
        self.assertEqual(mounts, [
            {"name": "hermes-paseo-host", "mountPath": "/opt/hermes-paseo-dashboard-control", "readOnly": True},
            {"name": "hermes-paseo-host", "mountPath": "/opt/hermes/.venv/bin/hermes", "subPath": "hermes", "readOnly": True},
        ])
        env = {item["name"]: item.get("value") for item in pod["containers"][0]["env"]}
        self.assertEqual(env["HERMES_DASHBOARD_PUBLIC_URL"], "https://example.invalid")
        # The chart 2.3.0 default-plugin hold (files/first-start/004-woow-hold-defaults, the canonical file
        # shared with Podman and HA; sha256 in files/first-start/PROVENANCE.sha256) names `hermes plugins install <name>` only in a comment for members; it runs no
        # plugin command (checked below). Everything else rendered must not install or enable a plugin.
        hold = [doc for doc in documents if doc["kind"] == "ConfigMap" and "-hold-defaults-" in doc["metadata"]["name"]]
        self.assertEqual(len(hold), 1)
        for script in hold[0]["data"].values():
            for line in script.splitlines():
                if "plugins install" in line or "plugins enable" in line:
                    self.assertTrue(line.lstrip().startswith("#"), line)
        rendered = yaml.safe_dump_all([doc for doc in documents if doc not in hold])
        self.assertNotIn("plugins install", rendered)
        self.assertNotIn("plugins enable", rendered)

    def test_packaged_chart_retains_lock_payloads_and_rendered_provenance(self):
        with tempfile.TemporaryDirectory(prefix="hermes-chart-rc5-") as directory:
            subprocess.run(["helm", "package", str(ROOT), "--destination", directory],
                           check=True, capture_output=True, text=True)
            packages = list(Path(directory).glob("hermes-*.tgz"))
            self.assertEqual(len(packages), 1)
            with tarfile.open(packages[0]) as package:
                self.assertEqual(json.load(package.extractfile("hermes/plugins/lock.json")),
                                 json.loads((ROOT / "plugins/lock.json").read_text()))
                for name in FILES:
                    self.assertEqual(package.extractfile("hermes/files/paseo-host/" + name).read(),
                                     (ROOT / "files/paseo-host" / name).read_bytes())
            self.assertEqual(render(True, chart=packages[0]), render(True))

    def test_long_instance_names_retain_unique_instance_and_hash_suffix(self):
        shared = "a" * 61
        instances = [shared + "01", shared + "02"]
        names = []
        for instance in instances:
            documents = render(True, instance)
            configmap = next(
                doc for doc in documents
                if doc["kind"] == "ConfigMap"
                and doc["metadata"].get("labels", {}).get("app.kubernetes.io/component") == "paseo-host-adapter"
            )
            name = configmap["metadata"]["name"]
            self.assertTrue(name.startswith(instance + "-paseo-host-"))
            suffix = name.rsplit("-", 1)[1]
            self.assertRegex(suffix, r"^[0-9a-f]{12}$")
            self.assertLessEqual(len(name), 253)
            deployment = next(doc for doc in documents if doc["kind"] == "Deployment" and doc["metadata"]["name"] == instance)
            volume = next(item for item in deployment["spec"]["template"]["spec"]["volumes"] if item["name"] == "hermes-paseo-host")
            self.assertEqual(volume["configMap"]["name"], name)
            names.append(name)
        self.assertNotEqual(names[0], names[1])
        self.assertEqual(names[0].rsplit("-", 1)[1], names[1].rsplit("-", 1)[1])

    def test_enabled_requires_a_clean_public_origin(self):
        command = [
            "helm", "template", "adapter-test", str(ROOT), "-n", "adapter-test",
            "--set", "instance=adapter-test,hermes.paseoHostAdapter.enabled=true",
            "--set-string", PH,
            "--set-string", "hermes.paseoHostAdapter.publicUrl=https://user@example.invalid/path",
        ]
        result = subprocess.run(command, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must be an http(s) origin", result.stderr)


if __name__ == "__main__":
    unittest.main()

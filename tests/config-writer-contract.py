#!/usr/bin/env python3
"""No background writer rewrites config.yaml after the native Dashboard can be used.

The HA add-on lost a plugin a member had just enabled in the Dashboard: its own
first-boot provisioning ran `hermes tools enable` after the Dashboard was up, and
that saves the whole config.yaml without looking for concurrent changes (F6,
fixed there by doing first-boot configuration in cont-init.d before services
start). This chart runs the public upstream image, which has no such step; the
only boot-time code the chart itself adds is the agent container's postStart
hook, extra containers and init containers. A postStart hook runs concurrently
with the container (the default hook spends tens of seconds on downloads before
its later steps), so a config writer there would be exactly that race.

Checked on the default render and every committed instance file:
  * no postStart hook, extra container, init container or mounted ConfigMap
    script mentions config.yaml or runs a config-saving Hermes command
    (tools/plugins/config/setup), except the one reproduced live statement below;
  * that statement (eugenechen-hermes, deletes one `  - hermes-cli` line) must stay
    the hook's first statement, so it finishes before s6 starts the Dashboard;
    moving it to an init container needs an owner-approved restart of that pod;
  * the `<instance>-toolsets-override` ConfigMap (a yq script on config.yaml kept
    only to match one live object) is never mounted, so nothing executes it.
"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
PH = ",".join(f"placeholders.{key}=synthetic" for key in (
    "DOMAIN", "DASHBOARD_PASSWORD", "WEBUI_PASSWORD", "POSTGRES_PASSWORD",
    "MINIMAX_API_KEY", "CF_TUNNEL_TOKEN",
))
WRITER = re.compile(r"config\.ya?ml|\bhermes\s+(?:tools|plugins|config|setup)\b")
# Reproduced from the live eugenechen-hermes pod template; runs before the Dashboard.
ALLOWED_FIRST_STATEMENT = {
    "eugenechen-hermes-hermes.yaml": "sed -i '/^  - hermes-cli$/d' /opt/data/config.yaml 2>/dev/null",
}


def render(values: Path, *extra: str) -> list[dict]:
    output = subprocess.run([
        "helm", "template", "writer-check", str(ROOT), "-n", "writer-check",
        "-f", str(values), "--set-string", PH, *extra,
    ], check=True, capture_output=True, text=True).stdout
    return [doc for doc in yaml.safe_load_all(output) if doc]


def boot_scripts(docs: list[dict]) -> list[tuple[str, str]]:
    """(where, text) for every boot-time script the chart renders into a pod."""
    found = []
    for doc in docs:
        if doc["kind"] not in ("Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob"):
            continue
        spec = doc["spec"]
        pod = (spec["jobTemplate"]["spec"] if doc["kind"] == "CronJob" else spec)["template"]["spec"]
        for group in ("initContainers", "containers"):
            for container in pod.get(group) or []:
                where = f"{doc['kind']}/{doc['metadata']['name']}/{container['name']}"
                hook = (container.get("lifecycle") or {}).get("postStart") or {}
                if "exec" in hook:
                    found.append((where + " postStart", " ".join(hook["exec"]["command"])))
                if group == "initContainers" or container["name"] != "hermes-agent":
                    text = " ".join(container.get("command") or []) + " " + " ".join(container.get("args") or [])
                    found.append((where + f" {group[:-1]}", text))
    return found


def mounted_configmaps(docs: list[dict]) -> set[str]:
    names = set()
    for doc in docs:
        if doc["kind"] in ("Deployment", "StatefulSet", "DaemonSet"):
            for volume in doc["spec"]["template"]["spec"].get("volumes") or []:
                if "configMap" in volume:
                    names.add(volume["configMap"]["name"])
                for source in (volume.get("projected") or {}).get("sources") or []:
                    if "configMap" in source:
                        names.add(source["configMap"]["name"])
    return names


class ConfigWriterContract(unittest.TestCase):
    def check(self, label: str, docs: list[dict]) -> None:
        allowed = ALLOWED_FIRST_STATEMENT.get(label)
        for where, text in boot_scripts(docs):
            statements = [part.strip() for part in text.split(";")]
            if where.endswith("hermes-agent postStart") and allowed:
                self.assertEqual(statements[0].removeprefix("sh -c ").strip(), allowed,
                                 f"{label}: {where} must start with the reproduced statement")
                rest = ";".join(statements[1:])
                self.assertIsNone(WRITER.search(rest), f"{label}: {where} writes config.yaml after its first statement")
                continue
            self.assertIsNone(WRITER.search(text), f"{label}: {where} writes config.yaml at boot")
        configmaps = {doc["metadata"]["name"]: doc for doc in docs if doc["kind"] == "ConfigMap"}
        for name in sorted(mounted_configmaps(docs) & configmaps.keys()):
            for key, value in (configmaps[name].get("data") or {}).items():
                self.assertIsNone(WRITER.search(str(value)),
                                  f"{label}: mounted ConfigMap {name}/{key} writes config.yaml")
        overrides = {doc["metadata"]["name"] for doc in docs
                     if doc["kind"] == "ConfigMap" and doc["metadata"]["name"].endswith("-toolsets-override")}
        self.assertFalse(overrides & mounted_configmaps(docs),
                         f"{label}: the toolsets-override script must not be mounted or executed")

    def test_default_render_has_no_boot_config_writer(self):
        self.check("values.yaml", render(ROOT / "values.yaml", "--set", "instance=fresh"))

    def test_default_render_with_agent_connect_has_no_boot_config_writer(self):
        self.check("values.yaml+adapter", render(
            ROOT / "values.yaml", "--set", "instance=fresh",
            "--set", "hermes.paseoHostAdapter.enabled=true",
            "--set-string", "hermes.paseoHostAdapter.publicUrl=https://hermes.example.test"))

    def test_committed_instances_have_no_new_boot_config_writer(self):
        for path in sorted((ROOT / "deploy/woow-k3s").glob("*.yaml")):
            with self.subTest(instance=path.name):
                self.check(path.name, render(path))

    def test_guard_detects_a_post_start_config_writer(self):
        # Negative control: an F6-style hook (download first, then `hermes tools enable`) is rejected.
        hook = "curl -sfL -o /tmp/x https://example.invalid/x || true; hermes tools enable web"
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh",
                      "--set-string", f"hermes.lifecyclePostStart={hook}")
        with self.assertRaises(AssertionError):
            self.check("values.yaml", docs)

    def test_guard_detects_a_mounted_toolsets_override(self):
        docs = render(ROOT / "deploy/woow-k3s/hermes-hermes.yaml")
        name = next(doc["metadata"]["name"] for doc in docs
                    if doc["kind"] == "ConfigMap" and doc["metadata"]["name"].endswith("-toolsets-override"))
        deployment = next(doc for doc in docs if doc["kind"] == "Deployment" and doc["metadata"]["name"] == "hermes")
        deployment["spec"]["template"]["spec"]["volumes"].append({"name": "x", "configMap": {"name": name}})
        with self.assertRaises(AssertionError):
            self.check("hermes-hermes.yaml", docs)


if __name__ == "__main__":
    unittest.main()

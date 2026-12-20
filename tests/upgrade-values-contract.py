#!/usr/bin/env python3
"""Render saved instance shapes and check image-only upgrades preserve state references."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
PH = ",".join(f"placeholders.{key}=synthetic" for key in (
    "DOMAIN", "DASHBOARD_PASSWORD", "WEBUI_PASSWORD", "POSTGRES_PASSWORD",
    "MINIMAX_API_KEY", "CF_TUNNEL_TOKEN",
))
VALUES = yaml.safe_load((ROOT / "values.yaml").read_text())
PIN = VALUES["hermes"]["image"]


def render(values: Path, *extra: str) -> dict:
    output = subprocess.run([
        "helm", "template", "saved-release", str(ROOT), "-n", "upgrade-sentinel",
        "-f", str(values), "--set-string", PH, *extra,
    ], check=True, capture_output=True, text=True).stdout
    return {(doc["kind"], doc["metadata"]["name"]): doc
            for doc in yaml.safe_load_all(output) if doc}


class UpgradeValuesContract(unittest.TestCase):
    def test_default_env_seeds_fresh_gateway_intent(self):
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh")
        container = docs[("Deployment", "fresh")]["spec"]["template"]["spec"]["containers"][0]
        self.assertEqual([entry for entry in container["env"]
                          if entry["name"] == "HERMES_GATEWAY_BOOTSTRAP_STATE"],
                         [{"name": "HERMES_GATEWAY_BOOTSTRAP_STATE", "value": "running"}])

    def test_default_path_retains_native_launchers(self):
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh")
        container = docs[("Deployment", "fresh")]["spec"]["template"]["spec"]["containers"][0]
        path = next(entry["value"] for entry in container["env"] if entry["name"] == "PATH")
        self.assertEqual(path.split(":")[:2], ["/opt/hermes/bin", "/opt/hermes/.venv/bin"])

    def test_custom_env_can_replace_bootstrap_default(self):
        custom = [{"name": "HERMES_GATEWAY_BOOTSTRAP_STATE", "value": "stopped"},
                  {"name": "CUSTOM_INSTANCE_SETTING", "value": "preserved"}]
        docs = render(ROOT / "values.yaml", "--set", "instance=custom",
                      "--set-json", "hermes.env=" + json.dumps(custom))
        container = docs[("Deployment", "custom")]["spec"]["template"]["spec"]["containers"][0]
        self.assertEqual(container["env"][:len(custom)], custom)
        self.assertEqual(sum(entry["name"] == "HERMES_GATEWAY_BOOTSTRAP_STATE"
                             for entry in container["env"]), 1)
        self.assertNotIn("HERMES_DASHBOARD", {entry["name"] for entry in container["env"]})

    def test_existing_instances_preserve_state_and_explicit_image_choices(self):
        for path in sorted((ROOT / "deploy/woow-k3s").glob("*.yaml")):
            with self.subTest(instance=path.name):
                saved = yaml.safe_load(path.read_text())
                name = saved["instance"]
                before = render(path)
                after = render(path, "--set-string", f"hermes.image.repository={PIN['repository']}",
                               "--set-string", f"hermes.image.tag={PIN['tag']}")
                # An explicitly selected runtime may change only the agent image.
                normalized = copy.deepcopy(after)
                target = ("Deployment", name)
                old = before[target]["spec"]["template"]["spec"]["containers"][0]
                # Saved raw env lists remain authoritative, including ones
                # predating the fresh-volume bootstrap variable.
                expected_intent = [entry for entry in saved["hermes"].get("env", VALUES["hermes"]["env"])
                                   if entry["name"] == "HERMES_GATEWAY_BOOTSTRAP_STATE"]
                self.assertEqual([entry for entry in old["env"]
                                  if entry["name"] == "HERMES_GATEWAY_BOOTSTRAP_STATE"], expected_intent)
                new = normalized[target]["spec"]["template"]["spec"]["containers"][0]
                new["image"] = old["image"]
                self.assertEqual(normalized, before)
                deployment = after[target]
                self.assertEqual(deployment["spec"]["strategy"]["type"], "Recreate")
                self.assertEqual(deployment["spec"]["replicas"], saved["hermes"].get("replicaCount", 1))
                pod = deployment["spec"]["template"]["spec"]
                claim = saved["hermes"]["persistence"]["claimName"]
                data = next(volume for volume in pod["volumes"] if volume["name"] == "hermes-data")
                self.assertEqual(data["persistentVolumeClaim"]["claimName"], claim)
                self.assertIn(("PersistentVolumeClaim", claim), after)
                self.assertFalse(any(kind == "Secret" for kind, _ in after))
                for doc in after.values():
                    self.assertEqual(doc["metadata"].get("namespace"), "upgrade-sentinel")
                    if doc["kind"] == "PersistentVolumeClaim":
                        self.assertEqual(doc["metadata"]["annotations"]["helm.sh/resource-policy"], "keep")
                image = saved["hermes"].get("image", PIN)
                self.assertEqual(old["image"], f"{image['repository']}:{image['tag']}")


if __name__ == "__main__":
    unittest.main()

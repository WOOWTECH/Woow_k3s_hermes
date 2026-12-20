#!/usr/bin/env python3
"""Render saved instance shapes and check image-only upgrades preserve state references."""
from __future__ import annotations

import copy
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

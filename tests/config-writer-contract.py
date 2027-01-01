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
    only to match one live object) is never mounted, so nothing executes it;
  * chart 2.3.0 (Hermes 1.x): a mounted ConfigMap script may write config.yaml only when it
    is mounted into the agent's /etc/cont-init.d/ and nowhere else. s6 runs cont-init.d
    after stage2 and before it starts the gateway and the Dashboard: the fix the HA
    add-on used for F6. The first-start defaults hook (files/first-start/) is one; the
    default-plugin hold (003-woow-data-owner, 004-woow-hold-defaults) is another, and must
    sort before upstream stage2 (01-hermes-setup) so it writes before stage2's installer runs.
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


CONT_INIT = "/etc/cont-init.d/"


def cont_init_only_keys(docs: list[dict]) -> set[tuple[str, str]]:
    """(configmap, key) pairs whose every mount is a file in the hermes-agent's /etc/cont-init.d/."""
    where: dict[tuple[str, str], set[str]] = {}
    for doc in docs:
        if doc["kind"] not in ("Deployment", "StatefulSet", "DaemonSet"):
            continue
        pod = doc["spec"]["template"]["spec"]
        volumes = {v["name"]: v["configMap"] for v in pod.get("volumes") or [] if "configMap" in v}
        for group in ("initContainers", "containers"):
            for container in pod.get(group) or []:
                for mount in container.get("volumeMounts") or []:
                    cm = volumes.get(mount["name"])
                    if cm is None:
                        continue
                    agent = group == "containers" and container["name"] == "hermes-agent"
                    items = cm.get("items") or []
                    for item in items or [{"key": "*", "path": "*"}]:
                        if mount.get("subPath") and mount["subPath"] != item["path"]:
                            continue
                        path = mount["mountPath"] if mount.get("subPath") else mount["mountPath"].rstrip("/") + "/" + item["path"]
                        ok = agent and bool(mount.get("subPath")) and path.startswith(CONT_INIT) and "/" not in path[len(CONT_INIT):]
                        where.setdefault((cm["name"], item["key"]), set()).add("ok" if ok else path)
    return {pair for pair, paths in where.items() if paths == {"ok"}}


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
        pre_service = cont_init_only_keys(docs)
        for name in sorted(mounted_configmaps(docs) & configmaps.keys()):
            for key, value in (configmaps[name].get("data") or {}).items():
                if (name, key) in pre_service:
                    continue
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

    def test_first_start_defaults_run_from_cont_init_only(self):
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh")
        names = {doc["metadata"]["name"] for doc in docs if doc["kind"] == "ConfigMap"
                 and doc["metadata"]["name"].startswith("fresh-first-start-")}
        self.assertEqual(len(names), 1, "the first-start defaults ConfigMap is rendered by default")
        self.assertIn((names.pop(), "06-woow-1x-defaults"), cont_init_only_keys(docs))

    def test_guard_detects_the_first_start_script_mounted_elsewhere(self):
        # Negative control: the same writer mounted outside /etc/cont-init.d (e.g. run from postStart) is rejected.
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh")
        deployment = next(doc for doc in docs if doc["kind"] == "Deployment" and doc["metadata"]["name"] == "fresh")
        container = deployment["spec"]["template"]["spec"]["containers"][0]
        container["volumeMounts"].append({"name": "hermes-first-start", "mountPath": "/opt/woow/06-woow-1x-defaults",
                                          "subPath": "06-woow-1x-defaults", "readOnly": True})
        with self.assertRaises(AssertionError):
            self.check("values.yaml", docs)

    def test_first_start_defaults_can_be_turned_off(self):
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh", "--set", "hermes.firstStartDefaults.enabled=false")
        self.assertFalse([doc for doc in docs if doc["kind"] == "ConfigMap" and "-first-start-" in doc["metadata"]["name"]])

    def hold(self, docs: list[dict]) -> tuple[str, dict]:
        names = [doc["metadata"]["name"] for doc in docs if doc["kind"] == "ConfigMap"
                 and doc["metadata"]["name"].startswith("fresh-hold-defaults-")]
        self.assertEqual(len(names), 1, "the hold-defaults ConfigMap is rendered by default")
        deployment = next(doc for doc in docs if doc["kind"] == "Deployment" and doc["metadata"]["name"] == "fresh")
        return names[0], deployment["spec"]["template"]["spec"]["containers"][0]

    def test_default_plugin_hold_runs_from_cont_init_only_before_stage2(self):
        # Owner decision 2027-01-02 (phase 1): google, qqbot and weixin are not installed automatically.
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh")
        name, container = self.hold(docs)
        keys = cont_init_only_keys(docs)
        for key in ("003-woow-data-owner", "004-woow-hold-defaults"):
            self.assertIn((name, key), keys)
        # s6 runs /etc/cont-init.d in byte order: both must sort before upstream stage2.
        hooks = sorted([m["mountPath"].rsplit("/", 1)[1] for m in container["volumeMounts"]
                        if m["mountPath"].startswith(CONT_INIT)] + ["01-hermes-setup"])
        self.assertEqual(hooks[:3], ["003-woow-data-owner", "004-woow-hold-defaults", "01-hermes-setup"])
        env = {e["name"]: e.get("value") for e in container["env"]}
        self.assertEqual(env.get("WOOW_HOLD_DEFAULT_PLUGINS"), "google qqbot weixin")
        self.assertNotIn("HERMES_DISABLE_LAZY_INSTALLS", env, "lazy installs must stay on (left-core migration)")
        configmap = next(doc for doc in docs if doc["kind"] == "ConfigMap" and doc["metadata"]["name"] == name)
        for key in ("003-woow-data-owner", "004-woow-hold-defaults"):
            self.assertEqual(configmap["data"][key], (ROOT / "files/first-start" / key).read_text())

    def test_default_plugin_hold_is_independent_of_first_start_defaults(self):
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh", "--set", "hermes.firstStartDefaults.enabled=false")
        self.hold(docs)
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh", "--set", "hermes.defaultPluginsHold.enabled=false")
        self.assertFalse([doc for doc in docs if doc["kind"] == "ConfigMap" and "-hold-defaults-" in doc["metadata"]["name"]])
        deployment = next(doc for doc in docs if doc["kind"] == "Deployment" and doc["metadata"]["name"] == "fresh")
        container = deployment["spec"]["template"]["spec"]["containers"][0]
        self.assertFalse([m for m in container["volumeMounts"] if m["name"] == "hermes-hold-defaults"])
        self.assertNotIn("WOOW_HOLD_DEFAULT_PLUGINS", {e["name"] for e in container["env"]})
        self.assertTrue([m for m in container["volumeMounts"] if m["name"] == "hermes-first-start"])

    def test_committed_instances_get_the_default_plugin_hold(self):
        for path in sorted((ROOT / "deploy/woow-k3s").glob("*.yaml")):
            with self.subTest(instance=path.name):
                docs = render(path)
                name = next(doc["metadata"]["name"] for doc in docs if doc["kind"] == "ConfigMap"
                            and "-hold-defaults-" in doc["metadata"]["name"])
                self.assertIn((name, "004-woow-hold-defaults"), cont_init_only_keys(docs))

    def test_default_plugin_hold_rejects_bad_names(self):
        for value in ("hermes.defaultPluginsHold.plugins={Bad Name}", "hermes.defaultPluginsHold.plugins=null"):
            with self.subTest(value=value), self.assertRaises(subprocess.CalledProcessError):
                render(ROOT / "values.yaml", "--set", "instance=fresh", "--set", value)

    def test_guard_detects_the_hold_script_mounted_elsewhere(self):
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh")
        _, container = self.hold(docs)
        container["volumeMounts"].append({"name": "hermes-hold-defaults", "mountPath": "/opt/woow/004-woow-hold-defaults",
                                          "subPath": "004-woow-hold-defaults", "readOnly": True})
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

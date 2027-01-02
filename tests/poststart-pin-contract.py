#!/usr/bin/env python3
"""The agent postStart hook installs nothing from PyPI unpinned.

Up to chart 2.2.x the default hook ran `pip install --target="$SITE" ddgs`: no version, no hash, with
dependency resolution, at every pod start, so a pod could pick up any newer ddgs (and whatever primp,
lxml or click it asked for) that reached PyPI. Chart 2.3.0 pins it the way the Podman image
(container/deps/ddgs.txt) and the HA add-on do: ddgs 9.16.1 by wheel sha256, `--no-deps
--require-hashes --no-cache-dir`. The Hermes v1.1.2 base already ships ddgs 9.16.1 with primp 2.0.2,
so on this image the step is a verified no-op.

Checked on the default render and every committed instance file:
  * every `pip install` in a rendered agent postStart hook reads a requirements file (`-r`) with
    `--require-hashes --no-deps`, and every requirement written for it is `name==version
    --hash=sha256:<64 hex>`; no bare package name is passed on the command line;
  * the default hook pins exactly ddgs 9.16.1 with the wheel hash below;
  * the ddgs step, run by sh against a stub `pip` and a stub venv python, calls pip with those flags
    and that one requirement, and removes its temporary requirements file;
  * a negative control: the old unpinned hook is rejected.
Exception: eugenechen-hermes-hermes.yaml is a field-for-field replay of a live pod template that is
intentionally disabled (replicas: 0); its hook keeps the old line until that instance is
re-templated with the owner's approval (changing it changes its pod-template hash).

  python3 tests/poststart-pin-contract.py      (needs helm and PyYAML, as tests/config-writer-contract.py)
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
PH = ",".join(f"placeholders.{key}=synthetic" for key in (
    "DOMAIN", "DASHBOARD_PASSWORD", "WEBUI_PASSWORD", "POSTGRES_PASSWORD",
    "MINIMAX_API_KEY", "CF_TUNNEL_TOKEN",
))
DDGS = "ddgs==9.16.1 --hash=sha256:9ac0b3c19d865a9bfbf7bc7cc8090bd43d1e7adfb083a017bbece360a22e21b6"
VENV_PY = "/opt/hermes/.venv/bin/python3"
# Live replay of a disabled instance (see the docstring).
UNPINNED_ALLOWED = {"eugenechen-hermes-hermes.yaml"}
PIN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*==[0-9][0-9A-Za-z.+!_-]*(?: --hash=sha256:[0-9a-f]{64})+$")
OLD_HOOK = ('SITE=$(/opt/hermes/.venv/bin/python3 -c "import site;print(site.getsitepackages()[0])" 2>/dev/null) '
            '&& pip install --break-system-packages -q --target="$SITE" ddgs 2>/dev/null || true')


def render(values: Path, *extra: str) -> list[dict]:
    output = subprocess.run([
        "helm", "template", "pin-check", str(ROOT), "-n", "pin-check",
        "-f", str(values), "--set-string", PH, *extra,
    ], check=True, capture_output=True, text=True).stdout
    return [doc for doc in yaml.safe_load_all(output) if doc]


def post_start_hooks(docs: list[dict]) -> list[str]:
    hooks = []
    for doc in docs:
        if doc["kind"] not in ("Deployment", "StatefulSet", "DaemonSet"):
            continue
        for container in doc["spec"]["template"]["spec"].get("containers") or []:
            hook = (container.get("lifecycle") or {}).get("postStart") or {}
            if "exec" in hook:
                command = hook["exec"]["command"]
                hooks.append(command[-1] if command[:2] == ["sh", "-c"] else " ".join(command))
    return hooks


def pip_problems(hook: str) -> list[str]:
    problems = []
    for statement in re.split(r";|&&|\|\|", hook):
        statement = statement.strip()
        if not re.search(r"\bpip3?\s+install\b", statement):
            continue
        for flag in ("--require-hashes", "--no-deps"):
            if flag not in statement:
                problems.append(f"pip install without {flag}: {statement}")
        args = re.split(r"\s+", statement.split("install", 1)[1].strip())
        bare = [a for a in args if a and not a.startswith("-") and not a.startswith('"$') and "=" not in a
                and a not in ("2>/dev/null",)]
        # What follows -r is the requirements file, not a package.
        for i, a in enumerate(args):
            if a == "-r" and i + 1 < len(args) and args[i + 1] in bare:
                bare.remove(args[i + 1])
        if bare:
            problems.append(f"pip install names packages on the command line: {bare}")
        if " -r " not in f" {statement} ":
            problems.append(f"pip install without a requirements file: {statement}")
    for line in re.findall(r"printf '([^']*)'", hook):
        for req in line.replace("\\n", "\n").splitlines():
            if req.strip() and not PIN.match(req.strip()):
                problems.append(f"requirement without version and hash: {req}")
    return problems


def ddgs_step(hook: str) -> str:
    start = hook.index("SITE=$(")
    end = hook.index("true;", start) + len("true")
    return hook[start:end]


class PostStartPinContract(unittest.TestCase):
    def test_default_hook_pins_ddgs_by_hash(self):
        hooks = post_start_hooks(render(ROOT / "values.yaml", "--set", "instance=fresh"))
        self.assertEqual(len(hooks), 1, hooks)
        self.assertEqual(pip_problems(hooks[0]), [])
        self.assertIn(f"printf '{DDGS}\\n'", hooks[0])
        self.assertEqual(len(re.findall(r"\bpip3?\s+install\b", hooks[0])), 1)

    def test_committed_instances_have_no_unpinned_pip(self):
        for path in sorted((ROOT / "deploy/woow-k3s").glob("*.yaml")):
            with self.subTest(instance=path.name):
                problems = [p for hook in post_start_hooks(render(path)) for p in pip_problems(hook)]
                if path.name in UNPINNED_ALLOWED:
                    self.assertTrue(problems, f"{path.name} is pinned now: drop it from UNPINNED_ALLOWED")
                else:
                    self.assertEqual(problems, [])

    def test_guard_rejects_the_old_unpinned_hook(self):
        docs = render(ROOT / "values.yaml", "--set", "instance=fresh",
                      "--set-string", f"hermes.lifecyclePostStart={OLD_HOOK}")
        problems = pip_problems(post_start_hooks(docs)[0])
        self.assertTrue(any("--require-hashes" in p for p in problems), problems)
        self.assertTrue(any("['ddgs']" in p for p in problems), problems)
        unhashed = OLD_HOOK.replace("ddgs 2>/dev/null", "--no-deps --require-hashes -r \"$REQ\" 2>/dev/null") \
            .replace("&& pip", "&& printf 'ddgs==9.16.1\\n' >\"$REQ\" && pip")
        self.assertTrue(any("without version and hash" in p for p in pip_problems(unhashed)))

    def test_ddgs_step_runs_pip_with_the_pinned_requirement(self):
        hook = post_start_hooks(render(ROOT / "values.yaml", "--set", "instance=fresh"))[0]
        step = ddgs_step(hook)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            site = tmp / "site-packages"
            site.mkdir()
            (tmp / "bin").mkdir()
            venv_py = tmp / "venv-python3"
            venv_py.write_text(f"#!/bin/sh\necho {site}\n")
            pip = tmp / "bin" / "pip"
            # The stub records its arguments and the requirements file it was given.
            pip.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >"$LOG.args"\n'
                           'while [ $# -gt 0 ]; do [ "$1" = -r ] && cp "$2" "$LOG.req" && echo "$2" >"$LOG.path"; shift; done\n')
            for script in (venv_py, pip):
                script.chmod(script.stat().st_mode | stat.S_IXUSR)
            log = tmp / "pip"
            env = {**os.environ, "PATH": f"{tmp / 'bin'}:/usr/bin:/bin", "LOG": str(log), "TMPDIR": str(tmp)}
            result = subprocess.run(["sh", "-c", step.replace(VENV_PY, str(venv_py))],
                                    env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            args = Path(f"{log}.args").read_text().split("\n")
            for flag in ("install", "--break-system-packages", "--no-deps", "--require-hashes",
                         "--no-cache-dir", f"--target={site}", "-r"):
                self.assertIn(flag, args)
            self.assertEqual(Path(f"{log}.req").read_text(), DDGS + "\n")
            self.assertFalse(Path(Path(f"{log}.path").read_text().strip()).exists(),
                             "the temporary requirements file must be removed")


if __name__ == "__main__":
    unittest.main(verbosity=2)

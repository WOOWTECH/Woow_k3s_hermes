#!/usr/bin/env python3
"""Run inside the chart image: the core is exactly the upstream release plugins/lock.json pins.

Chart 2.3.0: Hermes v1.1.2 ships the hermes-agent 1.0.1 Dashboard fix itself, so the 0.23.6
backport (its docker/patches/ pins and in-image pin file) is gone. This replaces
that pin check: the install stamp, the image provenance marker and the runtime version name
lock.json's hermes.version and hermes.commit, and the two Dashboard files are byte-for-byte
upstream v1.1.2 (the same upstream source hashes the Podman package pins in
container/upstream.json; nothing in docker/Dockerfile.hermes-agent may change them).

  /opt/hermes/.venv/bin/python -I tests/upstream-release-image.py --lock plugins/lock.json
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

# Upstream v1.1.2 (d8778557) source. Re-pin together with lock.json on a base bump.
DASHBOARD_SHA256 = {
    "1.1.2": {
        "hermes_cli/dashboard_auth/middleware.py": "c8b6920ee37091c40ce9020ffb26ff541f226816c3eeac8d3348597bfa458735",
        "hermes_cli/web_git.py": "7c4aab4366329925fa3e4012cb1c65029d3ae77d9545eed7bbfbe7ffec7b41f8",
    },
}

parser = argparse.ArgumentParser()
parser.add_argument("--lock", type=Path, required=True)
parser.add_argument("--root", type=Path, default=Path("/opt/hermes"))
parser.add_argument("--marker", type=Path, default=Path("/etc/hermes/image-provenance.json"))
args = parser.parse_args()

hermes = json.loads(args.lock.read_text())["hermes"]
version, commit = hermes["version"], hermes["commit"]
assert ":v%s@sha256:" % version in hermes["base_image"], "lock.json base_image is not v" + version
assert version in DASHBOARD_SHA256, "no reviewed Dashboard hashes for v" + version

stamp = json.loads((args.root / "install-stamp.json").read_text())
marker = json.loads(args.marker.read_text())
assert stamp["baseVersion"] == stamp["displayVersion"] == version, "install stamp is not v" + version
assert stamp["commit"] == marker["revision"] == commit, "upstream commit differs from lock.json"
assert not stamp.get("dirty"), "upstream install stamp is dirty"

sys.path.insert(0, str(args.root))
from hermes_cli.version_info import get_version_info  # noqa: E402

info = get_version_info()
assert info.base_version == version and info.commit == commit, "runtime version is not v" + version
assert info.distance == 0, "runtime is not the exact release"

for name, digest in DASHBOARD_SHA256[version].items():
    actual = hashlib.sha256((args.root / name).read_bytes()).hexdigest()
    assert actual == digest, "%s differs from upstream v%s" % (name, version)

print(json.dumps({"core": version, "commit": commit, "dashboard_files": sorted(DASHBOARD_SHA256[version])},
                 sort_keys=True))

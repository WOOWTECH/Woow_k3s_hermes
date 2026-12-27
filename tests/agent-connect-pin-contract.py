#!/usr/bin/env python3
"""The Agent Connect rc.6 pin: written once, checked against the published tag.

`plugins/lock.json` (plugins.hermes-paseo) is the only place this repository names the
plugin commit, its archive SHA-256 and the r5 runtime manifest pair. The ConfigMap
template, the staging script and every contract test read them from there, so
re-keying to the released commit is an edit of that one entry. This check enforces it:

  * no other tracked file repeats the pinned commit, archive SHA-256 or manifest hashes,
    or names the reviewed candidate commit;
  * while tag v0.1.5-rc.6 does not exist, the pin must be the reviewed candidate
    (plugin draft PR #24 head), the lock notes must start with the PENDING sentence and
    docs/migration/2026-12-27-agent-connect-rc6.md must carry the PENDING notice
    (this chart stays a draft; nothing here is a release);
  * once the tag exists, the pinned commit must equal the commit the tag points to and
    both PENDING markers must be gone, so this check turns red on the first run after
    rc.6 is tagged until the lock is re-keyed.

The archive SHA-256, host files and runtime manifests at the pinned commit are verified
by tests/plugin-archive-contract.py (it downloads archive/<commit>.tar.gz).
--offline skips the tag lookup and keeps the local structure checks.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "plugins/lock.json"
GUIDE = ROOT / "docs/migration/2026-12-27-agent-connect-rc6.md"
SELF = "tests/agent-connect-pin-contract.py"
TAG = "v0.1.5-rc.6"
# Reviewed rc.6 candidate (plugin draft PR #24 head); valid only while the tag does not exist.
CANDIDATE = "1afcf35486ee3fa52900e200043f1eb20be6a5cf"
NOTES_PENDING = "PENDING rc.6 TAG"
GUIDE_PENDING = r"^> \*\*PENDING until plugin `0\.1\.5-rc\.6` is tagged"

failures: list[str] = []


def check(condition: object, message: str) -> None:
    if not condition:
        failures.append(message)


entry = json.loads(LOCK_PATH.read_text())["plugins"]["hermes-paseo"]
commit = entry.get("commit", "")
check(re.fullmatch(r"[0-9a-f]{40}", commit), "plugins/lock.json hermes-paseo.commit must be a full 40-hex commit")
check(entry.get("tag") == TAG and entry.get("version") == TAG[1:],
      f"plugins/lock.json hermes-paseo must be tag {TAG} / version {TAG[1:]}")
pinned = {"commit": commit}
for field in ("archive_sha256", "runtime_manifest_sha256", "runtime_lock_sha256"):
    value = entry.get(field, "")
    check(re.fullmatch(r"[0-9a-f]{64}", value), f"plugins/lock.json hermes-paseo.{field} must be 64-hex")
    pinned[field] = value

# The pin is not repeated anywhere else: templates, scripts and tests read the lock.
tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout
for name in tracked.decode().split("\0"):
    path = ROOT / name
    if not name or name in ("plugins/lock.json", SELF) or not path.is_file():
        continue
    text = path.read_bytes().decode(errors="replace")
    for field, value in pinned.items():
        if value and value in text:
            failures.append(f"{name} repeats the pinned {field}; read it from plugins/lock.json instead")
    if CANDIDATE != commit and CANDIDATE in text:
        failures.append(f"{name} names the rc.6 candidate commit")

markers = {
    "notes": entry.get("notes", "").startswith(NOTES_PENDING),
    "guide": GUIDE.is_file() and re.search(GUIDE_PENDING, GUIDE.read_text(), re.M) is not None,
}
check(GUIDE.is_file(), f"{GUIDE.relative_to(ROOT)} is missing")

state = "offline"
if "--offline" not in sys.argv[1:]:
    refs = subprocess.run(["git", "ls-remote", "--tags", f"https://github.com/{entry['repository']}.git",
                           f"refs/tags/{TAG}", f"refs/tags/{TAG}^{{}}"],
                          capture_output=True, text=True, timeout=60, check=True).stdout.splitlines()
    rows = dict(reversed(line.split("\t")) for line in refs if line)
    tagged = rows.get(f"refs/tags/{TAG}^{{}}") or rows.get(f"refs/tags/{TAG}")
    if tagged:
        state = "released"
        check(commit == tagged, f"{TAG} is published at {tagged}: set plugins/lock.json commit (and archive_sha256) to it")
        check(not markers["notes"], f"{TAG} is published: drop the {NOTES_PENDING!r} sentence from the lock notes")
        check(not markers["guide"], f"{TAG} is published: remove the PENDING notice from {GUIDE.relative_to(ROOT)}")
    else:
        state = "pending"
        check(commit == CANDIDATE, f"{TAG} is not published: the only allowed pin is the reviewed candidate")
        check(markers["notes"] and markers["guide"],
              f"{TAG} is not published: keep the {NOTES_PENDING!r} lock notes and the PENDING notice")
else:
    check(markers["notes"] == markers["guide"], "the lock notes PENDING sentence and the guide PENDING notice go together")

if failures:
    for failure in failures:
        print("FAIL:", failure)
    sys.exit(1)
print(f"ok: Agent Connect pin {commit[:12]} ({state}); written once in plugins/lock.json")
if state == "pending":
    print(f"::warning::Agent Connect {TAG} is not tagged yet: plugins/lock.json still pins the reviewed candidate; "
          "keep this chart a draft. After the tag: re-key commit/archive_sha256 in plugins/lock.json and drop "
          "both PENDING markers.")

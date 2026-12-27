# Chart 2.2.3: Agent Connect rc.6 pin (draft)

Plugin `v0.1.5-rc.6` is published as a GitHub pre-release. It is the squash merge
of plugin PR #24 and has exactly the same tree as the reviewed candidate, so the
host files and the r5 runtime pair are unchanged by the squash; only the commit
and the archive SHA-256 differ from the candidate. `plugins/lock.json` pins the
tag's commit and the SHA-256 of `archive/<commit>.tar.gz` as downloaded from
GitHub. `tests/agent-connect-pin-contract.py` (chart CI) checks that the pin
equals the commit the tag points to.

Status: **chart draft, not released** (the plugin tag is released; this chart
is not). Stacked on Chart 2.2.2 (PR #9, rc.5 host files). The chart version
2.2.3 is a proposal: 2.2.2 itself still waits for the owner's version decision,
and this chart must be renumbered if that changes.

## What changes against Chart 2.2.2

| Item | Chart 2.2.2 | Chart 2.2.3 |
| --- | --- | --- |
| Plugin tag / version | `v0.1.5-rc.5` / `0.1.5-rc.5` | `v0.1.5-rc.6` / `0.1.5-rc.6` |
| Commit, archive SHA-256 | rc.5 tag commit | rc.6 tag commit, in `plugins/lock.json` only |
| Runtime pair | `0.11.2-r4-6ed7631fdc1b` | `0.11.2-r5-…` (`runtime` field in `plugins/lock.json`) |
| Runtime overrides | `hono` 4.13.16, `@hono/node-server` 2.1.6 | `hono` 4.13.28, `@hono/node-server` 2.1.13 |
| Unchanged overrides | `cross-spawn` 7.1.1, `semver` 7.8.6, `ws` 8.23.0; Paseo CLI 0.11.2 | same |
| Four host files | rc.5 bytes | same bytes (rc.6 `host/` is byte-identical) |

Read the exact values from the lock instead of copying them:

```bash
python3 -c 'import json; e=json.load(open("plugins/lock.json"))["plugins"]["hermes-paseo"]; print(json.dumps({k: e[k] for k in ("tag","commit","archive_sha256","runtime","runtime_manifest_sha256","runtime_lock_sha256")}, indent=2))'
```

The host files do not change, so the content-addressed adapter ConfigMap keeps
its name and data and the Hermes pod template renders identically: upgrading
from 2.2.2 rewrites only the ConfigMap's provenance annotations and does not
restart an instance by itself. The default stays disabled.

## One pin

`plugins/lock.json` is the only file that names the plugin commit, its archive
SHA-256 and the r5 manifest pair. The adapter ConfigMap template, the staging
script and every contract test read them from there;
`tests/agent-connect-pin-contract.py` fails if any other tracked file repeats one
of those values or names the pre-merge candidate commit. The pin must equal the
commit `v0.1.5-rc.6` points to (it did allow only the reviewed candidate while
the tag did not exist yet). `tests/plugin-archive-contract.py` then downloads
`archive/<commit>.tar.gz`, checks its SHA-256, the four host files against
`files/paseo-host/`, and both runtime manifests (manifest version `0.11.2-r5`,
the hono overrides).

The tag's commit differs from the candidate (squash merge), so the archive
SHA-256 changed; it was recomputed from the archive GitHub serves for the tag's
commit. The extracted tree is identical to the candidate's (no runtime byte
changed), so the reviewed r5 pair still applies. A future re-key whose tree
differs must review the new pair instead of only copying hashes.

## Upgrade and rollback (unchanged rules, new revision)

- **Prepare before stop**: stage the pinned source outside the active plugin
  directory and run `node bin/control.mjs prepare` with `{}` on stdin under the
  service UID and exact profile. Require exit 0 and `installed === true` while
  the old r4 daemon keeps running; only then stop r4 with the reviewed control
  flow, move the owned checkout to the pinned commit and start r5. Verify the
  existing pairing identity; do not pair again.
- Budget disk: r5 adds roughly 0.5–0.8 GB next to retained r4/r3/r2, and the
  upstream installer needs at least 1536 MiB free; a smaller volume stops at
  `INSUFFICIENT_DISK` and keeps the old service. Do not delete r4/r3/r2 for space.
- **Rollback from rc.6**: stop r5 using the rc.6 control modules, restore the
  rc.5 checkout, start the retained r4. Never drive an r5 daemon with rc.5
  control modules.
- `npm audit` of the prepared r5 tree must be clean; the upstream allowance for
  GHSA-fchq-xxfc-3c5m (expires 2027-01-31) should no longer be needed (the
  2026-12-27 rc.6 test runs prepared r5 with audit 0).

## No boot-time config rewrite

The HA add-on lost a plugin a member had just enabled in the native Dashboard:
its first-boot provisioning ran `hermes tools enable` after the Dashboard was up,
which saves the whole `config.yaml` without checking for concurrent changes.
This chart runs the public upstream image, which has no such step, and its own
boot-time code (agent postStart hook, extra and init containers, mounted
ConfigMap scripts) does not write `config.yaml`. `tests/config-writer-contract.py`
keeps it that way on the default render and every committed instance file. The
only exception is reproduced live state: eugenechen-hermes's hook deletes one
`  - hermes-cli` line as its first statement, before s6 starts the Dashboard;
moving it to an init container needs an owner-approved restart of that pod.
The `hermes-toolsets-override` ConfigMap's yq script is not mounted, so nothing
runs it.

## Acceptance

Source CI only: Helm lint/render/schema, the single-pin/tag check, published
archive staging with byte comparison of all four host files and both r5
manifests, runtime-pair rejection tests, and the amd64/arm64 runtime image
checks that boot the mounted host files. The rc.6 candidate (same tree as the
tag) was exercised outside this repository (staging Odoo, HAOS and Podman test
hosts, 2026-12-27); that is not evidence for a standalone k3s instance. No instance was changed.
Merge, tag, chart publication and any live rollout belong to the repository owner.

# Chart 2.3.0: Agent Connect rc.7 pin (draft)

> **PENDING until plugin `0.1.5-rc.7` is tagged.** `plugins/lock.json` pins the reviewed
> local candidate (one commit on top of `v0.1.5-rc.6`); it is not on GitHub yet. Open the plugin
> PR, re-key the lock to the PR head (and later to the commit the tag points to), re-read
> `archive_sha256` from GitHub's `archive/<commit>.tar.gz`, then remove this notice and the
> `PENDING rc.7 TAG` sentence from the lock notes. `tests/agent-connect-pin-contract.py` enforces
> both directions.

Why rc.7: since 2026-12-31 `npm audit` lists four high-severity `ws` advisories for `ws`
8.23.0, the version rc.6's runtime r5 carries. rc.7 moves only `ws` to 8.23.4 (runtime r6,
`runtime` field in `plugins/lock.json`) and adds r5 to the plugin's rollback list, so a daemon
started by rc.6 can still be stopped after the update. Paseo CLI stays 0.11.2.

## What changes against Chart 2.2.4

| Item | Chart 2.2.4 | Chart 2.3.0 |
| --- | --- | --- |
| Plugin tag / version | `v0.1.5-rc.6` / `0.1.5-rc.6` | `v0.1.5-rc.7` / `0.1.5-rc.7` (pending tag) |
| Commit, archive SHA-256 | rc.6 tag commit | rc.7 candidate, in `plugins/lock.json` only |
| Runtime pair | `0.11.2-r5-…` | `0.11.2-r6-…` (`runtime` field in `plugins/lock.json`) |
| Runtime overrides | `ws` 8.23.0, `hono` 4.13.28, `@hono/node-server` 2.1.13 | `ws` 8.23.4, rest unchanged |
| Four host files | rc.5 bytes | same bytes (rc.7 `host/` is byte-identical) |

Read the exact values from the lock instead of copying them:

```bash
python3 -c 'import json; e=json.load(open("plugins/lock.json"))["plugins"]["hermes-paseo"]; print(json.dumps({k: e[k] for k in ("tag","commit","archive_sha256","runtime","runtime_manifest_sha256","runtime_lock_sha256")}, indent=2))'
```

The host files do not change, so the content-addressed adapter ConfigMap keeps its name and data.
The archive SHA-256 in the lock is `git archive` of the candidate commit compressed with
`gzip -n`; the same method reproduces the SHA-256 of GitHub's archive of the rc.6 tag commit
(`083ae44d…`), so it is expected to match once the commit is on GitHub. Recheck it there anyway.

## Upgrade and rollback (unchanged rules, new revision)

- **Prepare before stop**: stage the pinned source outside the active plugin directory and run
  `node bin/control.mjs prepare` with `{}` on stdin under the service UID and exact profile.
  Require exit 0 and `installed === true` while the old daemon keeps running; only then stop it
  with the reviewed control flow, move the owned checkout to the pinned commit and start r6.
  Verify the existing pairing identity; do not pair again.
- Budget disk: r6 adds roughly 0.5–0.8 GB next to retained r5/r4/r3/r2, and the upstream
  installer needs at least 1536 MiB free; a smaller volume stops at `INSUFFICIENT_DISK` and keeps
  the old service. Do not delete retained runtimes for space.
- **Rollback from rc.7**: stop r6 using the rc.7 control modules, restore the previous checkout,
  start its retained runtime. Never drive an r6 daemon with older control modules.
- `npm audit` of the prepared r6 tree must be clean (r55 local run: 0 findings; rc.6's r5 has the
  four `ws` advisories).

## Evidence (local, 2027-01-01)

The candidate passed the plugin's own tests (`node --test` 269/269, locked runtime smoke, audit
gate) and a cluster1 rehearsal on the Podman 1.1.2 candidate and on woow6 with an rc.4 shallow
install (update to rc.7, restart, rollback). The rehearsal ran on Podman, not on this chart.

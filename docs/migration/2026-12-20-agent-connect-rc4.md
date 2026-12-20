# Chart 2.2.1: optional Agent Connect rc.4

Chart **2.2.1** keeps Hermes core/image **0.23.6** and adopts the optional public
Agent Connect release below. Chart 2.2.0 and its published assets remain intact;
the prior [core upgrade guide](2026-12-20-hermes-0.23.6.md) is historical evidence.

| Item | Reviewed pin |
| --- | --- |
| Source | [WOOWTECH/hermes-paseo-plugin v0.1.5-rc.4](https://github.com/WOOWTECH/hermes-paseo-plugin/releases/tag/v0.1.5-rc.4) |
| Full commit | `1636226611225372090017deb583e4c3c9607bc8` |
| Source archive SHA-256 | `84d9a8400d6ffeba0d411e214fadc692592c7c6e7531c8ff7ebe1ccba3713a52` |
| Runtime pair | `0.11.2-r4-6ed7631fdc1b` (Paseo CLI remains 0.11.2) |
| runtime/package.json SHA-256 | `5f91a066446222888afb2754c61a32f62bc2bd3befc4943a97eebdd06e5c6b54` |
| runtime/package-lock.json SHA-256 | `6ed7631fdc1bcceb45c5e58602d223c2c29f981b1a07decbd5f469f614bbd380` |

The published source preserves the reviewed functional host/runtime bytes from
`6420e9b`; this consumer review verifies the exact archive and manifest pair.
The runtime refresh pins cross-spawn 7.1.1, semver 7.8.6 and ws 8.23.0 while
retaining Paseo 0.11.2. See the pinned [upstream contract](https://github.com/WOOWTECH/hermes-paseo-plugin/blob/1636226611225372090017deb583e4c3c9607bc8/docs/runtime-security-refresh.md).
Plugin source staging/CI does not install or execute the Agent Connect runtime.

All four `files/paseo-host` payloads are already byte-exact canonical rc.4,
including the native 0.23.6 launcher. Chart 2.2.1 changes provenance annotations
to the reviewed source/runtime pair; the ConfigMap content hash/name, immutable
data, read-only mounts and native authentication gate remain the same.
`hermes.paseoHostAdapter.enabled` still defaults to false. A Helm upgrade neither
installs nor updates an existing plugin. Omnigent remains `v0.1.0-rc.21` at its
prior source/runtime lock. Prior migration guides are unchanged.

## Stage and review before any stop

1. Coordinate one instance at a time with its owner. The last inventory found no
   actual standalone Agent in the documented namespaces; source publication is
   not evidence of a live deployment. Positively identify the instance first.
2. Preserve the existing Helm revision, values, image, UID/GID, complete profile,
   plugin source, private account/pairing inventory and rollback materials. Keep
   `plugin-data`, conversation history, selected target and model/MCP settings.
   Do not log credentials, pairing links or private identity contents.
3. Stage outside the active plugin directory, using the existing source-only
   command. Its receipt verifies archive, manifest pair and canonical host
   hashes, and says installed=false, enabled=false, paired=false:

   ```bash
   python3 scripts/stage-optional-plugins.py --plugin hermes-paseo \
     --output /tmp/hermes-paseo-0.1.5-rc.4
   ```

4. Budget the new r4 install, its private npm cache, retained r3/r2 and backups
   before preparation. The upstream installer requires at least 1536 MiB free;
   use a larger bound if those retained resources require it. Apply the local
   storage gate on pi1 before any bulk operation; do runtime work on approved
   CI/build hosts. Never delete r3/r2 or source/backup data to make the step fit.
5. Under the same service UID and exact existing `HERMES_HOME`/profile, use the
   separately reviewed candidate directory and supported Node/npm environment:

   ```bash
   printf '{}\n' | node bin/control.mjs prepare
   ```

   This command belongs to the candidate plugin, not the chart. Require both
   exit status **0** and JSON **installed === true**. Preparation must leave
   the old daemon serving; it does not select a new connection target, change
   identity/configuration, pair a device or stop/start the service. If it fails,
   keep the old service and investigate the returned capacity/error condition.

## Commit the reviewed update only after preparation

After successful preparation and owner approval, stop the old daemon through
the reviewed rc.4 control flow, which recognizes exact retained r3 receipts.
Then use Hermes's native owned-checkout update flow to select/verify the full
rc.4 commit above. If the flow cannot select that commit or ownership fails,
stop and obtain an owner-reviewed update path. Do not force reinstall, overlay
the staging tree onto the active plugin or replace the profile/plugins folder.

Start the reviewed plugin under its existing account. Confirm health, the
installed source/runtime pair, prior manual-stop/enable choices and private
before/after identity/state. Existing pairing is retained; a new pairing is not
an upgrade step. Model calls, relay/device notifications and conversation/data
acceptance require separate owner authorization. Smart push is not supplied by
this runtime refresh; official Hermes Mobile remains a separate connector.

## Retained rollback

Keep runtime r3 `0.11.2-r3-523d451cc096` and r2, exact receipts and the original
plugin source available offline. Do not prune them after preparation. The rc.4
control path uses the old daemon's exact retained revision for control/stop;
unknown revisions and forged/missing receipts are refused.

To roll back, stop r4 using rc.4 first, restore the reviewed prior plugin source
and start its retained r3. Do not run rc.3 control modules against an r4 daemon.
Preserve r2 and the full cold backup until the owner's retention condition is
met. A source/Helm rollback does not undo persisted data-format changes from a
separate core upgrade. Preserve the earlier core/image rollback evidence.

## Source acceptance and publication

Required checks are native Helm lint/render/schema, published plugin-archive
staging/hash/provenance tests, runtime-pair rejection tests, and both amd64/arm64
host image checks including actual s6 boot. Prior image/auth/state checks remain.
The archive test stages only disposable source; it installs no dependency tree.

Parent owns review/merge, Chart **2.2.1** packaging/publication and subsequent
mirror synchronization. Never retag 2.2.0. Passing source CI does not establish
an installed plugin, a live upgrade, retained real identity or device delivery.

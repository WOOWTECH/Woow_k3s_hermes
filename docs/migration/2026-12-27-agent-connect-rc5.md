# Chart 2.2.2: Agent Connect rc.5 host files (draft)

Status: **draft, not released.** Chart 2.2.2 keeps Hermes core/image **0.23.6**,
keeps the optional plugin runtime at **r4**, and replaces the one host file that
changed upstream between hermes-paseo rc.4 and rc.5. Chart 2.2.1 and the
[rc.4 adoption guide](2026-12-20-agent-connect-rc4.md) remain the reference for
preparation gates and rollback boundaries; only the pins below change.

| Item | Reviewed pin |
| --- | --- |
| Source | [WOOWTECH/hermes-paseo-plugin v0.1.5-rc.5](https://github.com/WOOWTECH/hermes-paseo-plugin/releases/tag/v0.1.5-rc.5) (pre-release; the tag points at the commit below) |
| Full commit | `862c154e49e3f43efbfc339aca8b348eb0c3d09e` |
| Source archive SHA-256 | `f7367d8c7ca60973140321f083557a49c261a8e59f03debc78e71cf0431bff29` (`archive/<commit>.tar.gz`) |
| Runtime pair | `0.11.2-r4-6ed7631fdc1b` — unchanged from rc.4 |
| runtime/package.json SHA-256 | `5f91a066446222888afb2754c61a32f62bc2bd3befc4943a97eebdd06e5c6b54` (same as rc.4) |
| runtime/package-lock.json SHA-256 | `6ed7631fdc1bcceb45c5e58602d223c2c29f981b1a07decbd5f469f614bbd380` (same as rc.4) |

## Host files

| File | rc.4 (Chart 2.2.1) SHA-256 | rc.5 (Chart 2.2.2) SHA-256 |
| --- | --- | --- |
| `hermes` | `5f21791f51db6a44233e4817cf7cfe733b7851e08dcc6c99dddcfc59918e8bf1` | unchanged |
| `dashboard_control.py` | `542cb4cd394b6c1b068723dd68cb16cdb98a77f4e7147aab3632ae8f6968d01e` | `10a3e345b62e8ebf046aeef337f1d24f636de8ac33886bd6cd1b21b1a65f6221` |
| `profile_lifecycle.py` | `3768bc96572512eb8040231641fe16d39611dd9e8b16153c79d31584c0ab1b55` | unchanged |
| `resource_limits.py` | `2195c5b2c5a88f6ddc81c24fe606b6a1911b1d7a2be6f48cc7eb86350f37512d` | unchanged |

The four files in `files/paseo-host/` are byte-for-byte the files in `host/` of
the rc.5 commit; the published-archive contract test stages the archive and
compares every byte. Upstream says the `dashboard_control.py` change must be
re-vendored by each platform (HA add-on, Podman, k3s, PaaS chart) before the
native Disable/Delete fix applies there.

What the rc.5 `dashboard_control.py` changes: only the **close direction**
(native Disable/Delete that the adapter intercepts) is relaxed. A request with a
verified native session that the browser attests as same-origin
(`Sec-Fetch-Site: same-origin`, `Sec-Fetch-Mode: cors|same-origin`, a
well-formed Origin) may turn the plugin off even when its Origin is not the
configured `publicUrl`. Requests without Fetch Metadata (plain http) still need
an exact Origin match, and an empty allow-list now matches nothing. Routes that
grant access are unchanged and always need an exact match. The Home Assistant
Ingress proof branch is inert here: it activates only when
`HERMES_PASEO_INGRESS_PROOF_FILE` is set, which this chart never sets.

Effect on a Helm upgrade: the content-addressed ConfigMap name changes
(for `instance=hermes`: `hermes-paseo-host-f21308e06aff` →
`hermes-paseo-host-5ef49c026024`), so an instance with
`hermes.paseoHostAdapter.enabled=true` restarts once. The adapter remains
disabled by default and none of the committed `deploy/woow-k3s/*.yaml` instance
files enable it; their `helm template` output is byte-identical to Chart 2.2.1
(checked for all three files). A Helm upgrade
does not install, update, enable or pair the plugin.

## Plugin update rc.4 → rc.5 on an existing daemon

rc.4 and rc.5 use the same r4 runtime, so `node bin/control.mjs prepare`
(still required, prepare-before-stop) finds r4 already installed. Stop the
daemon with the reviewed control flow, move the owned checkout to the full
rc.5 commit, start it and verify existing identity. Rollback to rc.4 is
source-only: stop r4 using rc.5, restore the rc.4 checkout, start the same r4.
Rollback to rc.3 stops r4 using rc.5 before restoring rc.3/r3. Keep r3/r2 as in
the rc.4 guide.

## rc.6: host files are byte-identical; runtime review pending

The rc.6 candidate (plugin draft PR #24, head
`1afcf35486ee3fa52900e200043f1eb20be6a5cf`, `plugin.yaml` version
`0.1.5-rc.6`) has a `host/` directory byte-identical to rc.5 (all four files
have the SHA-256 values above). **Adopting rc.6 therefore needs no host-file or
ConfigMap change in this chart.**

rc.6 does change the runtime, and this chart pins the runtime pair in
`plugins/lock.json`, so adopting rc.6 needs a separate consumer review of the
new pair. That review is **pending** until rc.6 is merged and tagged; do not
take the values below as reviewed:

| Item | rc.6 candidate value (1afcf35, not final) |
| --- | --- |
| Runtime | `0.11.2-r5-fbfb05455059` |
| runtime/package.json SHA-256 | `6520125eede835611b0bef1fac5a1c01e5c39b0ad0d6c595ba7365c8c01dfd45` |
| runtime/package-lock.json SHA-256 | `fbfb054550590e629cb13dbf80aa98002d6bb674bf612687b0da9e2df5a4d8d7` |
| Overrides that change | `hono` 4.13.16 → 4.13.28, `@hono/node-server` 2.1.6 → 2.1.13 |
| Overrides that stay | `cross-spawn` 7.1.1, `semver` 7.8.6, `ws` 8.23.0; Paseo CLI 0.11.2 |

Pending review checklist (after rc.6 is tagged):

1. Re-read the tag's commit; confirm `host/` is still byte-identical to rc.5 and
   the runtime pair still equals the values above. If the squash commit differs
   in any runtime byte, review the lock again instead of only changing pins.
2. Update `plugins/lock.json` (tag, version, commit, archive SHA-256 of
   `archive/<final commit>.tar.gz`, runtime, both manifest SHA-256 values) and
   the pins in `tests/plugin-release-contract.py`,
   `tests/paseo-host-adapter-contract.py` and the r4-specific assertions in
   `tests/plugin-archive-contract.py` (manifest version `0.11.2-r5`, the hono
   overrides).
3. `npm audit` of the prepared r5 tree must be clean; the upstream allowance for
   GHSA-fchq-xxfc-3c5m (expires 2027-01-31) should no longer be needed by r5.
4. Budget disk: r5 adds roughly 0.5–0.8 GB next to retained r4/r3/r2, and the
   upstream installer needs at least 1536 MiB free; a smaller volume stops at
   `INSUFFICIENT_DISK` and keeps the old service.
5. Rollback from rc.6: stop r5 using rc.6, reinstall rc.5, start the retained r4.
   Do not use rc.5 control modules against an r5 daemon.

## Acceptance

Source CI only: Helm lint/render/schema, published-archive staging with byte
comparison of all four host files, runtime-pair rejection tests, and the
amd64/arm64 runtime image checks that boot the mounted host files. This is not
evidence of a live upgrade, retained identity or device delivery; no standalone
instance was changed. Merge, chart publication and any live rollout belong to
the repository owner.

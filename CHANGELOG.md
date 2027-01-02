# Changelog

All notable changes to the WoowTech Hermes Agent deployment package.

## [2.3.0] - draft (local branch, not released) — Hermes 1.1.2, phase 1

- `appVersion` moves to Hermes **1.1.2**: `docker/Dockerfile.hermes-agent` builds on
  `nousresearch/hermes-agent:v1.1.2@sha256:9f8dd7b1…` (commit `d8778557`). Phase 1 keeps the
  interface members use: the legacy `hermes dashboard` (`HERMES_DASHBOARD=1`), not the 1.x Webapp.
  Upstream marks that dashboard deprecated without a removal version.
- Layer 8 (the 0.23.6 backport of the hermes-agent 1.0.1 Dashboard fix) and `docker/patches/` are
  removed: v1.1.2 contains the fix. `tests/runtime-release-contract.sh` now checks that it stays gone.
- **Security: PyAV 18.1.1 -> 19.1.0, so its bundled FFmpeg libraries move from 8.1.3 to 9.1** (same
  change as the HA add-on 0.1.25 draft `6388f41` and the Podman image). The v1.1.2 base brings PyAV
  18.1.1 for local speech-to-text (faster-whisper, the `stt` provider `local`, used when no provider is
  set and Hermes is not signed in to Nous); its FFmpeg 8.1.3 has 15 Critical/High vulnerabilities fixed
  in 9.1 (found by the HA Store upgrade check on the same base; CVE-2026-135736 and CVE-2026-135743
  Critical). New Layer 5b in `docker/Dockerfile.hermes-agent`: `docker/deps/av.txt` pins the wheel by
  sha256 for both architectures image.yml builds (amd64 and arm64; both bundle FFmpeg 9.1), uv installs
  it into the venv, removes the 18.1.1 copy unpacked in upstream's uv cache and proves one PyAV and one
  libavcodec are left. `docker/patches/faster-whisper-av19.py` (byte-for-byte from the add-on, sha256
  `7b697afd…`) applies faster-whisper's merged, unreleased fix #1495 (PyAV 19 dropped
  `metadata_errors`), and the build decodes an Opus sample through `faster_whisper.audio.decode_audio`.
  `tests/runtime-image-contract.py` re-checks PyAV 19.1.0, FFmpeg 9.1 and the decode as uid 1000 in the
  pinned image; `tests/runtime-release-contract.sh` checks the pins, the patch hash and the build steps
  without an image. The `ffmpeg`/`ffprobe` commands (upstream's static 9.0.1) are not changed. Drop both
  files once the base ships PyAV >= 19.1 with a fixed faster-whisper.
- The agent postStart hook's ddgs install is pinned: `ddgs==9.16.1` by wheel sha256 with `--no-deps
  --require-hashes --no-cache-dir` from a temporary requirements file (the Podman image's pin). Before,
  it ran `pip install ddgs` unpinned with dependency resolution at every pod start. The v1.1.2 base
  already ships ddgs 9.16.1 and primp 2.0.2, so the step is a verified no-op. New
  `tests/poststart-pin-contract.py` (chart CI) fails on any unpinned `pip install` in a rendered
  postStart hook and runs the step against a stub pip. `deploy/woow-k3s/eugenechen-hermes-hermes.yaml`
  (a disabled, field-for-field live replay) keeps its old line; the test lists it as the one exception.
  The change alters the default pod template, so instances on the chart default roll once on upgrade
  (they do anyway for the 2.3.0 image).
- New `hermes.firstStartDefaults` (on by default): a cont-init script
  (`files/first-start/06-woow-1x-defaults`, from an immutable content-named ConfigMap) writes, once and
  only where `config.yaml` has no value, `display.prompt_suggestions: false`, `cron.proactive: false`,
  `goals.max_turns: 20`, `plugins.auto_apply: false` and `dashboard.sessions: legacy`, after upstream
  stage2 and before the gateway and dashboard start (stamp `/opt/data/.woow-k3s-defaults-1x-v1`).
  Existing instances get the values on their first 1.x start; a member's later change is kept.
  `tests/config-writer-contract.py` allows only that mount to write `config.yaml`.
- New `hermes.defaultPluginsHold` (on by default; owner decision 2027-01-02, phase 1): the default
  catalog plugins new in 1.x, `google`, `qqbot` and `weixin`, are not installed automatically.
  `files/first-start/004-woow-hold-defaults` (one canonical file shared by the three platforms, Podman
  image, HA add-on and this chart: sha256 `2457915961e3cbf3677bc9fbf082a7e8ecdf0dd1f7a463d890415a150a58e039`, in
  `files/first-start/PROVENANCE.sha256`, checked by lint.yml; on an error it logs only the exception
  type, never a line of `config.yaml`) runs from
  `/etc/cont-init.d` before upstream stage2 (`01-hermes-setup`) and records the names in each home's
  `_default_plugins_installed`, the ledger upstream's default-plugin installer reads, through
  upstream's own `write_config_key`, as the owner of `/opt/data`. Names come from
  `WOOW_HOLD_DEFAULT_PLUGINS` (set from `hermes.defaultPluginsHold.plugins`). A home that uses the
  feature (upstream `feature_in_use`: Gemini provider, QQ or WeChat credentials), or already has the
  plugin, is left alone, so upstream installs it as before. Agent Connect,
  `hermes-mobile-app-connector` (a default since 0.23.6), member installs
  (`hermes plugins install <name>`) and lazy installs are not affected. Plugins already installed are
  not disabled (`hermes plugins disable <name>` keeps their data). Known gap: a profile created while
  the pod runs still gets them from upstream's post-create step.
  k3s only: `003-woow-data-owner` runs first and, on a new volume whose `/opt/data` is owned by root
  (a fresh PVC), chowns that directory itself to hermes, as stage2 does a moment later; otherwise the
  shared hook would run as root and leave `config.yaml.lock` and `backups/` owned by root.
  Both scripts come from one immutable content-named ConfigMap (`<instance>-hold-defaults-<hash>`);
  `--set hermes.defaultPluginsHold.enabled=false` removes the mounts and the env entry. It is
  independent of `hermes.firstStartDefaults`. `tests/config-writer-contract.py` checks the mounts are
  cont-init only and sort before `01-hermes-setup`. Guide:
  `docs/migration/2027-01-02-hermes-1.1.2-default-plugins.md`.
- `HERMES_DASHBOARD_INSECURE` is dropped from the default env (no effect on 1.x). The two
  instance files under `deploy/woow-k3s/` still set it; drop it there when those instances move.
- Agent Connect: `plugins/lock.json` hermes-paseo moves to `v0.1.5-rc.7` (pending tag: the reviewed
  local candidate, runtime `0.11.2-r6-…`, `ws` 8.23.4); host files unchanged. Guide:
  `docs/migration/2027-01-01-agent-connect-rc7.md`. `tests/plugin-archive-contract.py` accepts
  `HERMES_PASEO_ARCHIVE=<file>` to check a local archive of the pinned commit.
- **PENDING IMAGE DIGEST:** `hermes.image.tag` is `1.1.2-woow1` without a digest until image.yml
  builds and tests the candidate; the release contract allows that only with the PENDING sentence in
  `plugins/lock.json`. Do not release this chart before the digest is pinned.
- Data: the first 1.x start migrates `config.yaml` (56 to 61) and `state.db` (34 to 35). Rolling an
  instance back to 2.2.4 needs a copy of `/opt/data` taken before the upgrade. The PaaS backup/restore
  reader (`paas-portability` `hermes.py`) already rejects 0.23.6 data and also rejects 1.1.2 data. The
  owner approved changing it on 2027-01-02 (locally and in a sandbox first, not merged); that work is
  separate and not part of this chart.

## [2.2.4] - 2026-12-29 — Woow-built runtime image

- The chart now runs `ghcr.io/woowtech/woow-k3s-hermes-agent`, built from
  `docker/Dockerfile.hermes-agent` on the same pinned upstream
  `nousresearch/hermes-agent:v0.23.6` digest, instead of the upstream image
  directly. Hermes stays 0.23.6 (`appVersion` unchanged).
- The build applies the upstream hermes-agent 1.0.1 security fix (Dashboard) as
  its last layer (`docker/patches/`). The base files, the diff and the patched
  files are all checked against fixed SHA-256 values; any mismatch fails the
  build.
- The Dockerfile now builds for both amd64 and arm64 (`TARGETARCH`).
- New `.github/workflows/image.yml`: candidate builds push only
  `<version>-candidate.<sha7>`. A `v*` tag does not rebuild: it re-tags the
  digest that `values.yaml` pins (the tested one) as `<version>`, refuses to move
  an existing `<version>` tag to a different digest, and never pushes `latest`.
- Default image: `ghcr.io/woowtech/woow-k3s-hermes-agent:0.23.6-woow2@sha256:874abdd7…08ef98f1`
  (amd64 + arm64).
- `plugins/lock.json` records the chart image and its upstream `base_image`.
  `tests/runtime-release-contract.sh` checks the pins and that the fix step is
  fatal and last; `tests/runtime-image-contract.py` checks the patched files
  inside the image.
- Existing instances that pin their own image (for example `cindytech1`) keep
  it; select the new pin per instance only after review.

## [2.2.3] - 2026-12-28 — Agent Connect rc.6 pin

- Re-key `plugins/lock.json` hermes-paseo to `v0.1.5-rc.6` with the r5 runtime
  pair (`hono` 4.13.28, `@hono/node-server` 2.1.13; Paseo CLI 0.11.2). The commit
  is the published `v0.1.5-rc.6` pre-release tag commit (squash of plugin PR #24,
  same tree as the reviewed candidate) and the archive SHA-256 is recomputed from
  GitHub's `archive/<commit>.tar.gz`. Host files are unchanged (rc.6 `host/`
  equals rc.5), so the adapter ConfigMap name/data and the pod template render
  identically to 2.2.2.
- The pin is written once: contract tests now read commit, archive and manifest
  values from the lock. New `tests/agent-connect-pin-contract.py` (chart CI)
  fails on any repeated pin value or on the pre-merge candidate commit, and
  requires the pin to equal the commit the tag points to.
- `tests/plugin-archive-contract.py` checks the r5 manifest version and the hono
  overrides. New guide `docs/migration/2026-12-27-agent-connect-rc6.md`.
- New `tests/config-writer-contract.py` (chart CI): no postStart hook, extra or
  init container, or mounted ConfigMap script rewrites `config.yaml` or runs a
  config-saving Hermes command at boot. This is the race that lost a freshly
  enabled Dashboard plugin on the HA add-on (its provisioning rewrote the whole
  file after the Dashboard was up); this chart has no such step. The one
  reproduced live statement (eugenechen-hermes `sed` of one `hermes-cli` line)
  must stay the hook's first statement, and the toolsets-override script must
  stay unmounted. No rendered object changes.
- Version 2.2.3 is a proposal that depends on the owner's decision for 2.2.2.

## [2.2.2] - 2026-12-28 — Agent Connect rc.5 host files

- Replace `files/paseo-host/dashboard_control.py` with the canonical bytes from
  hermes-paseo `v0.1.5-rc.5` (`862c154e49e3f43efbfc339aca8b348eb0c3d09e`,
  SHA-256 `10a3e345…1a65f6221`). The other three host files are unchanged.
  rc.5 relaxes only the close direction (native Disable/Delete) for
  browser-attested same-origin requests; grant routes still need an exact Origin.
- Pin the lock to rc.5 (tag, version, commit, archive SHA-256). The runtime pair
  stays `0.11.2-r4-6ed7631fdc1b` with the same two manifest SHA-256 values.
- The adapter ConfigMap name changes (content-addressed), so an instance with
  the adapter enabled restarts once; the default stays disabled and the
  committed instance files render unchanged.
- Document that the rc.6 candidate's host files are byte-identical to rc.5 and
  that its r5 runtime pair still needs a separate review (pending).

## [2.2.1] - 2026-12-20 — optional Agent Connect rc.4 adoption

- Pin the public hermes-paseo `v0.1.5-rc.4` source at
  `1636226611225372090017deb583e4c3c9607bc8` and reviewed runtime
  `0.11.2-r4-6ed7631fdc1b`, including both manifest SHA-256 values.
- Verify all four existing host files against canonical rc.4; preserve their
  bytes, immutable ConfigMap name/data and native auth gates. Render truthful
  source/runtime annotations from the packaged lock.
- Check published archive staging and reject mismatched runtime/host provenance
  before creating a receipt. Keep optional installation/enablement explicit.
- Document prepare-before-stop and retained r3/r2 rollback without force install
  or new pairing. Hermes core/image 0.23.6 and Omnigent rc.21 remain unchanged.

## [2.2.0] - 2026-12-20 — Hermes 0.23.6 standalone runtime

- Pin the public multi-architecture `v0.23.6` image by index digest and record
  upstream commit `a6d60eda2aa6d0bf59189a79647ca8e35600a141` in the release lock.
- Align Chart appVersion and the optional custom-image build defaults.
- Seed fresh-volume gateway run intent through native
  `HERMES_GATEWAY_BOOTSTRAP_STATE=running`, preserving persisted stopped intent
  and wholesale env overrides. Document explicit adoption for saved env lists.
- Retain native shim/venv directories in the default PATH so s6 startup can
  resolve `hermes` without racing the historical postStart symlink.
- Preserve native `--run-module` execution and bootstrap PM before Dashboard
  imports in the optional host wrapper. Host modules and plugin source/runtime
  locks remain at their reviewed immutable versions.
- Add image provenance and host auth behavior checks on amd64/arm64 CI, native
  launcher regressions, and renders checking saved values, PVCs and Secrets.
- Extend both image checks through actual s6 boot: fresh chart/adapter starts,
  seed omission regression and byte-identical stopped intent across restarts.
- Document one-at-a-time upgrade rehearsal, identity/notification acceptance,
  explicit existing-image overrides, and data-compatible rollback requirements.

## [2.1.0] - 2026-11-26 — Hermes 0.22.5 reproducible standalone runtime

### Changed
- Default public runtime is now Hermes Agent `v0.22.5` pinned by OCI digest;
  the custom-image build consumes the identical immutable base.
- Chart `appVersion` now reflects the selected runtime instead of changing
  metadata without changing the image.

### Added
- Exact optional source locks for hermes-paseo `v0.1.5-rc.3` and
  hermes-omnigent `v0.1.0-rc.21`, plus a SHA-256-verifying staging command.
- Opt-in, immutable ConfigMap packaging of the four reviewed Paseo rc.3 host
  adapter files, mounted read-only at the upstream Hermes 0.22.5 s6/CLI paths.
- Upgrade guide covering values/PVC/Secret preservation, plugin non-mutation,
  rollback, and the separate chart/image publication recipe.

### Safety
- Optional plugins remain uninstalled, disabled, and unpaired by default.
- The standalone public chart does not use the private PaaS image.
- Paseo `0.17.4` is explicitly rejected as a substitute for the locked Paseo
  `0.11.2-r3-523d451cc096` runtime validated with Hermes `0.22.5`.

## [0.17.0] - 2026-07-30 — BREAKING: single-container architecture

### Removed
- **`hermes-webui` sidecar container** (`ghcr.io/nesquena/hermes-webui:latest`, port 8787) and everything wired to it:
  - `hermes-webui-svc` Service
  - `webui-oauth-patch` ConfigMap content and mount
  - `/` ingress path (kept `/api` → agent gateway)
  - NetworkPolicy `hermes-webui` podSelectors from postgres/redis rules
  - CF tunnel route for the `hermes-` (webui) hostname is deleted separately from Cloudflare dashboard — see [docs/migration/2026-07-30-webui-removal.md](docs/migration/2026-07-30-webui-removal.md)

### Removed (de-tenant)
- `instances/` directory (per-tenant overrides for prior tenants preserved in git history)
- `instances/instances.json`
- `deploy/k3s/deploy-apporo-team.sh` (tenant-specific)
- `branding/` (both `apporo/` and `woowtech/`) — the `apply_branding_*.py`
  scripts patched WebUI internals (`/app/static/index.html`,
  `/app/api/routes.py`) which are gone with the WebUI image
- `deploy/k3s/init-cloudflare-hermes.py` (WebUI-tunnel-only; replaced by dashboard-focused route creation in `deploy.sh`)
- `config/deploy-and-test.sh`, `config/post-deploy-setup.sh` (2-container assumptions)
- `tests/round6-llm-integration.sh`, `tests/round7-webui-features.sh`,
  `tests/test-instance.sh`, `tests/run-dual-instance-e2e.sh`,
  `tests/playwright/hermes-webui.spec.mjs`,
  `tests/playwright/hermes-webui-features.spec.mjs`
  (WebUI feature suites + tenant-dependent E2E)
- `scripts/strip_webui.py` (one-shot migration helper)

Repo is now a generic template. Tenants own their overrides in their own
repos or branches.

### Changed
- `deploy/k3s/manifests/06-hermes.yaml` — one container (hermes-agent), one Service (hermes-agent-svc)
- `deploy/k3s/manifests/09-ingress.yaml` — `/` path removed; `/api` retained → `hermes-agent-svc:8642`
- `deploy/k3s/manifests/10-network-policy.yaml` — `hermes-webui` podSelectors removed
- `deploy/k3s/manifests/02-configmap.yaml` — `HERMES_WEBUI_PORT` key removed
- `deploy/k3s/deploy.sh` — dropped `07-hermes-webui.yaml` from apply loop; CF tunnel route created against dashboard (`hermes-agent-svc:9119`) instead of WebUI
- `deploy/k3s/deploy-instance.sh` — dropped WEBUI_IMAGE / port / password / state-dir vars, generic `<tenant>` placeholder
- `tests/round1-infra.sh`, `round2-api.sh`, `round4-resilience.sh`, `round5-integration.sh`, `tests/lib/assert.sh`, `tests/run-all.sh` — WebUI test paths removed; agent-only paths retained
- `README.md`, `README_zh-TW.md` — Dual-GUI claim retired; Dashboard TUI is now the sole chat surface; architecture/mermaid/tables/service-URLs updated accordingly
- `docs/troubleshooting.md` — pruned 226→95 lines; dropped obsolete WebUI-specific §2/§3/§5; kept §1 (dashboard blank page) and §2 (per-tenant MCP) with tenant names genericised
- `docs/user-manual-zh-TW.md` — tenant table + login URL genericised; chapter walkthroughs retained as historical reference with "example deployment" caveat
- `docs/api-contract.md`, `CONTRIBUTING.md` — dropped WebUI + branding references
- `deploy/k3s/manifests/11-terminal.yaml` — ttyd basic-auth now reads `TTYD_PASSWORD` instead of the shared `WEBUI_PASSWORD` key

### Added
- `docs/migration/2026-07-30-webui-removal.md` — operator migration guide: what was removed, what replaces it (Dashboard TUI at :9119), why, and how to roll back

### Preserved (not touched — for rollback)
- PVC `hermes-webui-data` (name retained; same PVC is mounted by hermes-agent at `/opt/data`, so all prior WebUI sessions/branding icons/OAuth tokens remain accessible)
- `WEBUI_PASSWORD` key in `hermes-secrets` **replaced** by `TTYD_PASSWORD` for ttyd browser terminal — see migration doc for kubectl commands
- Historical CHANGELOG entries (audit trail)
- Historical tenant + WebUI files in git history (accessible via `git log --all`)

### Migration
See [docs/migration/2026-07-30-webui-removal.md](docs/migration/2026-07-30-webui-removal.md).
The Dashboard TUI on port 9119 (`https://<dashboard-host>/chat` — xterm.js REPL of `hermes chat`) replaces the WebUI chat surface entirely. It runs inside the hermes-agent container which has ffmpeg, edge-tts, rclone, playwright, and all 61 hermes CLI subcommands — versus WebUI which could only invoke `python3+pip+curl+officecli`.

### Rationale
- WebUI's gateway backend hit an upstream `dict.model_dump()` AttributeError on MiniMax tool_use responses (documented in the git history of [0.16.1]).
- WebUI image doesn't ship the CLI tools most real workflows need (documented in the [0.16.4] container-vs-tool matrix).
- Single-container reduces memory by ~200 MB and eliminates the "which chat should I use?" question.
- Dashboard TUI end-to-end verified via T1/T2 pipeline tests ([0.16.4]).

## [0.16.4] - 2026-07-30

### Added
- `tests/video-tui-t2-pipeline.sh` — reference "single-agent-invoke" pipeline
  script. After `kubectl cp` into the pod's `/opt/data/`, an agent turn as
  short as `bash /opt/data/t2_full_pipeline.sh` produces a full 2-slide narrated
  MP4. Verified: 12.4s wall time, 960×540 7.099s h264+aac 426349-byte output,
  one agent Terminal tool call, ~20k of 196k context (10%).

### Documentation
- `docs/troubleshooting.md` gains a new §5 "Which chat surface can invoke
  ffmpeg / edge-tts / rclone / playwright?" documenting the critical
  Dashboard-TUI-vs-WebUI-chat container split. Contains a full container-vs-
  tool matrix and verified T1/T2 evidence from the woow-k3s live cluster.
  Practical guidance: video-pipeline / heavy-CLI work → Dashboard TUI or
  `hermes cron`, NOT WebUI chat.
- README.md + README_zh-TW.md `Video Pipeline E2E Tests` / `影片 Pipeline
  E2E 測試` subsections both gain a short paragraph pointing readers to the
  correct chat surface + the T2 fixture, cross-linked to troubleshooting §5.

### Rationale
- WebUI chat (port 8787, hermes-webui container) has almost no video tools
  installed — the image ships `python3+pip+curl+officecli` and not much
  else. Any prompt saying "run ffmpeg" or "run edge-tts" in WebUI returns
  exit 127. This was not obvious to operators; codifying it prevents the
  "why is chat useless for video?" support cycle.
- Dashboard TUI (port 9119, hermes-agent container) IS the video-capable
  chat — verified by orchestrating full pipeline in one agent turn.

## [0.16.3] - 2026-07-30

### Added
- `tests/video-e2e-happy.sh` — full happy-path E2E test for the slide-to-video
  pipeline. Generates a 3-slide HTML + narration script inline, then walks the
  entire pipeline: edge-tts → Playwright WebM capture → ffmpeg segment build
  (audio-aligned) → concat demuxer → srt+pysubs2 subtitle round-trip →
  ffmpeg subtitle burn → ffprobe quality gates (h264+aac codec, resolution,
  size, duration). Verified 6/6 stages Pass on live cluster; produces a
  539.5 KB / 15.38s / 1280×720 MP4 in ~60-90s.
- `tests/video-e2e-edges.sh` — 10-case adversarial edge battery:
    1. edge-tts empty text (lenient behavior)
    2. 60s+ TTS (memory/latency)
    3. Special chars (emoji + CJK + URL + quotes)
    4. Playwright micro-capture (0.3s)
    5. Playwright 1920×1080 scroll-through
    6. ffmpeg concat with mismatched resolutions (auto-scale filter)
    7. srt+pysubs2 tricky chars round-trip
    8. ffmpeg burn tricky SRT
    9. rclone CLI without config (fail-soft check)
    10. 2× concurrent Playwright contexts (isolation)

  Verified 10/10 Pass on live cluster. Both scripts exit non-zero on failure —
  safe for CI/pre-push gates.

### Documentation
- README.md + README_zh-TW.md `## Testing / ## 測試` sections now include a
  "Video Pipeline E2E Tests" subsection with kubectl-based run instructions,
  suite coverage table, and reference to CHANGELOG [0.16.2] for prerequisites.

## [0.16.2] - 2026-07-30

### Added
- `patches/install_video_pipeline.sh` — idempotent installer for the
  slide-to-video Pipeline (TTS → Playwright capture → ffmpeg concat/xfade →
  SRT burn → rclone upload). Auto-runs from hermes-agent postStart if
  present at `/opt/data/install_video_pipeline.sh`. Fast path (~1s) when
  everything is already installed; cold path (~2 min) downloads:
    * `rclone` v1.74.4 into `/opt/data/bin/` (extracted via python zipfile —
      base image doesn't ship `unzip`)
    * Playwright's full Chromium 149.x (`chrome-linux64/chrome`, not the
      pre-existing `chromium_headless_shell-1228` which lacks headed
      video-record support)
    * python packages into hermes venv via `uv`: `playwright`, `edge-tts`,
      `srt`, `pysubs2`
    * `edge-tts` CLI symlink → `/usr/local/bin/edge-tts` (module was already
      at `/opt/data/lazy-packages/bin/`, just not on PATH)

  Total footprint ~430 MB — all under `/opt/data`, PVC-persisted, survives
  pod restarts.

### Notes
- Base hermes-agent image has no `pip` binary in the venv (uses `uv` for
  package management). Installer detects this and uses
  `uv pip install --python /opt/hermes/.venv/bin/python3 ...` instead.
- Playwright 149.x renamed the Chromium binary path from `chrome-linux/`
  to `chrome-linux64/`. Installer probes with a glob for future-proofing.
- rclone Google Drive setup remains a one-time human step:
    kubectl -n <ns> exec -it <pod> -c hermes-agent -- /opt/data/bin/rclone config
  Then move `~/.config/rclone/rclone.conf` to `/opt/data/rclone.conf` so it
  survives pod restarts.

## [0.16.1] - 2026-07-29

### Fixed
- **WebUI chat blocked by upstream `dict.model_dump()` AttributeError** when
  MiniMax (any variant) or other providers stream `type: "thinking"` content
  with tool_use loaded. Root cause: `HERMES_WEBUI_CHAT_BACKEND=gateway`
  routes through a hermes-gateway serialization path that assumes pydantic
  models. Template `06-hermes.yaml` now leaves this env unset (falls back to
  WebUI's default in-process runtime, per upstream WebUI docs). CLI
  invocations (`hermes -z ...`) were unaffected all along — only the
  gateway-backed WebUI path triggered it.
- **`officecli: command not found` inside hermes-webui container.** Two
  compounding bugs: (a) webui login-shell profile strips `/opt/shared-tools`
  from PATH, so the shared officecli was invisible to `bash -lc`
  invocations; (b) webui image lacks libicu, causing officecli (a .NET
  binary) to abort on startup. Template now (i) copies officecli from PVC
  into `/shared-tools` in the agent postStart, (ii) symlinks
  `/opt/shared-tools/officecli -> /usr/local/bin/officecli` in the webui
  startup script (always in PATH regardless of shell mode), and (iii) sets
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=true` on the webui container to
  bypass the ICU requirement.

### Added
- `docs/troubleshooting.md` — field notes on the four biggest deployment
  gotchas: blank dashboard, WebUI chat AttributeError, officecli PATH,
  and per-tenant MCP server config (HA / n8n endpoints, OAuth login flow
  with the persistent-stdin fifo trick).
- Agent postStart now auto-runs `/opt/data/mcp_patch.py` (from [0.16.0]) if
  present — no manual re-run needed after pod restarts. Copy the script to
  the PVC once with `kubectl cp` and future pods self-patch.

### Notes
- HA MCP endpoint pattern: `https://<host>/private_<token>` — no `/mcp` or
  `/sse` suffix (server autonegotiates protocol on the base URL).
- n8n-mcp endpoint pattern: `https://<host>/private_<token>/mcp` (HTTP
  JSON-RPC). Do NOT use `/sse` — that endpoint only accepts GET for
  streaming, and `hermes mcp add` will report `Session terminated`.

## [0.16.0] - 2026-07-29

### Fixed
- **Dashboard blank-page bug from OAuth patch**: previous `patches/mcp-oauth-all-http.sh`
  was triply-broken and caused the whole dashboard SPA to render an empty root div.
  Rewrote the script to:
  1. Target `McpPage-*.js` (the code-split chunk containing the Authenticate button)
     instead of `index-*.js` (where the code no longer lives after upstream Vite refactor).
  2. Use a name-agnostic regex `(0,[a-z]\.jsx)([a-z]` instead of hard-coded `(0,W.jsx)(G,`
     — upstream minifier now emits `b`/`g`.
  3. **Not** rename the chunk file. The previous behavior copied the bundle to
     `index-OAuthFix{timestamp}.js` and rewrote `index.html` to match, which broke
     Vite's code-splitting singletons (e.g. `usePageHeader-*.js` imports from the
     ORIGINAL filename hard-coded at build time) → dual React context instances →
     `usePageHeader must be used within a PageHeaderProvider` crash → blank dashboard.

### Added
- `patches/mcp_patch.py` — idempotent Python patch invoked by the shell wrapper (or
  from the agent postStart hook if you copy it to the PVC at `/opt/data/mcp_patch.py`).
- `deploy/k3s/manifests/12-disk-cleanup-cronjob.yaml` — nightly (03:00 UTC) prune of
  `request_dump_*.json > 7d`, `_run_journal > 30d`, `curator/*` logs, and rotated
  gateway logs (keep newest 3). Uses `podAffinity` to satisfy Longhorn's RWO
  single-node attach constraint. Recommended alongside expanding the PVC 5→20Gi
  via `kubectl patch pvc hermes-webui-data -p '{"spec":{"resources":{"requests":{"storage":"20Gi"}}}}'`.

### Notes for existing deployments
- Browser HTTP cache on `/assets/*.js` is `max-age=14400` (4h). After running the
  fixed OAuth patch, users must hard-refresh (Ctrl+Shift+R) to see the change.
- MiniMax-M2.7-highspeed triggers a hermes-agent `dict.model_dump()` AttributeError
  when tool_use is involved (WebUI + skills/MCP, or cron jobs with tools). Workaround:
  set `model.default: MiniMax-M2` in `/opt/data/config.yaml` — proven stable multi-turn
  with tool_use. The bug lives in `chat_completion_helpers.py` lines 1490/1580/3250
  and `transports/chat_completions.py:688` (calls `.model_dump()` assuming pydantic
  model, receives dict). Reproducible under M2.7-highspeed's thinking-mode responses.

## [0.15.1] - 2026-07-13

### Changed
- Restructured GitHub repo: clean layout with `deploy/`, `config/`, `docker/`, `branding/`, `tests/`
- Added bilingual README (English + Traditional Chinese) with Mermaid architecture diagrams
- Removed OpenClaw content pollution from k3s/podman branches

## [0.15.0] - 2026-07-12

### Fixed
- Model routing: added `@openai-api:*` routes for WebUI model picker compatibility
- Synced model list with WebUI picker (added gpt-5.5-pro, gpt-5.4-nano, removed gpt-5.5-mini)

### Added
- `.env` fingerprint sync patch for K3s/Podman deployments
- Playwright-based E2E test suite (10/10 pass)

## [0.14.0] - 2026-06

### Added
- Multi-instance deployment with `deploy-instance.sh`
- White-label branding system (WoowTech + Apporo templates)
- Golden config/settings templates (`golden-config.yaml`, `golden-settings.json`)
- Cloudflare Tunnel initialization script
- Instance registry (`instances.json`)

## [0.13.0] - 2026-05

### Added
- Custom Docker image with 47 CLI tools + Playwright + Chromium 148
- 7-round enterprise test suite (infrastructure, API, security, resilience, integration, LLM, WebUI)
- API contract documentation (46 verified endpoints)
- Podman compose deployment option
- 907-line Chinese user manual (25 chapters)

## [0.12.0] - 2026-04

### Added
- Initial Hermes Agent deployment on K3s Kubernetes
- Basic deploy.sh for single-instance deployment
- PostgreSQL + Redis stack

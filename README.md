<div align="center">
  <img src="branding/template-icons/favicon.svg" width="120" alt="Hermes Agent Logo" />

  <h1>WoowTech Hermes Agent</h1>
  <p><strong>Enterprise AI Assistant — K8s Deployment</strong><br/><sub>Kubernetes manifests, deploy scripts, and configuration for production deployment on K3s</sub></p>

  <p>
    <img src="https://img.shields.io/badge/Hermes_Agent-v0.19.0-blue?style=flat-square" alt="Hermes Agent v0.19.0" />
    <img src="https://img.shields.io/badge/K3s-v1.34-green?style=flat-square&logo=k3s" alt="K3s" />
    <img src="https://img.shields.io/badge/Podman-supported-orange?style=flat-square&logo=podman" alt="Podman" />
    <img src="https://img.shields.io/badge/LLM-MiniMax_M1-purple?style=flat-square" alt="LLM" />
    <img src="https://img.shields.io/badge/MCP-4_servers-teal?style=flat-square" alt="MCP" />
    <img src="https://img.shields.io/badge/Tests-7_rounds_+_Playwright-brightgreen?style=flat-square" alt="Tests" />
    <img src="https://img.shields.io/badge/License-Proprietary-red?style=flat-square" alt="License" />
  </p>

  <p>
    <a href="README.md">English</a> |
    <a href="README_zh-TW.md">繁體中文</a>
  </p>
</div>

> [!IMPORTANT]
> **This repository packages the Hermes Agent as a Helm chart for K3s / Kubernetes.**
>
> For single-node Podman deployment, see the sibling repository: [**WOOWTECH/Woow_podman_hermes**](https://github.com/WOOWTECH/Woow_podman_hermes).

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [System Components](#system-components)
- [Service URLs](#service-urls)
- [MCP Integration](#mcp-integration)
- [Browser Terminal (ttyd)](#browser-terminal-ttyd)
- [Screenshots](#screenshots)
- [Deployment](#deployment)
- [Uninstall](#uninstall)
- [Custom Docker Image](#custom-docker-image)
- [Multi-Instance Deployment](#multi-instance-deployment)
- [White-Label Branding](#white-label-branding)
- [CLI Tools Reference](#cli-tools-reference)
- [Skills Catalog](#skills-catalog)
- [API Reference](#api-reference)
- [Testing](#testing)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Changelog](#changelog)
- [Support & License](#support--license)

---

## Overview

**WoowTech Hermes Agent** is an enterprise-grade, self-hosted AI assistant platform built on [Nous Research Hermes Agent](https://github.com/NousResearch/hermes-agent). It provides a complete AI workspace with a single Dashboard TUI chat surface (xterm.js REPL of `hermes chat` inside the agent container), 47 pre-installed CLI tools, 93 AI skills, and multi-LLM support — all deployable on K3s Kubernetes with automated Cloudflare Tunnel HTTPS.

### Why WoowTech Hermes?

| Challenge | WoowTech Solution |
|-----------|-------------------|
| SaaS AI tools leak sensitive data | **Self-hosted** on your own infrastructure |
| One-size-fits-all AI assistants | **93 domain skills** including Odoo 18 ERP, ESG/WELL/LEED, finance |
| Single-model lock-in | **Multi-LLM**: MiniMax M2.7 primary + OpenAI/Claude/GLM via OpenRouter |
| No browser automation | **Playwright + Chromium 148** built into the agent container |
| Complex Kubernetes setup | **One-command deployment** with `helm install` + golden configs |
| Single-tenant only | **Multi-instance** with namespace isolation + per-tenant branding |

---

## Key Features

| Feature | Description |
|---------|-------------|
| **Dashboard + TUI Chat** | Dashboard (:9119) with 150+ settings + xterm.js REPL of `hermes chat` at `/chat` running inside the agent container |
| **47 CLI Tools** | curl, git, jq, yq, rg, fd, gcloud, gh, pandoc, ffmpeg, yt-dlp, nmap, and more |
| **93 AI Skills** | 19 categories: software-dev, creative, MLOps, Odoo ERP, research, media |
| **Multi-LLM** | MiniMax M2.7 (primary), GPT-5.x/4.x via OpenRouter, Claude, GLM |
| **Model Routing** | Gateway `model_routes` with `@openai:` and `@openai-api:` prefix support |
| **Playwright + Chromium** | Built-in browser automation for screenshots, form filling, E2E testing |
| **Persistent Memory** | SOUL.md (identity), USER.md (preferences), MEMORY.md (learned context) |
| **Kanban + Tasks** | Project boards, todo lists, cron job scheduling |
| **Insights Analytics** | Token usage, model distribution, cost tracking |
| **Gateway API** | OpenAI-compatible REST API on port 8642 |
| **White-Label Branding** | Custom logos, colors, titles per instance |
| **Cloudflare Tunnel** | Automatic HTTPS without port forwarding or certificates |

---

## Architecture

### System Architecture

```mermaid
graph TB
    subgraph Internet["Internet"]
        User["User Browser"]
    end

    subgraph CF["Cloudflare Edge"]
        Tunnel["Cloudflare Tunnel<br/>*.woowtech.io"]
    end

    subgraph Cluster["K3s Cluster"]
        subgraph Pod["Hermes Pod"]
            Agent["Hermes Agent<br/>:8642 Gateway API<br/>:9119 Dashboard + /chat TUI"]
            PG["PostgreSQL 15<br/>:5432"]
            Redis["Redis 7<br/>:6379"]
        end

        subgraph Custom["Custom Image Layers"]
            CLI["47 CLI Tools"]
            PW["Playwright + Chromium 148"]
            GC["Google Cloud SDK"]
            Content["Pandoc + XeLaTeX + CJK Fonts"]
        end
    end

    subgraph LLM["LLM Providers"]
        MM["MiniMax M2.7<br/>(Primary)"]
        OR["OpenRouter<br/>GPT-5.x / GPT-4.x<br/>Claude / GLM"]
    end

    User -->|HTTPS| Tunnel
    Tunnel -->|"name-dashboard.woowtech.io"| Agent
    Agent --> PG
    Agent --> Redis
    Agent -->|API| MM
    Agent -->|API| OR
    Agent --- CLI
    Agent --- PW
```

### Multi-Instance Architecture

```mermaid
graph TB
    subgraph CF["Cloudflare DNS (*.example.com)"]
        DNS["Wildcard DNS"]
    end

    subgraph K3s["K3s Cluster"]
        subgraph NS1["namespace: <tenant-a>-hermes"]
            I1["Tenant A Hermes"]
        end
        subgraph NS2["namespace: <tenant-b>-hermes"]
            I2["Tenant B Hermes"]
        end
        subgraph NSN["namespace: <tenant-n>-hermes"]
            IN["Tenant N Hermes"]
        end
    end

    DNS --> I1
    DNS --> I2
    DNS --> IN
```

### Request Flow

```mermaid
sequenceDiagram
    participant U as User
    participant CF as Cloudflare Tunnel
    participant DASH as Dashboard :9119 (/chat xterm TUI)
    participant GW as Agent Gateway :8642
    participant LLM as MiniMax M2.7

    U->>CF: HTTPS request
    CF->>DASH: Route to Dashboard
    U->>DASH: Login (Basic auth)
    U->>DASH: Send message in /chat TUI
    DASH->>GW: hermes chat → gateway call
    GW->>GW: _resolve_route(model)
    GW->>LLM: Model inference
    LLM-->>GW: Streamed tokens
    GW-->>DASH: SSE stream → xterm.js render
    DASH-->>U: Terminal-rendered chat message
```

### Docker Image Layers

```mermaid
graph BT
    BASE["nousresearch/hermes-agent:v1.1.2@sha256<br/>(s6-overlay, pinned public runtime, commit d8778557)"]
    L1["Layer 1: apt packages<br/>jq, fd, rsync, mosh, git-lfs, nmap, imagemagick"]
    L2["Layer 2: Binary downloads<br/>yq v4.44.6, cloudflared, gh CLI v2.73"]
    L3["Layer 3: Google Cloud SDK<br/>gcloud, gsutil, bq"]
    L4["Layer 4: Content tools<br/>pandoc, texlive-xetex, CJK fonts, emoji fonts"]
    L5["Layer 5: Playwright + Chromium 148<br/>httpie, yt-dlp"]
    L6["Layer 6: Permissions + TUI fix<br/>Dashboard TUI ownership"]
    L7["Layer 7: Git config<br/>Hermes Bot identity"]

    BASE --> L1 --> L2 --> L3 --> L4 --> L5 --> L6 --> L7
```

### K3s Resource Overview

```mermaid
graph LR
    subgraph K3s["K3s / Kubernetes (Helm chart)"]
        direction TB
        K_NS["Namespace per Instance"]
        K_DEP["Hermes Deployment + Service"]
        K_PVC["Longhorn PVC 5Gi"]
        K_CF["Cloudflare Tunnel Deployment"]
        K_ING["Ingress + NetworkPolicy"]
        K_CRON["Nightly disk-cleanup CronJob"]
        K_NS --> K_DEP --> K_PVC
        K_DEP --> K_CF
        K_DEP --> K_ING
        K_NS --> K_CRON
    end
```

> Podman single-node deployment lives in the sibling repository [WOOWTECH/Woow_podman_hermes](https://github.com/WOOWTECH/Woow_podman_hermes).

---

## System Components

| Component | Image | Port | Purpose | Chart Template |
|-----------|-------|------|---------|----------------|
| **Hermes Agent** | `ghcr.io/woowtech/woow-k3s-hermes-agent:1.1.2-woow1` (chart 2.3.0 draft, digest pending; Woow build of `nousresearch/hermes-agent:v1.1.2@sha256:9f8dd…a3d312`) | 8642 (Gateway), 9119 (Dashboard + /chat TUI) | AI engine, tool execution, Gateway API, Dashboard with xterm.js chat TUI | `templates/hermes-deployment.yaml` |
| **Browser Terminal** | `ubuntu:24.04` + ttyd 1.7.7 | 7681 | Browser-based TUI — kubectl exec into hermes-agent shell | `templates/terminal.yaml` |
| **PostgreSQL** | `postgres:15` | 5432 | Data persistence (conversations, memory, settings) | `templates/postgresql-deployment.yaml` |
| **Redis** | `redis:7-alpine` | 6379 | Cache, session state | `templates/redis-deployment.yaml` |
| **Cloudflared** | `cloudflare/cloudflared:latest` | — | Cloudflare Tunnel for HTTPS access | `templates/cloudflared.yaml` |

### Chart Layout

```
.
├── Chart.yaml                              # apiVersion v2, name: hermes
├── values.yaml                             # All defaults + per-component switches
├── .helmignore
└── templates/
    ├── namespace.yaml                      # Guarded by namespace.create
    ├── rbac.yaml                           # SA + ClusterRole + Role
    ├── configmap.yaml                      # cf-config + hermes-config + toolset overrides
    ├── secret.yaml                         # hermes-secrets + cf-secrets (stringData)
    ├── pvc.yaml                            # 3 PVCs (agent / postgres / redis)
    ├── postgresql-deployment.yaml          # postgresql.enabled
    ├── redis-deployment.yaml               # redis.enabled
    ├── hermes-deployment.yaml              # Agent Deployment + Service (Gateway + Dashboard)
    ├── cloudflared.yaml                    # cloudflared.enabled
    ├── ingress.yaml                        # cloudflare.ingress.enabled
    ├── network-policy.yaml                 # networkPolicy.enabled
    ├── terminal.yaml                       # terminal.enabled (ttyd + SA/Role/RoleBinding)
    └── disk-cleanup-cronjob.yaml           # diskCleanup.enabled (nightly)
```

---

## Service URLs

The WoowTech Hermes deployment exposes two services via Cloudflare Tunnel:

| Service | URL | Port | Purpose |
|---------|-----|------|---------|
| **Dashboard** (Admin + Chat TUI) | `https://<PREFIX>-dashboard.woowtech.io` | 9119 | Agent management (config, MCP, models, logs, system) + xterm.js `hermes chat` REPL at `/chat` |
| **Terminal** (TUI) | `https://<PREFIX>-hermes-terminal.woowtech.io` | 7681 | Browser-based bash shell into hermes-agent container |

All services are protected by authentication:
- Dashboard: Username/Password (Basic provider)
- Terminal: HTTP Basic Auth (admin / configured password)

---

## MCP Integration

Hermes supports connecting to remote [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) servers for extended tool capabilities.

### Configured MCP Servers

| Server | URL | Auth | Status |
|--------|-----|------|--------|
| Higgsfield | `https://mcp.higgsfield.ai/mcp` | OAuth 2.1 + PKCE | Authenticate via Dashboard |
| Browserless | `https://mcp.browserless.io/mcp` | Bearer Token | API key in headers |
| Cloudflare | `https://mcp.cloudflare.com/mcp` | OAuth 2.1 + PKCE | Authenticate via Dashboard |
| WoowTech Odoo | `https://woowtech-mcp-odoo.woowtech.io/...` | URL Token | Auto-connects |

### Dashboard MCP OAuth

For OAuth-based MCP servers (Higgsfield, Cloudflare), authentication is done directly from the Dashboard:

1. Go to **Dashboard → MCP** page
2. Click **🔑 Authenticate** on the server row
3. A popup opens to the OAuth provider's login page
4. After authorization, the callback returns to the Dashboard
5. Tokens are stored in `mcp-tokens/` and auto-refresh

**Requirements:**
- `HERMES_DASHBOARD_PUBLIC_URL` must be set to the Dashboard's public URL
- The callback path `/api/mcp/oauth/callback/*` must be publicly reachable

### MCP OAuth Patch

The Dashboard's React SPA shows the Authenticate button for all HTTP MCP servers via a runtime patch:

```bash
# Re-apply after pod restart
bash patches/mcp-oauth-all-http.sh [kubectl-context] [namespace]
```

This is also applied automatically via the agent container's `postStart` lifecycle hook.

---

## Browser Terminal (ttyd)

A browser-based terminal provides direct shell access into the hermes-agent container — the same environment where all 47 CLI tools, the Hermes CLI, and MCP servers run.

### Architecture

```
Browser → Cloudflare Tunnel → ttyd pod (:7681) → connect.sh → kubectl exec → hermes-agent bash
```

### Access

```
URL:  https://<PREFIX>-hermes-terminal.woowtech.io
Auth: HTTP Basic (admin / configured password)
```

### What's Available in the Terminal

- `hermes` CLI (version, config, mcp list/login, gateway, etc.)
- All 47 pre-installed CLI tools (git, jq, yq, gh, nmap, playwright, etc.)
- Python 3.13 + pip
- Direct access to `/opt/data/config.yaml` and `.hermes/` state directory
- Same PID namespace as the running Gateway and Dashboard processes

### Manifest

The terminal is deployed as a separate lightweight pod (`templates/terminal.yaml`, enabled by default via `terminal.enabled: true`):
- **Image**: `ubuntu:24.04` (ttyd + kubectl downloaded at startup)
- **Resources**: 50m CPU / 64Mi RAM (request), 200m CPU / 256Mi (limit)
- **RBAC**: Dedicated ServiceAccount with pods/get,list + pods/exec only
- Set `terminal.enabled: false` in `values.yaml` to skip.

---

## Screenshots

### Login Page
<img src="docs/screenshots/01-login.png" width="800" alt="Hermes login page with password-only authentication" />

> Password-only login — no username required. Simple and secure for team access.

### Chat Interface
<img src="docs/screenshots/02-chat-main.png" width="800" alt="Main chat interface" />

> Full-featured chat with markdown rendering, code highlighting, and streaming responses.

### AI Response
<img src="docs/screenshots/03-chat-response.png" width="800" alt="AI response with rich formatting" />

> AI responses support code blocks, tables, markdown formatting, and tool call results.

### Model Picker
<img src="docs/screenshots/04-model-picker.png" width="800" alt="Model selector dropdown with multiple LLM options" />

> Switch between MiniMax M2.7, GPT-5.x, GPT-4.x, and other models in real-time.

### Skills Catalog
<img src="docs/screenshots/05-skills-list.png" width="800" alt="93 AI skills across 19 categories" />

> 93 pre-loaded AI skills organized into 19 categories, from software development to Odoo ERP.

### Memory Management
<img src="docs/screenshots/06-memory-page.png" width="800" alt="Memory page showing SOUL.md, USER.md, MEMORY.md" />

> Persistent memory system: SOUL.md (identity), USER.md (preferences), MEMORY.md (learned context).

### Insights Analytics
<img src="docs/screenshots/07-insights.png" width="800" alt="Token usage analytics and model distribution" />

> Track token usage, model distribution, conversation metrics, and cost analysis.

### Kanban Board
<img src="docs/screenshots/08-kanban.png" width="800" alt="Kanban project board" />

> Built-in Kanban boards for project management and task tracking.

### Tasks & Cron
<img src="docs/screenshots/09-tasks.png" width="800" alt="Task scheduling and cron job management" />

> Schedule recurring tasks with cron expressions and monitor execution history.

### Dashboard (150+ Settings)
<img src="docs/screenshots/10-dashboard-config.png" width="800" alt="Dashboard with 150+ configuration settings" />

> Full control over agent behavior, LLM settings, MCP servers, toolsets, and more.

### Mobile Responsive
<img src="docs/screenshots/11-mobile-chat.png" width="300" alt="Mobile-responsive chat interface" />

> Fully responsive design works on phones and tablets.

---

## Deployment

### Prerequisites

- K3s (or any Kubernetes 1.24+) cluster with `kubectl` access
- Helm 3.x
- Longhorn storage class for the agent PVC (or override `hermes.persistence.storageClassName`)
- `local-path` (or any RWO class) for PostgreSQL and Redis
- A Cloudflare account with a Tunnel token (if you want the built-in HTTPS ingress)

### Quick Start (Helm)

One release reproduces one Hermes instance. `instance` sets the name every
object in the release gets (`hermes`, `hermes-postgresql`, ...) — several
releases can share one namespace as long as each uses a different
`instance`. Secrets are **referenced, never rendered** by default: create
them yourself first (see `examples/secrets.example.yaml`), the same way you
would for any other credential.

```bash
# 1. Get the chart — clone the repo (the tarball alternative is below the block)
git clone https://github.com/WOOWTECH/Woow_k3s_hermes.git
cd Woow_k3s_hermes

# 2. Create the Secrets this instance needs (see examples/secrets.example.yaml
#    for every key). Never commit the filled-in file.
kubectl create namespace hermes
kubectl -n hermes create secret generic hermes-secrets \
  --from-literal=API_SERVER_KEY="$(openssl rand -hex 24)" \
  --from-literal=MINIMAX_API_KEY="<your-minimax-key>" \
  --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 16)" \
  --from-literal=TTYD_PASSWORD="$(openssl rand -hex 16)"
# Only if cloudflared.enabled (the default):
kubectl -n hermes create secret generic cf-secrets \
  --from-literal=CF_API_TOKEN="<cloudflare-api-token>" \
  --from-literal=CF_TUNNEL_TOKEN="<cloudflare-tunnel-token>"

# 3. Create a values override — instance name and anything else specific
#    to this instance. Do NOT put `namespace:` in it: object placement
#    follows `-n`, and a pinned namespace would survive `-n` and write
#    somewhere you did not mean.
cat > my-values.yaml <<'EOF'
instance: hermes
EOF

# 4. Install. The domain and the dashboard password are placeholders, so
#    they must be supplied here — never committed to the values file.
helm install hermes . -n hermes -f my-values.yaml \
  --set-string placeholders.DOMAIN=hermes.example.com \
  --set-string placeholders.DASHBOARD_PASSWORD="$DASHPASS"

# 5. Watch it come up, then verify
kubectl -n hermes get pods -w
helm test hermes -n hermes
```

**... or install straight from the GitHub tarball, no clone needed.** Steps 2
and 3 are unchanged (the Secrets and the values override do not depend on
where the chart comes from); only step 4 differs — pass the tarball URL
instead of `.`:

```bash
helm install hermes \
  https://github.com/WOOWTECH/Woow_k3s_hermes/archive/refs/heads/main.tar.gz \
  -n hermes -f my-values.yaml \
  --set-string placeholders.DOMAIN=hermes.example.com \
  --set-string placeholders.DASHBOARD_PASSWORD="$DASHPASS"
```

To take over an **existing** hand-managed instance instead of creating a new
one, see the per-instance files under `deploy/woow-k3s/` and pass
`--take-ownership` to `helm upgrade --install` — see
[Multi-Instance Deployment](#multi-instance-deployment).

### Feature Toggles (`values.yaml`)

Every component ships behind an `enabled` flag so you can strip the chart down for
dev clusters or turn everything on for a full production install.

| Toggle | Default | What it renders |
|--------|---------|-----------------|
| `namespace.create` | `true` | The `Namespace` object (skipped if it equals `-n`). |
| `keepOnUninstall` | `true` | Adds `helm.sh/resource-policy: keep` to the PVCs, the chart-created Secrets and a rendered `Namespace`, so `helm uninstall` never deletes data (see [Uninstall](#uninstall)). |
| `secrets.create` | `false` | Renders `<instance>-secrets` + `cf-secrets` from values (guarded by `required()`). Off by default — Secrets are referenced, not owned by the chart. |
| `postgresql.enabled` | `true` | Postgres Deployment + Service + PVC. |
| `redis.enabled` | `true` | Redis Deployment + Service + PVC. |
| `cloudflared.enabled` | `true` | Cloudflare Tunnel Deployment (needs `cf-secrets`). Not instance-scoped — one per namespace; a second release sharing a namespace must set this `false`. |
| `cloudflare.ingress.enabled` | `true` | `<instance>-ingress` routing `<domain>/api` to the gateway. |
| `terminal.enabled` | `true` | ttyd browser terminal (SA/Role/RoleBinding + Deployment + Service), named `<instance>-terminal*`. |
| `diskCleanup.enabled` | `true` | Nightly `<instance>-disk-cleanup` CronJob that trims journals + dumps on the agent PVC. |
| `networkPolicy.enabled` | `true` | `<instance>-postgresql-policy` / `<instance>-redis-policy`, restricting DB/Redis to the agent pod. |
| `rbac.enabled` | `false` | Cluster-read + namespace-write RBAC for the agent ServiceAccount. Opt-in: none of the current live instances have this bound. |
| `hermes.service.nodePort` / `dashboardNodePort` | `null` | Only rendered when `hermes.service.type: NodePort`. |
| `tests.enabled` | `true` | The `helm test` smoke pod (TCP checks against this release's own Services). |
| `networkPolicy.allowTests` | `true` | Lets the `helm test` smoke pod through to Postgres/Redis. Without it the NetworkPolicy blocks the test and `helm test` can never pass. Set `false` on an instance whose live NetworkPolicy must stay byte-identical through a takeover. |
| `hermes.podAnnotations` / `postgresql.` / `redis.` / `cloudflared.` / `terminal.` | `{}` | Extra `spec.template.metadata.annotations`. Exists to **reproduce** what is already live: a past `kubectl rollout restart` leaves a `kubectl.kubernetes.io/restartedAt` stamp there, and because that stamp is part of the pod-template hash, dropping it on takeover would roll the Deployment. |
| `placeholdersStrict` | `true` | Fail the render if any `__NAME__` placeholder is left unsubstituted (see [Placeholders](#placeholders-credentials-that-live-inside-a-pod-template)). |

### Preview / diff before applying

```bash
helm lint . -f my-values.yaml --set-string placeholders.DOMAIN=x,placeholders.DASHBOARD_PASSWORD=x
helm template hermes . -n hermes -f my-values.yaml \
  --set-string placeholders.DOMAIN=x,placeholders.DASHBOARD_PASSWORD=x | less
helm diff upgrade hermes . -n hermes -f my-values.yaml   # if helm-diff plugin installed
```

### Hermes 1.1.2 (chart 2.3.0, draft: phase 1)

Chart 2.3.0 moves the runtime image to Hermes 1.1.2 and keeps the legacy
dashboard members use (`HERMES_DASHBOARD=1`; the 1.x Webapp is not switched on).
On the first start a cont-init script writes the 1.x defaults that would
otherwise cost model requests or update plugins on their own
(`hermes.firstStartDefaults`), only where `config.yaml` has no value. The first
1.x start migrates `config.yaml` and `state.db`; take a copy of `/opt/data`
before upgrading an instance. See [CHANGELOG](CHANGELOG.md) 2.3.0; the image
digest is still pending.

**1.x default plugins (phase 1).** Upstream 1.x installs and enables the
default catalog plugins `google`, `qqbot` and `weixin` on every home. In phase 1
they are not installed automatically (`hermes.defaultPluginsHold`, on by
default): `files/first-start/004-woow-hold-defaults`, one canonical file shared
by the three platforms (Podman image, Home Assistant add-on, this chart; sha256
`2457915961e3cbf3677bc9fbf082a7e8ecdf0dd1f7a463d890415a150a58e039`), runs from `/etc/cont-init.d` before
upstream stage2 and records them in each home's `_default_plugins_installed`.
On a new, root-owned volume `003-woow-data-owner` first hands `/opt/data` to
the hermes account, as stage2 itself does a moment later.
- A home that already uses the feature (a Gemini provider, QQ or WeChat
  credentials) is left alone, so upstream still installs the plugin and the
  member keeps it.
- Agent Connect, `hermes-mobile-app-connector` (a default since 0.23.6) and
  plugins a member installs are not affected; lazy installs stay on. To use
  one of the three, run `hermes plugins install <name>`.
- Plugins already installed are not disabled; `hermes plugins disable <name>`
  turns one off without deleting its data.
- Known gap: a profile created while the pod runs (`hermes profile create`,
  the dashboard) still gets them from upstream's post-create step.
- `--set hermes.defaultPluginsHold.enabled=false` turns it off (no mount, no
  env); it is independent of `hermes.firstStartDefaults`. See the
  [default-plugin guide](docs/migration/2027-01-02-hermes-1.1.2-default-plugins.md).

### Hermes 0.23.6 upgrade and optional plugins

Chart 2.2.4 selects the Woow build of the public upstream runtime
`nousresearch/hermes-agent:v0.23.6` (`docker/Dockerfile.hermes-agent`, built by
`.github/workflows/image.yml`) by immutable digest. That build adds the upstream
hermes-agent 1.0.1 security fix (Dashboard) with SHA-256 pinned input and output.
It does not select or reproduce the private PaaS derivative. Before upgrading an existing release,
export and review its values, then pass that file back explicitly so PVC names,
credentials references, domains, sidecars, and instance-specific settings stay
unchanged:

```bash
helm get values hermes -n hermes -o yaml > hermes-existing-values.yaml
helm diff upgrade hermes . -n hermes -f hermes-existing-values.yaml \
  --set-string placeholders.DOMAIN="$DOMAIN" \
  --set-string placeholders.DASHBOARD_PASSWORD="$DASHPASS" \
  --set-string hermes.image.repository=ghcr.io/woowtech/woow-k3s-hermes-agent \
  --set-string hermes.image.tag=0.23.6-woow2@sha256:874abdd738ee659efc0d11dffe64c574832abcaac04f3eb0b12387e708ef98f1
```

An exported image pin wins over the new default; select the new pin explicitly
only after reviewing that instance. See the migration guide for backup/restore,
rollback, and notification acceptance gates.

The default env sets `HERMES_GATEWAY_BOOTSTRAP_STATE=running`: native startup
seeds run intent only when `gateway_state.json` is absent. Persisted stopped
intent survives boot reconciliation. Saved/custom `hermes.env` lists replace
the defaults; append this entry explicitly when that instance needs fresh-volume
autostart, preserving its other entries. Keep `/opt/hermes/bin:/opt/hermes/.venv/bin`
at the front of its `PATH` so s6 can resolve the native launcher. See the
[boot-intent contract](docs/migration/2026-12-20-hermes-0.23.6.md#fresh-volume-gateway-intent).

Official Hermes Mobile uses the `hermes-mobile-app-connector` catalog default
for compatible 0.23.6 installs. Its notification and route acceptance is
separate from Smart `server_info.woowtechPush`; identify the app and verify the
resolved plugin pin. The [migration guide](docs/migration/2026-12-20-hermes-0.23.6.md#official-hermes-mobile-and-default-catalog-behavior)
covers default-install policy, existing Dashboard/Ingress ports and pending
Mobile connection/device checks. This chart does not pair or grant access.

Exact optional plugin sources are recorded in `plugins/lock.json`. Staging is
explicit and does not access a Hermes profile:

```bash
python3 scripts/stage-optional-plugins.py --list
python3 scripts/stage-optional-plugins.py \
  --plugin hermes-paseo --output /tmp/hermes-paseo-0.1.5-rc.7
python3 scripts/stage-optional-plugins.py \
  --plugin hermes-omnigent --output /tmp/hermes-omnigent-0.1.0-rc.21
```

The staged receipt says `installed: false`, `enabled: false`, and
`paired: false`. Review it and the source, then follow the plugin's own manual
install instructions. Never replace `$HERMES_HOME/plugins` wholesale; preserve
`plugin-data`, existing source folders, credentials, enabled-plugin settings,
and pairing state. Neither plugin is auto-enabled or paired by this chart.
Paseo is locked to plugin `0.1.5-rc.7` with runtime r6 (`0.11.2-r6-…`, `ws`
8.23.4); the exact commit, archive SHA-256 and manifest pair are written only in
`plugins/lock.json`. Chart 2.3.0 (draft) pins the reviewed rc.7 candidate until
the `v0.1.5-rc.7` tag exists (see the
[rc.7 pin guide](docs/migration/2027-01-01-agent-connect-rc7.md); rc.6:
[rc.6 pin guide](docs/migration/2026-12-27-agent-connect-rc6.md)). Paseo `0.17.4`
is not a compatible runtime substitute.
See the [0.23.6 migration guide](docs/migration/2026-12-20-hermes-0.23.6.md).

#### Opt-in Agent Connect host compatibility

Vanilla Hermes 0.23.6 does not include the authenticated
`/api/hermes-paseo-host` adapter required by Paseo rc.5. Enable the reviewed
four-file adapter only on an image that retains the upstream 0.23.6 paths:

```yaml
hermes:
  image:
    repository: ghcr.io/woowtech/woow-k3s-hermes-agent
    tag: "0.23.6-woow2@sha256:874abdd738ee659efc0d11dffe64c574832abcaac04f3eb0b12387e708ef98f1"
    pullPolicy: IfNotPresent
  paseoHostAdapter:
    enabled: true
    publicUrl: https://hermes.example.com
```

This renders an immutable, content-addressed ConfigMap containing all four
byte-exact canonical rc.5 host files. Its CLI wrapper preserves native 0.23.6
bootstrap and `--run-module` execution. Source/runtime provenance comes from
the packaged lock. Chart 2.2.2 changes only `dashboard_control.py` (rc.5
close-direction origin rule), so the content-addressed ConfigMap name changes
and an instance that has the adapter enabled restarts once on upgrade; the
other three files are unchanged. Kubernetes projects all four as mode `0555`; the adapter
directory and `/opt/hermes/.venv/bin/hermes` subPath are read-only. The wrapper
uses `/opt/hermes/.venv/bin/python`, `/command/s6-svstat`, and
`/run/service/dashboard`, rejects starting Dashboard as root, and registers the
route through Hermes's existing `_require_token` gate. `publicUrl` is the exact
browser-visible origin and becomes `HERMES_DASHBOARD_PUBLIC_URL`.

The default remains disabled and renders no adapter object or mount. Enabling
it does not install, update, enable, or pair the plugin. A missing/incompatible
image path fails the pod mount/start rather than silently claiming support.

The service identity owns the profile. With these defaults s6 drops Dashboard
to `HERMES_UID=1000`; before any CLI/profile operation verify the effective UID
matches `/opt/data` ownership. Do not run plugin installation as root.

For an existing daemon, **prepare before stop**: stage the reviewed rc.5 source
outside the active plugin directory, then run `node bin/control.mjs prepare`
with `{}` on stdin under the same service UID and exact `HERMES_HOME`/profile.
Require exit 0 and JSON `installed === true` while the old daemon keeps running.
Only then stop the old daemon with the reviewed control flow, update the owned
plugin checkout to the exact rc.5 commit, start it and verify existing identity.
If preparation or ownership verification fails, leave the old service in place;
do not force reinstall or overlay staged files onto an active plugin.

Retain runtime r3 (`0.11.2-r3-523d451cc096`) and r2, their receipts and the prior
plugin source for rollback. Budget r4, temporary npm cache and retained rollback
data before preparing; do not delete r3/r2 to make space. rc.4 and rc.5 share
runtime r4, so rolling back to rc.4 is a source-only step (stop r4 with rc.5,
restore the rc.4 checkout, start the same r4). Rolling back to rc.3 stops r4
using rc.5 before restoring rc.3/r3. Pairing, target, accounts, model settings and
history stay with the existing profile; do not pair again as an upgrade step.
For a new install, use the authenticated native plugin flow only after reviewing
the pinned source and scanner result; enablement remains explicit. See the
[Chart 2.2.3 rc.6 pin guide](docs/migration/2026-12-27-agent-connect-rc6.md)
for the r5 runtime pair, prepare-before-stop and rollback from rc.6, the
[Chart 2.2.2 rc.5 host adoption guide](docs/migration/2026-12-27-agent-connect-rc5.md)
for the host-file hashes, and the
[Chart 2.2.1 rc.4 adoption guide](docs/migration/2026-12-20-agent-connect-rc4.md)
for preparation gates and rollback boundaries.

The committed `cindytech-cindytech1.yaml` deliberately pins the older private
`hermes-agent-custom:aorus-20260727` image to reproduce that existing customer
pod. It therefore does **not** inherit the new public default and must not enable
the adapter until an operator explicitly reviews and applies the image override
above. The other committed instance files do not override the agent image and
inherit the new default, but the adapter still remains disabled unless selected.

### Golden Configuration (`config/golden-config.yaml`)

The golden config is the central configuration file for the Hermes Agent (630+ lines). Key sections:

| Section | Settings | Description |
|---------|----------|-------------|
| `platforms.api_server` | 28 model routes, CORS, API key | Gateway API configuration |
| `llm` | model, provider, temperature, max_tokens | LLM inference settings |
| `mcp.servers` | Playwright, filesystem, fetch | MCP server configuration |
| `agent` | approval_mode, tools, skills | Agent behavior settings |
| `dashboard` | auth, TUI, themes, plugins | Dashboard configuration |

### Model Routing

The Gateway routes model aliases to LLM providers via `model_routes`:

```yaml
model_routes:
  "@openai:gpt-5.4-mini":
    model: openai/gpt-5.4-mini
    base_url: https://openrouter.ai/api/v1
    api_key: __OPENROUTER_API_KEY__
  "@openai-api:gpt-5.4-mini":   # OpenAI-compatible client format
    model: openai/gpt-5.4-mini
    base_url: https://openrouter.ai/api/v1
    api_key: __OPENROUTER_API_KEY__
```

**Supported models** (11 models x 2 prefixes = 22 routes):
gpt-5.5, gpt-5.5-pro, gpt-5.4, gpt-5.4-mini, gpt-5.4-nano, gpt-5-mini, gpt-5.3-codex, gpt-5.2-codex, gpt-4.1, gpt-4o, gpt-4o-mini

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `MINIMAX_API_KEY` | Yes | MiniMax M2.7 API key |
| `OPENROUTER_API_KEY` | Yes | OpenRouter API key for GPT/Claude models |
| `API_SERVER_KEY` | Yes | Gateway API authentication key |
| `DASHBOARD_PASSWORD` | Yes | Dashboard Basic-auth password |
| `CLOUDFLARE_TUNNEL_TOKEN` | K3s only | Cloudflare Tunnel token |
| `POSTGRES_PASSWORD` | Yes | PostgreSQL password |

---

## Uninstall

```bash
helm uninstall hermes -n hermes
```

That removes only the stateless objects this release owns: the agent /
PostgreSQL / Redis / terminal / cloudflared Deployments, their Services, the
ConfigMaps, the `<instance>-disk-cleanup` CronJob, the NetworkPolicies, the
Ingress and the terminal's ServiceAccount / Role / RoleBinding.

**Data is kept.** With `keepOnUninstall: true` (the default) the chart stamps
`helm.sh/resource-policy: keep` on everything that holds state, and Helm then
refuses to delete it:

- the three PVCs — `<instance>-data` (agent), `<instance>-postgresql-pvc`,
  `<instance>-redis-pvc`;
- every Secret the chart created itself (only with `secrets.create: true`:
  `<instance>-secrets`, `cf-secrets`). With the default
  `secrets.create: false` the Secrets are not part of the release at all, so
  an uninstall cannot touch them either way;
- a `Namespace` the chart rendered. A namespace equal to `-n` is never
  rendered, so the release namespace can never be deleted by an uninstall.

Check it on a live release before you rely on it:

```bash
kubectl -n hermes get pvc \
  -o custom-columns='NAME:.metadata.name,KEEP:.metadata.annotations.helm\.sh/resource-policy'
```

Re-installing with the same `instance` re-attaches those PVCs, so the agent
workspace, the database and the Redis AOF come back as they were.

To delete the data too, do it explicitly — nothing in this chart will do it
for you:

```bash
kubectl -n hermes delete pvc hermes-data hermes-postgresql-pvc hermes-redis-pvc
# Longhorn's "longhorn" class is Retain: the PVs stay Released until you delete them as well.
```

`keepOnUninstall: false` drops the annotation everywhere. Only do that for a
throwaway test release you want to disappear completely.

---

## Custom Docker Image

The custom Dockerfile (`docker/Dockerfile.hermes-agent`) extends the base image with 7 layers:

```bash
# Build custom image from the same pinned public base as the chart
./docker/build-image.sh

# Push to registry
docker tag docker.io/woowtech/hermes-agent-custom:0.23.6-woow1 <registry>/hermes-agent-custom:0.23.6-woow1
docker push <registry>/hermes-agent-custom:0.23.6-woow1
```

### What's Added vs Base Image

| Layer | Packages | Size Impact |
|-------|----------|-------------|
| Core apt | jq, fd, rsync, mosh, git-lfs, imagemagick, nmap, dnsutils | ~50MB |
| Binaries | yq v4.44.6, cloudflared, gh CLI v2.73 | ~80MB |
| Google Cloud | gcloud, gsutil, bq | ~200MB |
| Content | pandoc, texlive-xetex, CJK fonts, emoji fonts | ~300MB |
| Playwright | Chromium 148, httpie, yt-dlp | ~400MB |
| Cleanup | Permission fixes, TUI ownership | ~0MB |
| Git config | Hermes Bot identity | ~0MB |

---

## Multi-Instance Deployment

**One Helm release == one Hermes instance.** Object names (`<instance>`,
`<instance>-postgresql`, `<instance>-postgresql-svc`, ...) are derived from
the `instance` value, not the release name or the namespace — so several
releases can share one namespace, each with its own `instance`, without
colliding. (The one namespace-wide exception is `cloudflared`/`cf-secrets`:
a namespace has at most one Cloudflare Tunnel regardless of how many Hermes
instances live in it — a second instance in the same namespace must set
`cloudflared.enabled: false`.)

### Deploy a brand-new instance

```bash
helm install hermes-tenant-a . -n tenant-a-hermes --create-namespace \
  --set instance=hermes -f tenant-a-values.yaml

helm install hermes-tenant-b . -n tenant-a-hermes \
  --set instance=tenant-b -f tenant-b-values.yaml   # shares tenant-a-hermes's namespace
```

Each values file sets its own `instance`, `namespace.name`, `cloudflare.domain`,
and (for a second instance in a shared namespace) `cloudflared.enabled: false`.

### Take over an existing hand-managed instance

`deploy/woow-k3s/<namespace>-<instance>.yaml` restates the values needed to
reproduce one of this repo's own live instances exactly (no secrets — those
already exist as Secrets in the cluster):

| File | Namespace | Instance | Notes |
|------|-----------|----------|-------|
| `deploy/woow-k3s/hermes-hermes.yaml` | `hermes` | `hermes` | Full stack: postgres, redis, cloudflared, terminal, disk-cleanup, ingress. |
| `deploy/woow-k3s/eugenechen-hermes-hermes.yaml` | `eugenechen-hermes` | `hermes` | Disabled (`replicaCount: 0`) legacy two-container agent+webui pod. |
| `deploy/woow-k3s/cindytech-cindytech1.yaml` | `cindytech` | `cindytech1` | Shares a namespace with an unrelated Odoo/n8n stack; `cloudflared` stays off — that tunnel belongs to Odoo. |

```bash
helm upgrade --install hermes . -n hermes \
  -f deploy/woow-k3s/hermes-hermes.yaml --take-ownership \
  --set-string placeholders.DASHBOARD_PASSWORD="$DASHPASS"
```

Rendering a `deploy/woow-k3s/*.yaml` file reproduces its live object graph
field-for-field (verify with `scripts/check-drift.sh`), so `--take-ownership`
adopts the existing objects without restarting anything.

That includes anything a past `kubectl rollout restart` left behind: the
stamp it writes to `spec.template.metadata.annotations` is part of the
pod-template hash, so an instance file has to replay it verbatim
(`<component>.podAnnotations`) or the takeover rolls that Deployment. Three
of the live Deployments carry such a stamp and their instance files set it.

### Placeholders: credentials that live inside a pod template

A few live objects carry a credential as a **plain value inside the pod
template** rather than a Secret reference — a dashboard basic-auth password,
the legacy webui password, a Postgres password set as a literal env var, a
Cloudflare tunnel token passed as a `--token` CLI arg. Two rules collide
there: such a value must never be committed, *and* a takeover has to render
the pod template byte-identical or every pod restarts.

So the committed values carry `__NAME__` tokens and the real values are
supplied at apply time — piped in, never written to a file:

```bash
--set-string placeholders.DASHBOARD_PASSWORD="$DASHPASS"
```

| Placeholder | Used by |
|-------------|---------|
| `DOMAIN` | `hermes.config.HERMES_DOMAIN` / `HERMES_BASE_URL` and the Ingress host, in the chart defaults |
| `DASHBOARD_PASSWORD` | `hermes.dashboardAuth.password` (all instances with the dashboard enabled) |
| `WEBUI_PASSWORD` | the legacy `hermes-webui` sidecar (`eugenechen-hermes`, `cindytech1`) |
| `POSTGRES_PASSWORD` | `eugenechen-hermes`, whose Postgres password is a plain env var |
| `MINIMAX_API_KEY` | `eugenechen-hermes`, whose webui sidecar bakes the key into its `args` |
| `CF_TUNNEL_TOKEN` | `eugenechen-hermes`, whose tunnel takes the token as a CLI arg |

`placeholdersStrict` (default `true`) fails the render if any `__NAME__` is
left unsubstituted, so a takeover can never silently ship the literal token
as somebody's password — which would also change the pod template and
restart the pod. Each instance file's header lists exactly which placeholders
it needs.

`__INSTANCE__` is implicit and always substituted with `instance`, which is
how the chart defaults name this release's own objects
(`__INSTANCE__-secrets`, `__INSTANCE__-config`, `__INSTANCE__-postgresql-svc`)
instead of hardcoding one instance's names.

---

## CLI Tools Reference

The custom Docker image includes **47 CLI tools** across 6 categories:

| Category | Count | Tools |
|----------|-------|-------|
| **Networking** | 15 | curl, http, lynx, ssh, scp, sftp, ssh-keygen, rsync, mosh, dig, nslookup, ping, traceroute, nmap, nc |
| **Development** | 13 | git, git-lfs, jq, yq, rg, fd, python3, pip, uv, uvx, node, npm, npx |
| **Cloud & DevOps** | 7 | gcloud, gsutil, bq, gh, cloudflared, helm*, argocd* |
| **Database** | 1 | redis-cli |
| **Content & Media** | 5 | pandoc, xelatex, convert (ImageMagick), ffmpeg, yt-dlp |
| **Browser Automation** | 2 | playwright (Python 1.60), chromium (148) |

> *helm and argocd removed from custom image to save space (no targets inside container).

---

## Skills Catalog

**93 AI skills** across **19 categories**:

| Category | Count | Example Skills |
|----------|-------|---------------|
| software-development | 12 | TDD, systematic-debugging, writing-plans, code-review |
| creative | 20 | p5js, manim-video, sketch, pixel-art, design |
| mlops | 9 | huggingface-hub, vllm, weights-and-biases |
| productivity | 9 | notion, google-workspace, airtable, linear |
| odoo-18-erp | 8 | odoo-sales-crm, odoo-accounting, odoo-inventory-mrp |
| github | 6 | github-pr-workflow, github-code-review |
| research | 5 | arxiv, research-paper-writing, polymarket |
| media | 5 | spotify, youtube-content, gif-search |
| autonomous-ai-agents | 5 | claude-code, codex, hermes-agent |
| Other (10 categories) | 14 | apple-notes, openhue, native-mcp, and more |

---

## API Reference

Hermes exposes **28 verified API endpoints** on the Dashboard service:

### Dashboard API (port 9119) — 28 endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/status` | GET | Gateway state and health |
| `/api/config` | GET | 150+ config fields |
| `/api/sessions` | GET | Active sessions list |
| `/api/skills` | GET | Skill catalog |
| `/api/cron/jobs` | GET | Scheduled tasks |
| `/api/memory` | GET | Memory data (SOUL/USER/MEMORY) |
| `/api/model/info` | GET | Current model details |
| `/api/model/options` | GET | Available models |
| `/api/analytics/usage` | GET | Token usage stats |
| `/api/logs` | GET | Agent logs |

Full API documentation: [docs/api-contract.md](docs/api-contract.md)

---

## Testing

### 7-Round Enterprise Test Suite

```bash
cd tests
bash run-all.sh
```

| Round | Focus | Tests |
|-------|-------|-------|
| Round 1 | Infrastructure | Pod health, PVC, DNS, port connectivity |
| Round 2 | API | All 28 dashboard endpoints validated |
| Round 3 | Security | Auth, CORS, rate limiting, secret redaction |
| Round 4 | Resilience | Pod restart, PVC persistence, crash recovery |
| Round 5 | Integration | Dashboard TUI ↔ Gateway ↔ LLM end-to-end |
| Round 6 | LLM Integration | Model routing, response quality, streaming |
| Round 7 | Dashboard Features | Chat TUI, skills, memory, kanban, insights |

### Playwright E2E Tests

```bash
cd tests/playwright
npx playwright test
```

Tests cover: login flow, chat message send/receive, model picker, skills page, memory page.

### Video Pipeline E2E Tests

Two adversarial tests for the slide-to-video pipeline (introduced in [0.16.2]).
Both scripts run entirely inside the hermes-agent pod, generate assets inline,
and exit non-zero on any failure — safe for CI.

```bash
# Run inside the hermes-agent pod (deps must be installed — see 0.16.2 changelog)
kubectl -n hermes cp tests/video-e2e-happy.sh <pod>:/tmp/vhap.sh -c hermes-agent
kubectl -n hermes cp tests/video-e2e-edges.sh <pod>:/tmp/vedg.sh -c hermes-agent
kubectl -n hermes exec <pod> -c hermes-agent -- bash /tmp/vhap.sh
kubectl -n hermes exec <pod> -c hermes-agent -- bash /tmp/vedg.sh
```

| Suite | What it covers | Duration |
|-------|----------------|----------|
| **video-e2e-happy.sh** | Full happy-path: 3-slide HTML → edge-tts EN×2 narration → Playwright headless WebM capture (1280×720) → ffmpeg segment build with audio alignment → concat demuxer → srt+pysubs2 subtitle round-trip → ffmpeg burn subtitles → ffprobe quality gates (h264+aac, resolution, size, duration) | ~60-90s |
| **video-e2e-edges.sh** | 10 adversarial edge cases: empty TTS input, 60s+ narration, emoji/CJK/URL/quotes, 0.3s micro-capture, 1920×1080 scroll-through, mixed-resolution concat, tricky-char SRT round-trip, subtitle burn with special chars, rclone dry-run without config, 2× concurrent Playwright contexts | ~90-120s |

Both were verified on the woow-k3s live cluster: 6/6 happy stages + 10/10 edges = **16/16 pass** (see [CHANGELOG.md](CHANGELOG.md) [0.16.2]).

**Where the pipeline runs.** Everything runs inside the **hermes-agent** container via the **Dashboard TUI on port 9119** (`https://<dashboard-host>/chat` — xterm.js REPL of `hermes chat`). That container has ffmpeg / edge-tts / rclone / playwright pre-installed via the Dockerfile + the video-pipeline installer. `tests/video-tui-t2-pipeline.sh` is the reference "one-line-invoke" fixture (agent runs `bash /opt/data/t2_full_pipeline.sh` after `kubectl cp`). See [docs/migration/2026-07-30-webui-removal.md](docs/migration/2026-07-30-webui-removal.md) for context on why there is only one chat surface now.

Full test documentation:
- [tests/PRD-hermes-enterprise-test.md](tests/PRD-hermes-enterprise-test.md) — Test requirements
- [tests/TEST-REPORT-enterprise.md](tests/TEST-REPORT-enterprise.md) — Test results

---

## Security

| Measure | Implementation |
|---------|---------------|
| **Encryption** | All traffic via Cloudflare Tunnel (TLS 1.3) |
| **Authentication** | Password-only login (simple shared access) |
| **Network Isolation** | K8s NetworkPolicy restricts pod-to-pod traffic |
| **RBAC** | K8s ServiceAccount with minimal permissions |
| **Secret Management** | K8s Secrets for API keys (not in ConfigMap) |
| **API Key Redaction** | Dashboard `/api/env` redacts sensitive values |
| **Approval Mode** | `manual` (requires confirmation) or `yolo` (automated) |
| **Tool Restrictions** | `tirith_enabled: false` for operational flexibility |

---

## Troubleshooting

| Issue | Cause | Solution |
|-------|-------|----------|
| Dashboard TUI blank | Permission mismatch | Dockerfile Layer 7 fixes this; rebuild custom image |
| Dashboard renders blank page after load | Vite entry-chunk rename | See `docs/troubleshooting.md §1` — patched by `patches/mcp_patch.py` (in-place edit, not rename) |
| Model returns MiniMax instead of GPT | Missing `@openai-api:` route | Run `config/fix-model-routes.py` to add routes |
| Cloudflare Tunnel offline | Token expired or tunnel deleted | Rotate `CF_TUNNEL_TOKEN` in your values file and `helm upgrade` |
| PVC full (5Gi) | Old conversations accumulate | Archive/delete old sessions via Dashboard Settings |
| Playwright fails | Chromium not installed | Ensure custom Docker image is used (not base image) |
| `.env` not syncing after update | Fingerprint mismatch | Run `config/apply-env-fingerprint-patch.py` |

---

## Changelog

### v0.15 (2026-07)
- Model routing fix: added `@openai-api:*` routes for OpenAI-compatible client picker
- Synced model list (added gpt-5.5-pro, gpt-5.4-nano)
- .env fingerprint sync patch for K3s/Podman
- Playwright-based E2E test suite (10/10 pass)

### v0.14 (2026-06)
- Multi-instance deployment via per-namespace `helm install`
- White-label branding system (WoowTech + Apporo)
- Golden config/settings templates

### v0.13 (2026-05)
- Custom Docker image with 47 CLI tools + Playwright
- 7-round enterprise test suite
- API contract documentation (46 endpoints)
- Podman compose deployment option

---

## Support & License

**Maintained by**: WOOW Tech (沃科技)

- GitHub Issues: [WOOWTECH/Woow_k3s_hermes/issues](https://github.com/WOOWTECH/Woow_k3s_hermes/issues)
- Upstream: [Nous Research Hermes Agent](https://github.com/NousResearch/hermes-agent)

**License**: Proprietary — WOOW Tech deployment and customization layer. Upstream components retain their respective licenses.

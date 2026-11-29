# mastodon-SRE

![Mastodon SRE on Kubernetes](first-kubernetes-cluster.png)

A monitoring-first Kubernetes SRE platform running **Mastodon**, built with **Argo CD GitOps**, **Bitnami Sealed Secrets**, **Mimir / Loki / Tempo / Alloy / Grafana HA**, **Falco & Trivy**, and a read-only **Hermes AI SRE** assistant via MCP.

Read the full story behind this project on my blog: **[First Kubernetes Cluster — Architecture, Monitoring & Lessons Learned](https://abdullahsameh.tech/blog/first-kubernetes-cluster)**

---

## Getting Started (`main` vs `template` Branch)

This repository has two branches:

| Branch | Purpose |
|---|---|
| `main` | My live cluster branch (contains my encrypted `SealedSecret` manifests and personal domain/endpoint config) |
| `template` | Clean forkable starter branch — **all secrets deleted** and all personal values replaced with `REPLACE_ME` |

**If you want to deploy this stack yourself:**
1. Fork or clone the **`template`** branch (set `template` as your `main` branch on GitHub, or run `git clone -b template --single-branch https://github.com/Passw0rd404/mastodon-SRE.git`).
2. Follow **[SETUP.md](./SETUP.md)** step by step to replace every `REPLACE_ME` placeholder and seal your own secrets.
3. Note on `ci/` directories: `charts/**/ci/` folders do **not** exist in Git because `.gitignore` ignores `**/ci/*` to protect plaintext secrets. You create them locally from the tracked `secrets-example/*.example.yaml` templates, then run `task sealed:seal` to encrypt them into `secrets/`.

---

## Documentation Map

| Document | What You Will Find Inside |
|---|---|
| **[SETUP.md](./SETUP.md)** | Step-by-step guide to fork `template`, replace `REPLACE_ME` values, create local `ci/` secrets from `secrets-example/`, seal them, and bootstrap |
| **[docs/architecture.md](./docs/architecture.md)** | End-to-end ASCII request flow (`cloudflared` -> `traefik` -> Mastodon / Grafana / Hermes) and namespace/workload map |
| **[docs/gitops-and-secrets.md](./docs/gitops-and-secrets.md)** | Argo CD App-of-Apps sync waves (`-1` to `5`), how local `ci/` -> `secrets/` sealing works, and `Taskfile.yml` reference |
| **[docs/observability-and-alerting.md](./docs/observability-and-alerting.md)** | Mimir, Loki, Tempo, Alloy, Blackbox, 54 dashboards, and 38 generated alert rules (`values-alerting.yaml`) |
| **[docs/security-and-ai.md](./docs/security-and-ai.md)** | Falco, Trivy, read-only Hermes + `grafana-mcp` / `kubernetes-mcp` boundaries, and production hardening gaps |
| **[docs/operations.md](./docs/operations.md)** | Day-2 workflows and full reference for every helper script in `scripts/` |

---

## Repository Structure

~~~text
.
├── charts/
│   ├── argocd/          # Root App-of-Apps (root.yaml), 30 apps/, namespaces/, health checks
│   ├── ai/              # Hermes Agent values, grafana-mcp & kubernetes-mcp, secrets-example/, secrets/
│   ├── cloudflared/     # Cloudflare Tunnel deployment & credentials
│   ├── cnpg/            # CloudNativePG Postgres cluster, PgBouncer RW/RO poolers, Grafana DB
│   ├── eck/             # ECK Elasticsearch cluster & exporter user
│   ├── mastodon/        # Mastodon web, Sidekiq, streaming & app secrets
│   ├── monitoring/      # Mimir, Loki, Tempo, Grafana (+ alerting), Alloy, Blackbox, Exporters, PodMonitors
│   ├── operators/       # CNPG & ECK operator Helm values
│   ├── redis-ha/        # Split Valkey/Redis HA clusters (queue noeviction vs cache allkeys-lru)
│   ├── sealed-secrets/  # Sealed Secrets controller config & public certificate
│   ├── security/        # Falco (modern_ebpf) & Trivy Operator
│   └── traefik/         # Internal ClusterIP Traefik ingress with JSON logs & OTLP tracing
├── dashboards/          # 54 Grafana dashboards across 7 folders (application..security)
├── docs/                # Full architecture, GitOps, observability, security, and ops docs
├── scripts/             # Alert generator, dashboard helpers, R2 check, token & DB metric scripts
├── SETUP.md             # Deployment & customization guide (start from the template branch)
└── Taskfile.yml         # Explicit-CTX bootstrap, sealing, Argo CD & Mastodon admin tasks
~~~

---

## Quick Start (`Taskfile.yml`)

| Task | Purpose |
|---|---|
| `task sealed:keygen` | Generate your clusters Sealed Secrets keypair (first time only) |
| `task sealed:seal IN=<ci-file>` | Encrypt a local git-ignored `ci/` Secret into `secrets/` |
| `task bootstrap CTX=<ctx>` | Install Argo CD, apply sealing key, and launch `root.yaml` |
| `task argocd:password CTX=<ctx>` / `task argocd:ui CTX=<ctx>` | Get initial Argo CD password and port-forward UI to `localhost:8080` |
| `task mastodon:create-admin CTX=<ctx> EMAIL=<email>` | Create and approve the initial Mastodon Owner user |

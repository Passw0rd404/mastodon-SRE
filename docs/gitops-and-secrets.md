# GitOps, Sync Waves & Secrets

## Bootstrap & Sync-Wave Flow

Argo CD deploys `charts/argocd/root.yaml`, which discovers 30 child Applications in `charts/argocd/apps/` ordered by `argocd.argoproj.io/sync-wave`:

~~~text
  Local ci/ secrets --(kubeseal + sealed-secrets.crt)--> charts/**/secrets/*.yaml (Git)
                                                                |
  task bootstrap CTX=<ctx>                                      v
    1. Install Argo CD (v3.6.2)                        [ Argo CD root.yaml ]
    2. Apply .secrets/sealed-secrets-key.yaml                   |
    3. Apply root.yaml -----------------------------------------+
         |
         +--> Wave -1: namespaces
         +--> Wave  0: sealed-secrets, prometheus-operator-crds
         +--> Wave  1: cnpg-operator, eck-operator
         +--> Wave  2: secrets (SealedSecrets decrypted into K8s Secrets)
         +--> Wave  3: cloudflared, traefik, mastodon-postgresql, redis-ha, redis-cache, eck
         +--> Wave  4: mastodon (db-migrate -> web, sidekiq, streaming)
         +--> Wave  5: mimir, loki, tempo, grafana, alloy, exporters, monitors, falco, trivy, ai-mcp, hermes
~~~

## Argo CD Application Inventory

| Wave | Applications | Namespace(s) |
|---|---|---|
| `-1` | `namespaces` | `argocd` |
| `0` | `sealed-secrets`, `prometheus-operator-crds` | `kube-system`, `monitoring` |
| `1` | `cnpg-operator`, `eck-operator` | `cnpg-system`, `elastic-system` |
| `2` | `secrets` (all `*/secrets/*.yaml` and `*.yml`) | `argocd` -> target namespaces |
| `3` | `cloudflared`, `traefik`, `mastodon-postgresql`, `mastodon-redis-ha`, `mastodon-redis-cache`, `mastodon-eck` | `cloudflared`, `traefik-system`, `mastodon` |
| `4` | `mastodon` | `mastodon` |
| `5` | `mimir`, `loki`, `tempo`, `grafana`, `alloy-metrics`, `alloy-logs`, `blackbox-exporter`, `kube-state-metrics`, `node-exporter`, `elasticsearch-exporter`, `sentinel-exporter-app`, `sentinel-exporter-cache`, `monitors`, `falco`, `trivy-operator`, `hermes`, `ai-mcp` | `monitoring`, `falco`, `trivy-system`, `ai` |

## Branch Strategy

| Branch | Purpose | Secrets & Domains |
|---|---|---|
| `main` | Live cluster branch | Contains cluster-specific SealedSecrets & domain config |
| `template` | Clean forkable starter branch | All SealedSecrets & `.crt` removed; personal values replaced with `REPLACE_ME` |

## `Taskfile.yml` Commands

All cluster tasks require `CTX=<kubectl-context>` (enforced by `guard` so your active shell context is never used accidentally).

| Command | Purpose | When to Use |
|---|---|---|
| `task bootstrap CTX=<ctx>` | Runs `argocd:install`, `sealed:key`, and `argocd:root` | First-time cluster bootstrap |
| `task argocd:install CTX=<ctx>` | Installs Argo CD `v3.6.2` and custom health checks | Standalone Argo CD install/upgrade |
| `task argocd:root CTX=<ctx>` | Applies `charts/argocd/root.yaml` | Re-applying App-of-Apps root |
| `task argocd:ui CTX=<ctx>` | Port-forwards Argo CD UI to `https://localhost:8080` | Inspecting/syncing apps in browser |
| `task argocd:password CTX=<ctx>` | Prints initial Argo CD `admin` password | First Argo CD UI login |
| `task sealed:keygen` | Generates 4096-bit RSA keypair in `.secrets/` + `sealed-secrets.crt` | Once on initial fork setup |
| `task sealed:key CTX=<ctx> [KEY=path]` | Applies sealing private key to `kube-system` | Cluster rebuild / key restore |
| `task sealed:seal IN=<ci-file>` | Encrypts a `ci/` secret into `secrets/` | Creating or rotating any secret |
| `task mastodon:create-admin CTX=<ctx> EMAIL=<email>` | Creates and approves Mastodon `admin` Owner account | Once after first Mastodon deploy |

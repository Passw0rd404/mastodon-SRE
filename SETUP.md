# Setup Guide

Deploy this stack on your own cluster using Argo CD and Bitnami Sealed Secrets.

## 1. Prerequisites
Install `kubectl`, `helm`, `kubeseal`, `task`, `openssl`, `python3` (`pyyaml`), `jq`, `yq`.
You need: a Kubernetes cluster (3+ nodes), a fork of the `template` branch as `main`, Cloudflare (Tunnel + DNS), S3/R2 buckets (`mastodon`, `sre-mimir`, `sre-loki`, `sre-tempo`, Postgres backup), and an LLM API endpoint for Hermes.

## 2. Replace Placeholders
Find every placeholder: `grep -rn "REPLACE_ME" charts/`
- **GitHub repo (`REPLACE_ME_GITHUB_USER`)**: `charts/argocd/root.yaml` and `charts/argocd/apps/*.yaml`
- **Domain & email (`REPLACE_ME.example.com`, `REPLACE_ME_EMAIL@example.com`)**: `charts/cloudflared/values.yaml`, `charts/mastodon/values.yaml`, `charts/monitoring/grafana/values.yaml`, `charts/monitoring/blackbox-exporter/values.yaml`, `charts/ai/values.yaml`
- **R2 / S3 (`REPLACE_ME_R2_ACCOUNT_ID`, `REPLACE_ME_BACKUP_BUCKET`)**: `charts/cnpg/values.yaml`, `charts/mastodon/values.yaml`, `charts/monitoring/mimir/values.yaml`, `charts/monitoring/loki/values.yaml`, `charts/monitoring/tempo/values.yaml` (verify with `scripts/check-r2.sh`)
- **AI endpoint (`REPLACE_ME_OPENAI_ENDPOINT`)**: `charts/ai/values.yaml` (`config.model`)

## 3. Generate Sealing Key & Seal Secrets
1. Generate keypair once: `task sealed:keygen` (private key in `.secrets/` is gitignored — never commit; commit `charts/sealed-secrets/sealed-secrets.crt`).
2. Copy every `charts/**/secrets-example/*.example.yaml` into the sibling `ci/` folder (gitignored), replace `CHANGE_ME`, and run: `task sealed:seal IN=charts/<area>/ci/<file>.yaml`
3. Use a placeholder for `charts/ai/ci/grafana-mcp-secret.yaml` initially, then replace it in Step 5.
4. Commit and push all edited files, `charts/sealed-secrets/sealed-secrets.crt`, and `charts/**/secrets/`.

## 4. Bootstrap Cluster (`Taskfile.yml`)
- `task bootstrap CTX=<kubectl-context>`
- `task argocd:password CTX=<kubectl-context>`
- `task argocd:ui CTX=<kubectl-context>`

## 5. Post-Deploy
1. Grant CNPG business metrics access (after DB migrations): `scripts/cnpg-grant-metrics.sh mastodon`
2. Create Mastodon Owner user: `task mastodon:create-admin CTX=<kubectl-context> EMAIL=you@example.com`
3. Mint & seal Grafana Viewer token for `grafana-mcp` (port-forward `svc/grafana 13001:80`): `GRAFANA_URL=http://localhost:13001 GRAFANA_ADMIN_USER=... GRAFANA_ADMIN_PASSWORD=... MCP_GRAFANA_SERVER_TOKEN=... bash scripts/grafana-token.sh` then `task sealed:seal IN=charts/ai/ci/grafana-mcp-secret.yaml` (commit, push, restart `deploy/grafana-mcp` and `deploy/hermes`).
4. **Grafana Alerts & Dashboards**: 37 alert rules (`charts/monitoring/grafana/values-alerting.yaml` via `scripts/gen-grafana-alerts.py`) and datasources are auto-provisioned by Helm. For dashboards, connect Grafana -> **Administration -> Provisioning -> GitHub** to your fork (`branch: main`, `path: dashboards`).

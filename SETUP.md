# Setup Guide

Deploy this stack on your own cluster using Argo CD and Bitnami Sealed Secrets. **Start from the `template` branch** (not `main`, which holds the authors live cluster config and sealed secrets).

## 1. Prerequisites
Install `kubectl`, `helm`, `kubeseal`, `task`, `openssl`, `python3` (`pyyaml`), `jq`, `yq`.
You need: a Kubernetes cluster (3+ nodes), a fork of the `template` branch pushed as your `main` branch, Cloudflare (Tunnel + DNS), S3/R2 buckets (`mastodon`, `sre-mimir`, `sre-loki`, `sre-tempo`, Postgres backup), and an LLM API endpoint for Hermes.

## 2. Replace Placeholders
Find every placeholder: `grep -rn "REPLACE_ME" charts/`
- **GitHub repo (`REPLACE_ME_GITHUB_USER`)**: `charts/argocd/root.yaml` and `charts/argocd/apps/*.yaml`
- **Domain & email (`REPLACE_ME.example.com`, `REPLACE_ME_EMAIL@example.com`)**: `charts/cloudflared/values.yaml`, `charts/mastodon/values.yaml`, `charts/monitoring/grafana/values.yaml`, `charts/monitoring/blackbox-exporter/values.yaml`, `charts/ai/values.yaml`
- **R2 / S3 (`REPLACE_ME_R2_ACCOUNT_ID`, `REPLACE_ME_BACKUP_BUCKET`)**: `charts/cnpg/values.yaml`, `charts/mastodon/values.yaml`, `charts/monitoring/mimir/values.yaml`, `charts/monitoring/loki/values.yaml`, `charts/monitoring/tempo/values.yaml` (verify with `scripts/check-r2.sh`)
- **AI endpoint (`REPLACE_ME_OPENAI_ENDPOINT`)**: `charts/ai/values.yaml` (`config.model`)

## 3. Generate Sealing Key & Seal Secrets

### What is `ci/` vs `secrets-example/` vs `secrets/`?
- `charts/<area>/secrets-example/*.example.yaml` — **tracked in Git**. Safe `CHANGE_ME` templates showing every required Secret name, namespace, and key.
- `charts/<area>/ci/*.yaml` — **local-only and git-ignored** (`**/ci/*` in `.gitignore`), so `ci/` directories do **not** exist in a fresh clone. You create `ci/` locally, copy the example templates into it with real values, and never commit it.
- `charts/<area>/secrets/*.yaml` — **tracked in Git**. Encrypted `SealedSecret` manifests generated from `ci/` by `task sealed:seal`.

### Steps
1. Generate your sealing keypair once: `task sealed:keygen` (creates private key in `.secrets/` [git-ignored — back it up safely, never commit] and public cert `charts/sealed-secrets/sealed-secrets.crt` [commit this]).
2. Create the local `ci/` folders and copy each `secrets-example/*.example.yaml` into its sibling `ci/` folder (drop `.example` from the filename), replacing every `CHANGE_ME` with real values:

~~~bash
for ex in charts/*/secrets-example/*.example.yaml charts/*/*/secrets-example/*.example.yaml; do
  ci_dir="$(dirname "$(dirname "$ex")")/ci"
  mkdir -p "$ci_dir"
  cp -n "$ex" "$ci_dir/$(basename "${ex%.example.yaml}.yaml")"
done
~~~

3. Edit every file inside `charts/**/ci/` with real credentials (use a temporary token in `charts/ai/ci/grafana-mcp-secret.yaml` first; you will mint the real one in Step 5), then seal each file:

~~~bash
for f in charts/*/ci/*.y*ml charts/*/*/ci/*.y*ml; do
  [ -e "$f" ] && task sealed:seal IN="$f"
done
~~~

4. Commit and push all edited files, `charts/sealed-secrets/sealed-secrets.crt`, and `charts/**/secrets/`.

## 4. Bootstrap Cluster (`Taskfile.yml`)
- `task bootstrap CTX=<kubectl-context>`
- `task argocd:password CTX=<kubectl-context>`
- `task argocd:ui CTX=<kubectl-context>`

## 5. Post-Deploy
1. Grant CNPG business metrics access (after DB migrations): `scripts/cnpg-grant-metrics.sh mastodon`
2. Create Mastodon Owner user: `task mastodon:create-admin CTX=<kubectl-context> EMAIL=you@example.com`
3. Mint & seal Grafana Viewer token for `grafana-mcp` (port-forward `svc/grafana 13001:80`): `GRAFANA_URL=http://localhost:13001 GRAFANA_ADMIN_USER=... GRAFANA_ADMIN_PASSWORD=... MCP_GRAFANA_SERVER_TOKEN=... bash scripts/grafana-token.sh` then `task sealed:seal IN=charts/ai/ci/grafana-mcp-secret.yaml` (commit, push, restart `deploy/grafana-mcp` and `deploy/hermes`).
4. **Grafana Alerts & Dashboards**: 38 alert rules (`charts/monitoring/grafana/values-alerting.yaml` via `scripts/gen-grafana-alerts.py`) and datasources are auto-provisioned by Helm. For dashboards, connect Grafana -> **Administration -> Provisioning -> GitHub** to your fork (`branch: main`, `path: dashboards`).

# Day-2 Operations & Scripts Reference

## Helper Scripts (`scripts/`)

| Script | Usage | When to Run |
|---|---|---|
| `scripts/gen-grafana-alerts.py` | `python3 scripts/gen-grafana-alerts.py [--heartbeat]` | After editing alert rules, contact points, or routing policies |
| `scripts/make-secret-examples.py` | `python3 scripts/make-secret-examples.py` | After adding/changing secret keys in local `ci/` to refresh `secrets-example/` |
| `scripts/grafana-token.sh` | `GRAFANA_URL=... GRAFANA_ADMIN_USER=... GRAFANA_ADMIN_PASSWORD=... MCP_GRAFANA_SERVER_TOKEN=... bash scripts/grafana-token.sh` | Once Grafana is up (or when rotating the `grafana-mcp` Viewer token) |
| `scripts/cnpg-grant-metrics.sh` | `scripts/cnpg-grant-metrics.sh [namespace]` | Once after Mastodon DB migrations to enable Business dashboard queries |
| `scripts/check-dashboards.py` | `python3 scripts/check-dashboards.py dashboards/*/*.json` | Before committing dashboards to catch undefined datasource vars |
| `scripts/fetch-dashboard.py` | `python3 scripts/fetch-dashboard.py <id> <out.json>` | Importing a grafana.com dashboard rewritten to `${ds_mimir}` / `${ds_loki}` |
| `scripts/fetch-mixin.py` | `python3 scripts/fetch-mixin.py <owner/repo> <dir> <out-dir>` | Pulling compiled Grafana mixin dashboards from GitHub |
| `scripts/fix-datasources.py` | `python3 scripts/fix-datasources.py <file.json>` | Rewriting hardcoded Prometheus datasources to `${ds_mimir}` |
| `scripts/check-r2.sh` | `AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... scripts/check-r2.sh <endpoint> <bucket...>` | Testing S3/R2 bucket read/write/delete access before deploying |
| `scripts/promq.sh` | `scripts/promq.sh "<promql>"` | Running quick ad-hoc instant PromQL queries against Mimir |

## Common Workflows

### Rotate or Add a Sealed Secret
1. Create or edit the plaintext Secret inside your local, git-ignored `charts/<area>/ci/<name>.yaml` (copy from `charts/<area>/secrets-example/` if starting fresh).
2. Seal it: `task sealed:seal IN=charts/<area>/ci/<name>.yaml`
3. Update examples: `python3 scripts/make-secret-examples.py`
4. Commit and push `charts/<area>/secrets/` + `secrets-example/` (`ci/` remains untracked).

### Add or Update Alert Rules
1. Edit `CRITICAL` or `WARNING` lists in `scripts/gen-grafana-alerts.py`.
2. Regenerate: `python3 scripts/gen-grafana-alerts.py --heartbeat`
3. Commit and push `charts/monitoring/grafana/values-alerting.yaml`; Argo CD syncs Grafana automatically.

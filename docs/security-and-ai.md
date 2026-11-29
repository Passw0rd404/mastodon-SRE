# Security & AI SRE Architecture

## Read-Only AI SRE & MCP Trust Boundaries

~~~text
  User --> Traefik --> [ Hermes Agent (ns: ai) ]
                        |-- automountServiceAccountToken: false
                        |-- disabled: terminal, file, code_execution, web, memory, skills
                        |-- mcp_result_size_chars: 100000 | background_review: false
                        |
                        +--> (External) LLM API (e.g. Azure AI Foundry)
                        |       [!] Prod gap: replace with in-cluster self-hosted LLM (vLLM/Ollama)
                        |
                        +--> grafana-mcp:8000 (Bearer token + Grafana Viewer SA)
                        |       |-- --disable-write, --disable-admin
                        |       |-- Loki <= 6h / 50 lines | Prom <= 24h
                        |       +--> Grafana / Mimir / Loki / Tempo
                        |
                        +--> kubernetes-mcp:8080 (read_only=true, stateless=true)
                                |-- ClusterRole: get/list/watch core + CRDs
                                |-- DENIED: v1 Secret (both RBAC & config.toml)
                                +--> Kubernetes API Server
~~~

## Security Controls Implemented

| Layer | Tool / Control | Behavior |
|---|---|---|
| Runtime Security | Falco (`9.2.2`, `modern_ebpf`) | Streams JSON runtime alerts to Loki & metrics to Mimir; triggers `falco-critical-event` alert |
| Vulnerability Scanning | Trivy Operator (`0.38.1`) | Scans running revisions for CVEs & exposed secrets (`scanJobsConcurrentLimit: 1`) |
| Secrets at Rest | Bitnami Sealed Secrets (`2.22.0`) | Only encrypted `SealedSecret` manifests are committed in `main` (stripped in `template`) |
| AI Read-Only Isolation | `hermes` + `grafana-mcp` + `kubernetes-mcp` | No shell/file tools, no SA token on Hermes, `Secret` blocked, Grafana `Viewer` role only |

## Production Gaps & Hardening Checklist

This repository is designed as a learning/SRE portfolio cluster. Before running in real production, address these gaps:

| Gap in Lab | Production Requirement |
|---|---|
| Public `grafana.*` and `ai.*` via `cloudflared` without Zero Trust | Put **Cloudflare Zero Trust (Access)** with SSO + MFA in front of `grafana.*` and `ai.*` |
| External LLM API (`azure-foundry`) receives cluster logs/metrics | Run a **self-hosted private LLM** inside the VPC/cluster (e.g. vLLM/Ollama) or enforce zero-retention + PII scrubbing |
| No Kubernetes `NetworkPolicy` segmentation | Add default-deny `NetworkPolicy` isolating `ai`, `monitoring`, and `mastodon` |
| Single-node ECK Elasticsearch with TLS disabled | Run multi-node ECK with TLS enabled (`selfSignedCertificate` / cert-manager) |
| `backup.enabled: false` on CNPG Postgres | Enable Barman S3/R2 WAL archiving + base backups and test restore drills |
| Single-replica Traefik & static SealedSecrets | Scale ingress + add PDBs, and consider External Secrets Operator + Vault/KMS rotation |

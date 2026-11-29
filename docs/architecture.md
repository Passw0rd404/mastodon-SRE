# Architecture & Request Flow

## High-Level Request & Data Flow

~~~text
  User Browser (HTTPS)
         |
         v
  [ Cloudflare Edge & DNS ]  (dev.* / grafana.* / ai.*)
         |  <-- Production note: add Cloudflare Zero Trust (Access) before grafana.* & ai.*
         v  (Outbound Tunnel)
  [ cloudflared (2 replicas, ns: cloudflared) ]
         |
         v  http://traefik.traefik-system.svc.cluster.local:80
  [ Traefik Ingress (ClusterIP, ns: traefik-system) ]
     |  (emits JSON logs -> Alloy, OTLP traces -> Tempo, metrics -> Alloy)
     |
     +--> dev.*     --> [ mastodon-web / mastodon-streaming ] (ns: mastodon)
     |                     |
     |                     +--> mastodon-pooler-rw / ro (PgBouncer) --> CNPG Postgres (2 instances)
     |                     +--> HAProxy --> Valkey Queue (noeviction, 10Gi PVC)
     |                     +--> HAProxy --> Valkey Cache (allkeys-lru, 512mb)
     |                     +--> ECK Elasticsearch (1 node, 20Gi PVC)
     |                     +--> Object Storage (S3 / R2 media bucket)
     |
     +--> grafana.* --> [ Grafana HA (2 replicas, ns: monitoring) ]
     |                     +--> Queries Mimir / Loki / Tempo; state in CNPG; alerting HA in Valkey Cache
     |
     +--> ai.*      --> [ Hermes Agent (ns: ai) ]
                           +--> grafana-mcp:8000     (read-only Grafana, Mimir, Loki, Tempo)
                           +--> kubernetes-mcp:8080  (read-only K8s API, Secrets denied)
                           +--> External LLM API     (Prod note: replace with self-hosted LLM)
~~~

## Namespace & Workload Map

| Namespace | Applications | Role | Storage / HA |
|---|---|---|---|
| `cloudflared` | `cloudflared` (`2026.11.2`) | Outbound Cloudflare Tunnel to Traefik | 2 replicas, stateless |
| `traefik-system` | `traefik` (`41.4.0`) | ClusterIP ingress, JSON access logs, OTLP tracing | 1 replica |
| `mastodon` | `mastodon` (`1.2.0`), CNPG Postgres, Valkey HA (queue + cache), ECK ES | Application + stateful data plane | CNPG 2x `20Gi`, Queue 2x `10Gi`, ECK 1x `20Gi`, R2 media |
| `monitoring` | Mimir, Loki, Tempo, Grafana, Alloy, Blackbox, Exporters | Metrics, logs, traces, synthetic checks, alerting | Grafana 2 replicas (CNPG + Valkey), R2 buckets (`sre-*`) |
| `falco` | `falco` (`9.2.2`) | Kernel runtime threat detection (`modern_ebpf`) | DaemonSet |
| `trivy-system` | `trivy-operator` (`0.38.1`) | Image CVE & exposed-secret scanning | Concurrency `1` |
| `ai` | `hermes-agent` (`1.23.0`), `grafana-mcp` (`2.2.0`), `kubernetes-mcp` (`v0.1.2`) | Read-only AI SRE assistant + MCP servers | `2Gi` PVC for Hermes state |
| `cnpg-system` / `elastic-system` | CNPG (`0.29.0`), ECK (`3.5.0`) | Database & search operators | Operator-managed CRDs |
| `argocd` / `kube-system` | Argo CD (`v3.6.2`), Sealed Secrets (`2.22.0`) | GitOps reconciliation & secret decryption | Cluster control plane |

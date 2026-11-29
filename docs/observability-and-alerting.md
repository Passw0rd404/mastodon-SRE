# Observability, Dashboards & Alerting

## Telemetry Pipeline

~~~text
  [ Metrics ]  ServiceMonitors + PodMonitors + Kubelet + cAdvisor + API Server + CoreDNS
                   |  (Alloy Metrics, X-Scope-OrgID: sre, cluster="mastodon")
                   v
               [ Mimir (Kafka ingest) ] ---------> R2: sre-mimir
                   ^
                   |
  [ Logs ]     /var/log/pods + K8s Events
                   |  (Alloy Logs DaemonSet: normalize level, drop Sidekiq scheduler noise,
                   |   extract trace_id & falco rule as structured metadata)
                   v
               [ Loki (TSDB v13, 336h) ] --------> R2: sre-loki
                   ^        |
                   |        +-- trace_id link --> [ Tempo ] <---- OTLP (:4318) from Traefik & Mastodon
                   |                                  |----------> R2: sre-tempo
                   +----------------------------------+
                                    |
                                    v
                        [ Grafana HA (2 replicas) ]
                         (54 Dashboards + 38 Alerts)
                                    |
                  +-----------------+-----------------+
                  v                                   v
       Discord (#critical / #warning)       External Heartbeat (POST)
~~~

## Backends & Exporters

| Component | Chart / Version | Key Configuration |
|---|---|---|
| Mimir | `mimir-distributed` `6.2.1` | Kafka ingest, MinIO disabled, R2 `sre-mimir`, tuned CPU requests for 3 nodes |
| Loki | `loki` `20.2.1` | Distributed mode, TSDB `v13`, `336h` retention, R2 `sre-loki`, `auth_enabled: true` (`sre`) |
| Tempo | `tempo` `3.2.0` | Multitenancy enabled (`sre`), `5Gi` WAL, R2 `sre-tempo` |
| Grafana | `grafana` `14.0.1` | 2 HA replicas, CNPG Postgres state, `mastodon-redis-cache` Sentinel HA alerting |
| Alloy Metrics | `alloy` `1.13.1` | Scrapes ServiceMonitors, PodMonitors, Kubelet, cAdvisor, API Server, CoreDNS |
| Alloy Logs | `alloy` `1.13.1` | DaemonSet tailing `/var/log/pods` + K8s events; per-container regex/JSON parsing |
| Blackbox Exporter | `11.20.2` | HTTP probes (home, `/api/v1/instance`, `/api/v1/streaming/health`) + `kube-dns` check |
| Infrastructure Exporters | `kube-state-metrics`, `node-exporter`, `es-exporter`, `redis-exporter` (x2) | Cluster objects, node OS, Elasticsearch health, Redis queue & cache Sentinel metrics |

## Alerting-as-Code (`scripts/gen-grafana-alerts.py`)

All **38 Grafana-managed alert rules** are generated deterministically into `charts/monitoring/grafana/values-alerting.yaml` and provisioned automatically on every Grafana deploy:

| Group | Count | Interval | Receiver & Routing | Covered Signals |
|---|---|---|---|---|
| `critical` | 16 | `1m` | `discord-critical` (`repeat: 4h`) | Site down, Mastodon 0 pods, Sidekiq stalled, Postgres no primary, PgBouncer down, Redis queue/cache down, HAProxy down, Traefik down, API server down, Node NotReady, DNS failing, TLS <3d, Disk <5%, Mimir/Loki down |
| `warning` | 21 | `2m` | `discord-warning` (`repeat: 12h`) | >5% 5xx, Slow site (>3s), Sidekiq latency/dead jobs, TLS <14d, Postgres instance down/lag, Redis node down, ES red, API server slow/errors, CrashLoop/stuck pods, Target down, R2 errors, Alloy dropped logs/metrics, Disk <15%, Falco critical, Trivy CVEs/secrets |
| `heartbeat` | 1 | `1m` | `external-heartbeat` (`POST`) | Dead-mans switch (`vector(1)`) verifying Grafana alerting scheduler is alive |

## Dashboard Inventory (`dashboards/`)

| Folder | Count | Scope |
|---|---|---|
| `application/` | 1 | Mastodon web & Sidekiq queues |
| `business/` | 1 | Users, accounts, statuses, reports (via CNPG business metrics) |
| `databases/` | 4 | CNPG PostgreSQL, Elasticsearch, HAProxy, Redis |
| `frontend/` | 1 | Traefik edge & Blackbox synthetic checks |
| `infrastructure/` | 8 | API server, CoreDNS, Global, Namespaces, Nodes, Pods, Network/DNS, Node Exporter Full |
| `observability/` | 37 | Monitoring pipeline + Loki (6), Mimir (20), Tempo (10) |
| `security/` | 2 | Falco runtime security & Trivy vulnerabilities |

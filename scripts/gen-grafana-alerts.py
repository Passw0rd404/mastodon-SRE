#!/usr/bin/env python3
"""Generate Grafana alerting provisioning: rules, contact points and routing.

Usage: scripts/gen-grafana-alerts.py
Writes charts/monitoring/grafana/values-alerting.yaml.
Edit the rule lists below, then run it again. Do not edit the output by hand.

Every query returns 1 when the problem exists, and a rule fires when the
value is above the threshold (the two "backend down" rules do the reverse).
"""
import sys

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is missing. Install it with: sudo pacman -S python-yaml")

OUT = "charts/monitoring/grafana/values-alerting.yaml"
FOLDER = "Alerts"


def rule(uid, title, severity, component, wait, expr, summary,
         datasource="mimir", op="gt", threshold=0.5, no_data="OK", exec_error="OK"):
    return dict(uid=uid, title=title, severity=severity, component=component,
                wait=wait, expr=expr, summary=summary, datasource=datasource,
                op=op, threshold=threshold, no_data=no_data, exec_error=exec_error)


CRITICAL = [
    rule("site-down", "Mastodon site not responding", "critical", "site", "3m",
         'max by (target) (1 - probe_success{target=~"mastodon-.*"})',
         "A synthetic check of the home page, instance API or streaming is failing.",
         no_data="Alerting"),
    rule("component-unavailable", "Mastodon component has no ready pods", "critical", "mastodon", "2m",
         'kube_deployment_status_replicas_available{namespace="mastodon",deployment=~"mastodon-web|mastodon-sidekiq-all-queues|mastodon-streaming"} == bool 0',
         "Web, Sidekiq or streaming has zero available pods.",
         no_data="Alerting"),
    rule("sidekiq-stalled", "Sidekiq is not processing jobs", "critical", "sidekiq", "10m",
         '(sum(max by (queue) (sidekiq_queue_backlog)) > bool 0) * (sum(rate(sidekiq_jobs_total[10m])) == bool 0)',
         "Jobs are waiting in the queues but none have been processed for 10 minutes."),
    rule("postgres-no-primary", "Postgres has no primary", "critical", "postgres", "2m",
         '(sum(cnpg_pg_replication_in_recovery{namespace="mastodon",job="mastodon/cnpg-instances"} == bool 0) or vector(0)) < bool 1',
         "No Postgres instance is acting as primary, or none is reporting.",
         no_data="Alerting"),
    rule("pooler-unavailable", "Postgres pooler has no ready pods", "critical", "postgres", "2m",
         'kube_deployment_status_replicas_available{namespace="mastodon",deployment="mastodon-pooler-rw"} == bool 0',
         "The read-write connection pooler is down, so Mastodon cannot reach the database.",
         no_data="Alerting"),
    rule("redis-queue-down", "Redis (queue) unreachable", "critical", "redis", "2m",
         '(max(redis_up{job="mastodon-redis-ha"}) or vector(0)) == bool 0',
         "No Redis server of the queue cluster answers."),
    rule("redis-cache-down", "Redis (cache) unreachable", "critical", "redis", "5m",
         '(max(redis_up{job="mastodon-redis-cache"}) or vector(0)) == bool 0',
         "No Redis server of the cache cluster answers."),
    rule("redis-haproxy-unavailable", "Redis HAProxy has no ready pods", "critical", "redis", "2m",
         'kube_deployment_status_replicas_available{namespace="mastodon",deployment=~"mastodon-redis-ha-haproxy|mastodon-redis-cache-haproxy"} == bool 0',
         "The proxy in front of a Redis cluster is down, so Mastodon cannot reach Redis.",
         no_data="Alerting"),
    rule("ingress-down", "Ingress (Traefik) has no ready pods", "critical", "ingress", "2m",
         'kube_deployment_status_replicas_available{namespace="traefik-system",deployment="traefik"} == bool 0',
         "Traefik is down, so no traffic reaches Mastodon.",
         no_data="Alerting"),
    rule("apiserver-down", "Kubernetes API server unreachable", "critical", "control-plane", "2m",
         'max by (instance) (1 - up{job="apiserver"})',
         "The API server is not responding to its metrics scrape.",
         no_data="Alerting"),
    rule("node-not-ready", "Node is not ready", "critical", "nodes", "5m",
         'kube_node_status_condition{condition="Ready",status="true"} == bool 0',
         "A node stopped reporting Ready, so it is unreachable or unhealthy."),
    rule("dns-failing", "Cluster DNS is failing", "critical", "dns", "3m",
         'max by (target) (1 - probe_success{target="cluster-dns"})',
         "The in-cluster DNS check fails.",
         no_data="Alerting"),
    rule("certificate-expiring-soon", "TLS certificate expires in under 3 days", "critical", "site", "5m",
         '(probe_ssl_earliest_cert_expiry{target=~"mastodon-.*"} - time()) < bool 259200',
         "A certificate seen by the HTTPS checks expires within 3 days."),
    rule("node-disk-almost-full", "Node disk almost full", "critical", "nodes", "5m",
         '(node_filesystem_avail_bytes{mountpoint="/",fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{mountpoint="/",fstype!~"tmpfs|overlay"}) < bool 0.05',
         "A node has less than 5% free disk space."),
    rule("metrics-backend-down", "Mimir cannot be queried", "critical", "monitoring", "2m",
         "vector(1)", "Grafana cannot get answers from Mimir, so metric alerts are blind.",
         op="lt", no_data="Alerting", exec_error="Alerting"),
    rule("logs-backend-down", "Loki cannot be queried", "critical", "monitoring", "2m",
         "vector(1)", "Grafana cannot get answers from Loki, so log alerts are blind.",
         datasource="loki", op="lt", no_data="Alerting", exec_error="Alerting"),
]

WARNING = [
    rule("mastodon-5xx-rate", "Mastodon returns many server errors", "warning", "mastodon", "10m",
         '((sum(rate(traefik_router_requests_total{code=~"5.."}[5m])) or vector(0)) / sum(rate(traefik_router_requests_total[5m])) > bool 0.05) * (sum(rate(traefik_router_requests_total[5m])) > bool 0.05)',
         "More than 5% of requests end in a 5xx response."),
    rule("site-slow", "Site is slow", "warning", "site", "10m",
         'max by (target) (probe_duration_seconds{target=~"mastodon-.*"}) > bool 3',
         "A synthetic check takes more than 3 seconds."),
    rule("sidekiq-queue-latency", "Sidekiq queue is backing up", "warning", "sidekiq", "10m",
         'max by (queue) (sidekiq_queue_latency_seconds) > bool 300',
         "The oldest job in a queue has waited more than 5 minutes."),
    rule("sidekiq-dead-set", "Sidekiq has many dead jobs", "warning", "sidekiq", "5m",
         'max(sidekiq_stats_dead_size) > bool 10',
         "More than 10 jobs ran out of retries and were buried."),
    rule("certificate-expiring", "TLS certificate expires in under 14 days", "warning", "site", "1h",
         '(probe_ssl_earliest_cert_expiry{target=~"mastodon-.*"} - time()) < bool 1209600',
         "A certificate seen by the HTTPS checks expires within 14 days."),
    rule("postgres-instance-down", "A Postgres instance is down", "warning", "postgres", "5m",
         'cnpg_collector_up{namespace="mastodon",job="mastodon/cnpg-instances"} == bool 0',
         "One Postgres instance is not reporting. The primary is checked separately."),
    rule("postgres-replica-lag", "Postgres replica is lagging", "warning", "postgres", "10m",
         'max by (pod) (cnpg_pg_replication_lag{namespace="mastodon",job="mastodon/cnpg-instances"}) > bool 30',
         "A replica is more than 30 seconds behind."),
    rule("redis-server-down", "A Redis server is down", "warning", "redis", "5m",
         'redis_up{job=~"mastodon-redis-ha|mastodon-redis-cache"} == bool 0',
         "One Redis server does not answer. The whole cluster is checked separately."),
    rule("elasticsearch-red", "Elasticsearch cluster is red", "warning", "elasticsearch", "5m",
         'elasticsearch_cluster_health_status{color="red"} == bool 1',
         "Some Elasticsearch data is unavailable. Yellow is ignored on purpose, because a single node is always yellow."),
    rule("apiserver-slow", "Kubernetes API server is slow", "warning", "control-plane", "10m",
         'histogram_quantile(0.99, sum by (le) (rate(apiserver_request_duration_seconds_bucket{verb!~"WATCH|WATCHLIST|CONNECT|PROXY"}[5m]))) > bool 1',
         "99% of API requests take longer than 1 second."),
    rule("apiserver-errors", "Kubernetes API server returns errors", "warning", "control-plane", "10m",
         '((sum(rate(apiserver_request_total{code=~"5.."}[5m])) or vector(0)) / sum(rate(apiserver_request_total[5m]))) > bool 0.03',
         "More than 3% of API requests fail with a server error."),
    rule("pod-crash-looping", "Pod is crash-looping", "warning", "platform", "5m",
         'increase(kube_pod_container_status_restarts_total{namespace=~"mastodon|monitoring|traefik-system|cnpg-system|elastic-system|falco"}[15m]) > bool 3',
         "A container restarted more than 3 times in 15 minutes."),
    rule("pod-stuck", "Pod is stuck or failed", "warning", "platform", "15m",
         'kube_pod_status_phase{phase=~"Pending|Failed|Unknown",namespace=~"mastodon|monitoring|traefik-system|cnpg-system|elastic-system|falco"} == bool 1',
         "A pod has been Pending, Failed or Unknown for 15 minutes."),
    rule("target-down", "A metrics target is down", "warning", "monitoring", "10m",
         "max by (job, instance) (1 - up)",
         "Something that should be scraped has not answered for 10 minutes."),
    rule("object-storage-errors", "Object storage (R2) errors", "warning", "monitoring", "5m",
         'sum by (job) (increase(thanos_objstore_bucket_operation_failures_total[10m])) > bool 5',
         "Mimir is failing to talk to the object storage. This is how an expired R2 token starts."),
    rule("loki-dropping-logs", "Logs are being dropped", "warning", "monitoring", "10m",
         'sum(rate(loki_write_dropped_entries_total[10m])) > bool 0',
         "Alloy is dropping log entries instead of delivering them to Loki."),
    rule("metrics-remote-write-failing", "Metrics are not reaching Mimir", "warning", "monitoring", "10m",
         'sum(rate(prometheus_remote_storage_samples_failed_total[10m])) > bool 0',
         "Alloy fails to write metrics to Mimir."),
    rule("node-disk-low", "Node disk below 15% free", "warning", "nodes", "10m",
         '(node_filesystem_avail_bytes{mountpoint="/",fstype!~"tmpfs|overlay"} / node_filesystem_size_bytes{mountpoint="/",fstype!~"tmpfs|overlay"}) < bool 0.15',
         "A node has less than 15% free disk space."),
    rule("falco-critical-event", "Falco critical runtime alert", "warning", "security", "0s",
         'sum(count_over_time({container="falco", level=~"critical|alert|emergency"} != "k8s_pod_name=<NA>" [10m]))',
         "Falco reported a Critical, Alert or Emergency event from a real pod in the last 10 minutes.",
         datasource="loki"),
    rule("trivy-new-critical", "New critical vulnerabilities", "warning", "security", "30m",
         'sum(trivy_image_vulnerabilities{severity="Critical"}) - sum(trivy_image_vulnerabilities{severity="Critical"} offset 1d) > bool 0',
         "More critical vulnerabilities than 24 hours ago."),
    rule("trivy-new-secret", "New exposed secret in an image", "warning", "security", "30m",
         'sum(trivy_image_exposedsecrets) - sum(trivy_image_exposedsecrets offset 1d) > bool 0',
         "More exposed secrets in container images than 24 hours ago."),
]


def build(r):
    window = {"from": 600, "to": 0}
    expr_ds = {"type": "__expr__", "uid": "__expr__"}
    if r["datasource"] == "loki":
        query = {"refId": "A", "expr": r["expr"], "queryType": "instant"}
    else:
        query = {"refId": "A", "expr": r["expr"], "instant": True}
    return {
        "uid": r["uid"],
        "title": r["title"],
        "condition": "C",
        "data": [
            {"refId": "A", "relativeTimeRange": window,
             "datasourceUid": r["datasource"], "model": query},
            {"refId": "B", "relativeTimeRange": window, "datasourceUid": "__expr__",
             "model": {"refId": "B", "type": "reduce", "expression": "A", "reducer": "last",
                       "settings": {"mode": "dropNN"}, "datasource": expr_ds}},
            {"refId": "C", "relativeTimeRange": window, "datasourceUid": "__expr__",
             "model": {"refId": "C", "type": "threshold", "expression": "B",
                       "conditions": [{"evaluator": {"type": r["op"], "params": [r["threshold"]]}}],
                       "datasource": expr_ds}},
        ],
        "noDataState": r["no_data"],
        "execErrState": r["exec_error"],
        "for": r["wait"],
        "annotations": {"summary": r["summary"]},
        "labels": {"severity": r["severity"], "component": r["component"]},
    }


groups = [
    {"orgId": 1, "name": "critical", "folder": FOLDER, "interval": "1m",
     "rules": [build(r) for r in CRITICAL]},
    {"orgId": 1, "name": "warning", "folder": FOLDER, "interval": "2m",
     "rules": [build(r) for r in WARNING]},
]


def discord(name, env_var):
    return {"orgId": 1, "name": name, "receivers": [
        {"uid": name, "type": "discord", "disableResolveMessage": False,
         "settings": {"url": "$" + env_var}}]}


contact_points = {"apiVersion": 1, "contactPoints": [
    discord("discord-critical", "DISCORD_WEBHOOK_CRITICAL"),
    discord("discord-warning", "DISCORD_WEBHOOK_WARNING"),
]}

policies = {"apiVersion": 1, "policies": [{
    "orgId": 1,
    "receiver": "discord-warning",
    "group_by": ["alertname", "component"],
    "group_wait": "30s", "group_interval": "5m", "repeat_interval": "12h",
    "routes": [{
        "receiver": "discord-critical",
        "object_matchers": [["severity", "=", "critical"]],
        "group_by": ["component"],
        "group_wait": "30s", "group_interval": "5m", "repeat_interval": "4h",
    }],
}]}

if "--heartbeat" in sys.argv:
    groups.append({
        "orgId": 1, "name": "heartbeat", "folder": FOLDER, "interval": "1m",
        "rules": [build(rule(
            "grafana-heartbeat", "Grafana heartbeat", "critical", "monitoring", "0s",
            "vector(1)", "Dead man's switch ping to external heartbeat monitor.",
            op="gt", threshold=0.5, no_data="Alerting", exec_error="Alerting",
        ))],
    })
    contact_points["contactPoints"].append({
        "orgId": 1, "name": "external-heartbeat",
        "receivers": [{"uid": "external-heartbeat", "type": "webhook", "disableResolveMessage": True,
                       "settings": {"url": "$HEARTBEAT_URL", "httpMethod": "POST"}}],
    })
    policies["policies"][0]["routes"].insert(0, {
        "receiver": "external-heartbeat",
        "object_matchers": [["alertname", "=", "Grafana heartbeat"]],
        "group_wait": "0s", "group_interval": "1m", "repeat_interval": "2m",
        "continue": False,
    })

values = {"alerting": {
    "rules.yaml": {"apiVersion": 1, "groups": groups},
    "contactpoints.yaml": contact_points,
    "policies.yaml": policies,
}}

with open(OUT, "w") as f:
    f.write("# Generated by scripts/gen-grafana-alerts.py. Edit the script, not this file.\n")
    yaml.safe_dump(values, f, sort_keys=False, width=10000)

print(f"{OUT}: {len(CRITICAL)} critical and {len(WARNING)} warning rules")

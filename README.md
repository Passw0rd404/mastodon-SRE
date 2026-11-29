# mastodon-SRE

GitOps Kubernetes stack for Mastodon with Observability (Mimir, Loki, Tempo, Grafana, Alloy), Security (Falco, Trivy), and a read-only AI SRE assistant (Hermes + `grafana-mcp` + `kubernetes-mcp`), managed via Argo CD and Sealed Secrets.

> **Want to deploy this repo yourself?** Follow **[SETUP.md](./SETUP.md)** for everything you need to replace, seal, and run.

## `Taskfile.yml` Reference

All cluster tasks require `CTX=<kubectl-context>` (enforced by the internal `guard` task so your active context is never used accidentally).

| Task | What It Does | When to Use |
|---|---|---|
| `task bootstrap CTX=<ctx>` | Runs `argocd:install`, `sealed:key`, and `argocd:root` in order. | **Once per new cluster** after pushing your values and Sealed Secrets. |
| `task argocd:install CTX=<ctx>` | Creates `argocd` namespace, installs Argo CD `v3.6.2`, applies `argocd-cm-health.yaml`, waits for pods. | Installing/upgrading Argo CD alone. |
| `task argocd:root CTX=<ctx>` | Applies `charts/argocd/root.yaml` (App-of-Apps). | Re-applying the root Application separately. |
| `task argocd:ui CTX=<ctx>` | Port-forwards Argo CD UI to `https://localhost:8080`. | Viewing/syncing apps in browser. |
| `task argocd:password CTX=<ctx>` | Prints initial Argo CD `admin` password. | First login to Argo CD UI. |
| `task sealed:keygen` | Creates 4096-bit keypair in `.secrets/` (gitignored) and cert at `charts/sealed-secrets/sealed-secrets.crt`. | **Once** on first repo setup (fails safely if key exists). |
| `task sealed:key CTX=<ctx> [KEY=path]` | Applies `.secrets/sealed-secrets-key.yaml` to `kube-system`. | Called by `bootstrap`, or restoring a cluster from a backup key. |
| `task sealed:seal IN=charts/<area>/ci/<file>.yaml` | Seals a `ci/` secret using `sealed-secrets.crt` into `secrets/`. | Whenever adding or rotating any secret. |
| `task mastodon:create-admin CTX=<ctx> EMAIL=<email>` | Creates and approves the Mastodon `admin` Owner user. | **Once** after initial Mastodon deploy. |

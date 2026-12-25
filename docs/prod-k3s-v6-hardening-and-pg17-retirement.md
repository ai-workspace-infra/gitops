# prod-k3s-v6 Hardening Notes & PG 17 Retirement Runbook

> Scope: Minimal operational notes and non-destructive runbook grounded in the live read-only audit of `prod-k3s-v6.svc.plus` (`2026-12-25 04:22–04:24 UTC`).
> No cluster manifests, PVCs, host configs, or feature flags are altered by this document.

## 1. Verified Host & Cluster Baseline (`2026-12-25 04:22–04:24 UTC`)

- **Host memory / swap**: `3.8Gi` total / `3.1Gi` used / `123Mi` free / `1.1Gi` buff/cache / `701Mi` available; `/dev/zram0` `1.5Gi` (`218Mi` used, priority `100`); active swap-in observed (`vmstat 1 3`: `si=19, 160, 0`; `so=21, 0, 0`).
- **Node pressure**: `kubectl top node` `278m (13%)` CPU, `2890Mi (73%)` memory; allocatable `3925.7Mi`; running container sums `req=2492.0Mi (63.5%)`, `lim=4970.0Mi (126.6%)`.
- **Disk & custom K3s paths** (`/etc/rancher/k3s/config.yaml`):
  - `data-dir: "/opt/rancher/k3s"`
  - `default-local-storage-path: "/data/k3s/storage"`
  - `/dev/vda1`: `79G` total / `14G` used / `63G` available (`18%`).
- **Historical OOM kills** (`journalctl -k`, 7d): `2026-12-22` cgroup OOM kills on `docs-svc` (~254MiB, x2) and `next-server` (~511MiB).
- **PG 18.7 runtime & `web-saas-prod`**: all 7 `web-saas-prod` pods `1/1 Running`; all 4 Flagger Canaries `Succeeded` (weight `0`). `ANALYZE VERBOSE` refreshed `public.billing_ledger` (`n_live_tup=1665998`, `n_mod_since_analyze=0`) and `public.traffic_minute_buckets` (`n_live_tup=1664345`, `n_mod_since_analyze=0`), with `blocked_locks = 0`.

## 2. `kube-system/metrics-server` (61 restarts) — No GitOps `HelmChartConfig` Override

- **Live state**: `metrics-server-778c4649b4-dl62m` (`rancher/mirrored-metrics-server:v0.9.0`), `1/1 Running`, `32Mi` memory used, `61` restarts (last restart `2026-12-21 16:38:20 +0800`, stable for `3d19h`).
- **NOT OOMKilled**: `lastState.Terminated` is `Reason: Completed`, `Exit Code: 0`.
- **Root cause**: `requests: {cpu: 100m, memory: 70Mi}`, no limits, and aggressive `timeoutSeconds: 1` probes (`/livez` `delay=60s, period=10s, timeout=1s, failureThreshold=3`; `/readyz` `delay=0s, period=2s, timeout=1s, failureThreshold=3`). During transient apiserver/etcd raft read stalls (`1.2s–2.1s`), probe timeouts drive graceful SIGTERM restarts.
- **Why NOT `HelmChartConfig` in `gitops`**: K3s manages `metrics-server` as a raw built-in addon manifest at `/opt/rancher/k3s/server/manifests/metrics-server/metrics-server-deployment.yaml` (not a Helm chart). A `HelmChartConfig` resource in `gitops` would be a **no-op**.
- **Recommendation**: **No immediate change required** (stable for `3d19h` at `32Mi`). If tuning is approved in a future maintenance window, manage it at the K3s bootstrap/host layer — either:
  1. Place an empty `/opt/rancher/k3s/server/manifests/metrics-server/metrics-server-deployment.yaml.skip` file and drop a customized manifest beside it (or manage via Flux/Helm with `--disable=metrics-server`), and
  2. Apply only the minimal probe + limit diff below:

```yaml
# Conceptual diff against K3s built-in metrics-server-deployment.yaml (do NOT apply as HelmChartConfig)
spec:
  template:
    spec:
      containers:
        - name: metrics-server
          resources:
            requests:
              cpu: 100m
              memory: 70Mi
            limits:
              cpu: 200m
              memory: 128Mi
          livenessProbe:
            httpGet:
              path: /livez
              port: https
              scheme: HTTPS
            initialDelaySeconds: 60
            periodSeconds: 10
            timeoutSeconds: 5
            failureThreshold: 5
          readinessProbe:
            httpGet:
              path: /readyz
              port: https
              scheme: HTTPS
            periodSeconds: 5
            timeoutSeconds: 3
            failureThreshold: 3
```

## 3. PG 17 PVC (`data-postgresql-postgresql-0`, `20Gi`) Archival & Retirement Runbook

> **DO NOT delete `data-postgresql-postgresql-0` automatically.**
> The PG 17 StatefulSet is already scaled to `replicas: 0` in `services/prod-k3s-v6/postgresql-prod/helmrelease.yaml`, so retiring this PVC reclaims **`1.3G` of disk** (on a disk with **`63G` free / `18%` used**), **NOT host RAM**.

### Current Inventory (Verified `2026-12-25 04:22–04:24 UTC`)

| PVC (`postgresql-prod`) | Capacity | Actual Usage | Status | Role |
| --- | --- | --- | --- | --- |
| `data-postgresql-pg18-0` | `20Gi` | `1.9G` | `Bound` | Active PG 18.7 primary |
| `data-postgresql-postgresql-0` | `20Gi` | `1.3G` | `Bound` | Frozen PG 17 rollback volume (`replicas: 0`) |
| `postgresql-backup-data` | `10Gi` | `966M` | `Bound` | Daily backups + final PG 17 archives |

### Verified Backup Artifacts on `postgresql-backup-data`

- `cronjob/postgresql-daily-backup` (`0 19 * * *`, `suspend: false`, `PGHOST=postgresql-postgresql` -> `postgresql-pg18-0`) last succeeded `2026-12-24T11:00:47Z`.
- Final PG 17 cutover archives present on `postgresql-backup-data`:
  - `pg_final_pg17_20261224_110208.sql.gz` (`89M`)
  - `account_final_pg17_20261224_110208.dump` (`76M`)
  - `final_pg17_20261224_110208.sha256`
  - `frozen_counts_pg17_20261224_110208.txt`
  - `counts_pg18_20261224_110208.txt`
- Daily `pg_all_databases_20261217..20261224.sql.gz` archives are present, alongside `~154M` of stale `Dec 7/8/12/20` `.tmp` files (not purged by `backup-cronjob.yaml`, which only deletes `pg_all_databases_*.sql.gz -mtime +7`).
- Host-side legacy backups also exist at `/root/backups` (`49M`, Nov 23–24) and `/root/db-backups` (`37M`, Dec 9).

### Pre-Retirement Checklist (Execute Only With Explicit Owner Approval)

1. **Soak window**: Keep `data-postgresql-postgresql-0` intact and `Retain`-patched (`pvc-f5a098a4-1d1a-45ec-ae3e-cbb414a9f962` per `services/prod-k3s-v6/postgresql-prod/postgresql-pg18.yaml`) through the approved PG 18.7 rollback soak window (recommended: >= 7–14 days with zero rollback events).
2. **Verify checksums & copy off-node**:
   ```bash
   # Read-only verification inside backup storage path under /data/k3s/storage (locate PV directory first)
   sha256sum -c final_pg17_20261224_110208.sha256
   # Copy the 5 final_pg17/counts_pg18 files to encrypted off-node object storage and record destination URI + checksums.
   ```
3. **Verify restore drill**: Confirm at least one off-node PG 18.7 restore drill succeeded from a recent `pg_all_databases_*.sql.gz` archive.
4. **Optional stale `.tmp` cleanup (separate approved maintenance step)**: Remove orphaned `*.sql.gz.tmp` files older than 1 day on `postgresql-backup-data`, and optionally extend `services/prod-k3s-v6/postgresql-prod/backup-cronjob.yaml` to prune `*.sql.gz.tmp -mtime +1`.
5. **Decommission PVC (ONLY after steps 1–3 pass and written approval is recorded)**:
   ```bash
   # Confirm PG 17 StatefulSet has 0 replicas and no pods mount data-postgresql-postgresql-0
   kubectl -n postgresql-prod get sts postgresql-postgresql -o jsonpath='{.spec.replicas}{"\n"}'
   kubectl -n postgresql-prod get pvc data-postgresql-postgresql-0
   # Delete PVC first (with Retain reclaimPolicy, backing directory remains until separately removed)
   # kubectl -n postgresql-prod delete pvc data-postgresql-postgresql-0
   # Archive/remove the backing directory under /data/k3s/storage only after confirming PV Released state.
   ```

## 4. `CORE_V1_POSTGRES_ENABLED` Readiness — Keep Unset / `false`

- **GitOps state (`services/prod-k3s-v6/web-saas-prod/helmrelease.yaml`)**: `CORE_V1_POSTGRES_ENABLED` is **absent** (not declared anywhere in `shipyard-platform/gitops`).
- **Live pod state (`web-saas-billing-primary`)**: **UNSET** (absent from direct env, live pod env, `billing-db-runtime-primary`, and `web-saas-secrets-primary`).
- **Code default (`shipyard-kit/billing-service/internal/config/config.go:232`)**: `parseBoolEnv("CORE_V1_POSTGRES_ENABLED", false)`.
- **Decision**: **No change needed now.** Keep unset/`false` until explicitly approved to flip per `shipyard-kit/billing-service/docs/migrations/core-v1-enablement-runbook.md`.
- **Future unapplied canary diff** (for when approval is granted):

```diff
--- a/services/prod-k3s-v6/web-saas-prod/helmrelease.yaml
+++ b/services/prod-k3s-v6/web-saas-prod/helmrelease.yaml
@@ -366,6 +366,7 @@ spec:
           BILLING_INGEST_MODE: push
           DEFAULT_REGION: jp
           ARREARS_SUSPEND_THRESHOLD: "72h"
+          CORE_V1_POSTGRES_ENABLED: "true"
```

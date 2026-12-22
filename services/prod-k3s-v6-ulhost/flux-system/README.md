# `prod-k3s-v6-ulhost` Flux Controller 2c4g Tuning

Declarative Server-Side Apply (SSA) partial `Deployment` manifests for the externally
bootstrapped `flux-system` controllers on `prod-k3s-v6-ulhost` (2 vCPU / 3.9 GiB RAM).

## Conservative Resource Budget

| Controller | Memory Request | Memory Limit | `GOMEMLIMIT` | `% of Limit` | CPU Req / Lim |
| --- | --- | --- | --- | --- | --- |
| `source-controller` | `128Mi` | `256Mi` | `200MiB` | `~78%` | `50m` / `500m` |
| `kustomize-controller` | `128Mi` | `320Mi` | `256MiB` | `80%` | `50m` / `500m` |
| `helm-controller` | `128Mi` | `320Mi` | `256MiB` | `80%` | `50m` / `500m` |
| **Total** | **`384Mi`** | **`896Mi`** | **`712MiB`** | — | `150m` / `1500m` |

## Safety Constraints

1. **No fabricated `gotk-components.yaml`**: Live `flux-system` was bootstrapped externally;
   this directory does not pin or overwrite Flux image tags or CRDs.
2. **`prune: false` is mandatory** on `Kustomization/flux-system-tuning` so Flux can never
   delete its own controller Deployments.
3. **`--concurrent=2` caveat**: Container `args` is intentionally omitted from the partial
   SSA manifests because Kubernetes treats `args` as an atomic list replacement—setting only
   `--concurrent=2` would wipe required live flags (`--events-addr`, `--watch-all-namespaces`,
   `--storage-path`, etc.). Inspect live `args` first, then apply `--concurrent=2` via a
   flag-preserving JSON6902 patch or after adopting `gotk-components.yaml`.
4. **Starts suspended (`suspend: true`)**: Validate with server-side dry-run against the
   live cluster before flipping `suspend: false` in
   `environments/clusters/prod-k3s-v6-ulhost/flux-system-tuning-kustomization.yaml`.

## Pre-Activation Verification (Run on Admin Host)

```bash
# 1. Confirm live container names ("manager") and existing args
kubectl -n flux-system get deploy source-controller kustomize-controller helm-controller \
  -o custom-columns='NAME:.metadata.name,CONTAINER:.spec.template.spec.containers[*].name,ARGS:.spec.template.spec.containers[*].args'

# 2. Server-side dry-run (verifies SSA field merge without mutating cluster)
kubectl apply --server-side --dry-run=server \
  --field-manager=kustomize-controller \
  -k services/prod-k3s-v6-ulhost/flux-system

# 3. Optional after inspecting live args: inspect/replace existing --concurrent flag safely
#    (do NOT replace the entire args array blindly)
```

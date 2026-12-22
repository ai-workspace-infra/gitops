# `prod-k3s-v6-ulhost` Flux Controller 2c4g Tuning

Declarative strategic-merge patch snippets for the externally bootstrapped
`flux-system` controllers on `prod-k3s-v6-ulhost` (2 vCPU / 3.9 GiB RAM).

## Conservative Resource Budget

| Controller | Memory Request | Memory Limit | `GOMEMLIMIT` | `% of Limit` | CPU Req / Lim |
| --- | --- | --- | --- | --- | --- |
| `source-controller` | `128Mi` | `256Mi` | `200MiB` | `~78%` | `50m` / `500m` |
| `kustomize-controller` | `128Mi` | `320Mi` | `256MiB` | `80%` | `50m` / `500m` |
| `helm-controller` | `128Mi` | `320Mi` | `256MiB` | `80%` | `50m` / `500m` |
| **Total** | **`384Mi`** | **`896Mi`** | **`712MiB`** | — | `150m` / `1500m` |

## Safety Constraints & Known Caveats

1. **No fabricated `gotk-components.yaml`**: Live `flux-system` was bootstrapped externally;
   this directory does not pin or overwrite Flux image tags or CRDs.
2. **Do NOT enable bare partial `Deployment` SSA directly**: These `patch-*.yaml` files
   intentionally omit `spec.selector` and `containers[0].image` to avoid fabricating live
   values. Submitting bare partial `apps/v1 Deployment` objects directly via Flux SSA
   typically fails Kubernetes OpenAPI/schema validation (`required value`).
3. **Field-manager ownership conflict**: External `flux bootstrap` / `flux install` owns
   `resources` and `env` under a different field manager. Reconciling via
   `kustomize-controller` SSA without `force: true` or adopting the exported
   `gotk-components.yaml` will hit field-manager conflicts on first apply.
4. **`prune: false` is mandatory** on `Kustomization/flux-system-tuning` so Flux can never
   delete its own controller Deployments.
5. **`--concurrent=2` caveat**: Container `args` is intentionally omitted from the patch
   snippets because Kubernetes treats `args` as an atomic list replacement—setting only
   `--concurrent=2` would wipe required live flags (`--events-addr`, `--watch-all-namespaces`,
   `--storage-path`, etc.). Inspect live `args` first, then apply `--concurrent=2` via a
   flag-preserving JSON6902 patch or after adopting `gotk-components.yaml`.
6. **Stays `suspend: true`** in `environments/clusters/prod-k3s-v6-ulhost/flux-system-tuning-kustomization.yaml`
   until the live `gotk-components.yaml` is exported into GitOps and `kustomization.yaml` is
   switched from `resources:` to `patches:`.

## Safe Operator Workflows (Run on Admin Host)

### Option 1: Immediate Strategic-Merge Patch (No `gotk-components.yaml` Required)

```bash
# 1. Confirm live container names ("manager") and existing args
kubectl -n flux-system get deploy source-controller kustomize-controller helm-controller \
  -o custom-columns='NAME:.metadata.name,CONTAINER:.spec.template.spec.containers[*].name,ARGS:.spec.template.spec.containers[*].args'

# 2. Dry-run strategic-merge patches safely
for c in source-controller kustomize-controller helm-controller; do
  kubectl -n flux-system patch deploy "$c" --type=strategic --dry-run=server \
    --patch-file "services/prod-k3s-v6-ulhost/flux-system/patch-${c}.yaml"
done

# 3. Apply after verifying dry-run output
for c in source-controller kustomize-controller helm-controller; do
  kubectl -n flux-system patch deploy "$c" --type=strategic \
    --patch-file "services/prod-k3s-v6-ulhost/flux-system/patch-${c}.yaml"
done
```

### Option 2: Adopt Self-Managed `flux-system` in GitOps (Recommended Long-Term)

1. Export the exact running `gotk-components.yaml` (matching live Flux version/CRDs).
2. Switch `services/prod-k3s-v6-ulhost/flux-system/kustomization.yaml` to list
   `gotk-components.yaml` under `resources:` and `patch-*.yaml` under `patches:`.
3. Verify `kubectl kustomize` and server-side dry-run (`--dry-run=server`), keeping
   `prune: false` and reviewing field-manager ownership before flipping `suspend: false`.

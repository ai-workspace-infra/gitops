# openmausbot-sit

Self-hosted [OpenMausBot](https://github.com/milind-soni/OpenMausBot) server on
`sit-k3s-v6` (namespace `openmausbot-sit`).

```text
https://mausbot.svc.plus  (Traefik IngressRoute, TLS secret shared-observability-tls)
  \-- /hooks/*  -> openmausbot:8800
  \-- /         -> openmausbot:8799
```

This is a capacity-constrained trial on a shared 8 GiB SIT node that already
runs the platform stack plus host-level desktop / AI gateway / QMD services.
Requests are 250m CPU / 2Gi memory and limits are 2 CPU / 3Gi, with
`OMB_TURNS_MAX_RUNNING=2`. Confirm allocatable memory before merge or first
reconcile.

- Image is pinned to `ghcr.io/milind-soni/openmausbot:v0.1.187` by digest.
- Persistent state is a 20Gi `local-path` RWO PVC mounted at `/data`.
- The Deployment uses `Recreate` so the PVC is never attached to two pods.
- No privileged mode, no Docker socket, no Local VM computer use.
- Auth is OpenMausBot's own pairing (or optional email sign-in via Vault).
  Do not hook `accounts.svc.plus` SSO. Do not take `desktop`, `ai`, `qmd`,
  or `mcp` hostnames.
- ExternalDNS annotations are omitted until the backend is healthy.
- Secrets: see `SECRETS.md`. IngressRoute lives in the Contabo overlay so it
  is applied with this unit (the live `ingress-sit-config` source is still
  pinned to an older tag).

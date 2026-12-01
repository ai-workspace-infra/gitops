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

## Role in the sit-k3s-v6 trio

`mausbot.svc.plus` is one of three **independent** public entries (see
[`../README-xworkmate-trio.md`](../README-xworkmate-trio.md)). It is not an
alias of `ai-desktop.svc.plus` or `bridge.svc.plus`, and those hosts must not
reverse-proxy here.

This entry is the later remote-robot target for **dsh-dbot class** DeepSeek
Harness plugins. Verified on 2026-12-01: there is no npm package named
`dsh-dbot`. The class includes `ds-bot` (Fei-Craft/DS-Bot, current 0.4.3;
legacy package name `dsh-bot`, plugin id `bot`) and community relatives such
as `dsh-bot-team`. dsh-market (`dshmarket`) and official deepseek-harness do
not ship a built-in OpenMausBot connector; `ds-bot` only mentions OpenMausBot
as design inspiration. This round lands the entry and the link contract, and
does not switch the production console to this robot.

Documented OpenMausBot link (Bot API, no secrets in Git):

```text
POST https://mausbot.svc.plus/hooks/api/bots/<botId>/messages
Authorization: Bearer <bot-api-key>
```

Pairing / CLI uses `openmausbot pair` or `openmausbot connect` against
`https://mausbot.svc.plus`. Auth remains OpenMausBot pairing; Accounts SSO is
still not wired (gap recorded in the trio README).

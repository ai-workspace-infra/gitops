# xworkmate-bridge-sit

SIT 独立 Bridge 实例，公开入口 **`https://bridge.svc.plus`**。

这不是现网 `xworkmate-bridge.svc.plus` / `cn-xworkmate-bridge.svc.plus` / `internal-xworkmate-bridge.svc.plus`。禁止把本单元的镜像、路由或 `BRIDGE_ROUTER_TYPE` 推到那些现网入口。

- 官方仓：https://github.com/shipyard-products/xworkmate-bridge
- 镜像钉死：`ghcr.io/shipyard-products/xworkmate-bridge:62e8ac879fa81aa305a3d86d64429c81617dfd09@sha256:c169c56cc50414ccd47dd930605b3b122294f88e5456e6d86ced84d4c67ec4ed`（GitHub Packages 上 2026-10-24 的 `daily-build-2026.10.24-r2` / commit `d128940`，即 #40 workspace gateway）。2026-12-01 的 `runtime-0922129732f7`（#41，官方 DSH ACP 路由）只有 linux/darwin 二进制，没有同期 GHCR 标签，故本单元不在 Deployment 里设置 `BRIDGE_ROUTER_TYPE`。
- 监听：`ACP_LISTEN_ADDR=0.0.0.0:8787`（覆盖镜像默认的 `127.0.0.1`，否则 Ingress 达不到）。
- 探活：`/api/ping`
- 资源：requests `50m` / `128Mi`，limits `250m` / `256Mi`
- Accounts：`BRIDGE_ACCOUNTS_INTROSPECTION_URL` 与 `BRIDGE_ACCOUNTS_SESSION_API_URL` 为 `https://accounts.svc.plus`。服务令牌见 `SECRETS.md`，键为 optional。
- IngressRoute 在 Contabo overlay；无 ExternalDNS。TLS 复用 `shared-observability-tls`。

三件套总说明见 [`../README-xworkmate-trio.md`](../README-xworkmate-trio.md)。

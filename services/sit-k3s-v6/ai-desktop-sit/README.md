# ai-desktop-sit

本三件套的 xworkmate-remote-desktop **独立公开入口**：`https://ai-desktop.svc.plus`。

- 官方仓：https://github.com/shipyard-products/xworkmate-remote-desktop（不以 playbooks `webrtc_desktop_bridge` 默认值里的旧仓 `ai-workspace-lab/xworkmate-remote-desktop` 为准）。
- **不要**占用、改写或拆掉已在线的 `desktop.svc.plus`（WebRTC）和 `rdm.svc.plus`（管理端）。那两个入口保持原样。
- 这不是 `mausbot.svc.plus` 的别名，Ingress 不反代到 OpenMausBot。
- 本单元只声明 Traefik IngressRoute、ClusterIP Service（无 selector）和 EndpointSlice。后端合同与已有 `qmd.svc.plus` 相同：节点 CNI 桥 `10.42.0.1`，端口 **8091**（刻意避开现有桌面使用的 8090）。`10.42.0.1` 不是公网地址，已在本仓库 `qmd-hub` 清单中声明为 sit-k3s-v6 的 cni0。
- 因节点内存紧张（见 [`../README-xworkmate-trio.md`](../README-xworkmate-trio.md)），本 PR **不**在集群内再部署一套 X11 + WebRTC 采集。宿主机上按官方仓启动第二个 `xworkmate-remote-desktop` 进程、绑定 `10.42.0.1:8091`、并沿用 Accounts session / Bearer，由 Playbooks owner 在现场只读确认余量后执行。启用前不要加 ExternalDNS。
- 后端起来后，探活为 `GET /healthz`；智能体 API 为 `/api/v1/desktop/*`（Bearer）；人类页面为 `/`。

# sit-k3s-v6 XWorkmate 三件套（独立公开入口）

本目录把三件**独立服务**声明在 `sit-k3s-v6` 上，三个公开入口互不合并、互不反代：

| 公开入口 | 服务 | GitOps 单元 |
| --- | --- | --- |
| `https://mausbot.svc.plus` | OpenMausBot（官方镜像 `ghcr.io/milind-soni/openmausbot:v0.1.187`） | `openmausbot-sit` |
| `https://ai-desktop.svc.plus` | xworkmate-remote-desktop（官方仓 `shipyard-products/xworkmate-remote-desktop`） | `ai-desktop-sit` |
| `https://bridge.svc.plus` | xworkmate-bridge（官方仓 `shipyard-products/xworkmate-bridge`）的 **SIT 新实例** | `xworkmate-bridge-sit` |

不要把 `ai-desktop.svc.plus` 或 `bridge.svc.plus` 做成 `mausbot.svc.plus` 的别名或 HTTP 反代。不要占用或替换现网 `xworkmate-bridge.svc.plus`、`cn-xworkmate-bridge.svc.plus`、`internal-xworkmate-bridge.svc.plus`。不要拆掉或占用已在线的 `desktop.svc.plus` / `rdm.svc.plus`。本清单不加 ExternalDNS annotation / `external-dns` 标签，合并后也不会自动写 DNS。不要切换现网 `BRIDGE_ROUTER_TYPE`。

## 装配关系（只按仓库已有 API）

- **三个 IngressRoute 各自终结 TLS**（`ingress-sit` 的 `shared-observability-tls`），按 `Host()` 把流量送到对应后端。
- **OpenMausBot** 是机器人会话层。后续作为 **dsh-dbot 类插件**链接的远程机器人目标，入口仍是 `https://mausbot.svc.plus`。已核对（2026-12-01）：
  - npm 上**没有**名为 `dsh-dbot` 的包。
  - 同类已核实的插件名称包括：`ds-bot`（[Fei-Craft/DS-Bot](https://github.com/Fei-Craft/DS-Bot)，当前 0.4.3；早期包名 `dsh-bot`，插件 id 都是 `bot`，升级须先卸旧包）、以及社区中的 `dsh-bot`、`dsh-bot-team`、`@zzzpyyy/dsh-bot` 等同族插件。它们是 DSH 里的长期 Bot 团队插件，不是官方 DeepSeek 产品。
  - [dsh-market](https://github.com/dsh-market/dsh-market) 是市场本身（包名 `dshmarket`），不提供指向 OpenMausBot 的内置连接器。官方 `deepseek-harness` 源码中未找到名为 `dsh-dbot` 的插件，也没有把 OpenMausBot 登记为远程机器人的内置配置项。`ds-bot` 的 README 仅在致谢里提到 OpenMausBot 的群聊/@ 提及设计，**不是**对接实现。
  - 因此本轮只落地入口与链接说明，不把生产控制台切到这个远程机器人。插件侧若要链接，应使用 OpenMausBot 自己的 [Bot API](https://github.com/milind-soni/OpenMausBot/blob/main/docs/bot-api.md)：`POST https://mausbot.svc.plus/hooks/api/bots/<botId>/messages`（`Authorization: Bearer <bot-api-key>`；`/hooks/*` 已由 IngressRoute 转到 8800）。配对与 CLI 则是 `openmausbot pair` / `openmausbot connect`，目标服务器为 `https://mausbot.svc.plus`。密钥不得写入 Git。
- **ai-desktop.svc.plus** 是本三件套的 XRD 独立入口，与已在线的 `desktop.svc.plus`（WebRTC）和 `rdm.svc.plus`（管理端）区分。官方实现仓是 [`shipyard-products/xworkmate-remote-desktop`](https://github.com/shipyard-products/xworkmate-remote-desktop)。playbooks 角色 `webrtc_desktop_bridge` 的默认仓库仍写着旧地址 `ai-workspace-lab/xworkmate-remote-desktop`，本清单不以该旧仓为准。智能体侧官方 API 是 `/healthz` 与 `/api/v1/desktop/*`（需 Bearer），人类 WebRTC 在 `/`。本 PR **不**在集群里再跑第二套 X11/WebRTC 采集（见下方内存）；只声明 IngressRoute / Service / EndpointSlice 合同：Traefik 将 `ai-desktop.svc.plus` 转到节点 CNI 桥 `10.42.0.1:8091`（与已有 `qmd.svc.plus` → `10.42.0.1:8182` 相同模式，不是公网地址）。已有桌面继续听 `desktop.svc.plus` 使用的既有端口，本单元不改那条路由。宿主机上按官方仓启动第二个 XRD 进程并绑定 `10.42.0.1:8091`，归 Playbooks owner，且须先完成现场只读内存核对后再启用。
- **bridge.svc.plus** 是本三件套的 SIT Bridge 控制面，独立于现网 Bridge。官方仓 [`shipyard-products/xworkmate-bridge`](https://github.com/shipyard-products/xworkmate-bridge)。认证对齐 Accounts：`BRIDGE_ACCOUNTS_INTROSPECTION_URL` / `BRIDGE_ACCOUNTS_SESSION_API_URL` 指向 `https://accounts.svc.plus`；服务令牌走 Vault ExternalSecret（可选，未就绪时 Pod 仍可启动）。SIT 容器钉的是目前 GHCR 上已发布的镜像（`d128940` / `daily-build-2026.10.24-r2` digest，见单元 README）。含官方 ACP `BRIDGE_ROUTER_TYPE=dsh` 的 `runtime-0922129732f7`（#41）当前只有二进制发布、没有对应容器，因此本 Deployment **不**设置 `BRIDGE_ROUTER_TYPE`，以免在旧镜像上误配；也绝不改现网 Bridge 的路由类型。

## 认证缺口

- OpenMausBot（#1047 原约定）使用自身配对 / 可选邮件登录，**本轮不接** `accounts.svc.plus` SSO。
- SIT Bridge 已声明 Accounts 内省 URL，Vault JWT/KV 仍待 Playbooks 身份负责人配置。
- 已有 `desktop.svc.plus` 已对接 Accounts；新的 `ai-desktop.svc.plus` 后端进程起来后应沿用 XRD 官方的 Accounts session / Bearer 模式，不在 Ingress 上另做一套错误的 forwardAuth。

## 内存（合并前核对）

本环境没有 sit-k3s-v6 的 kube context，`infra-mcp-sit` 连接器不可用，因此**没有**节点 Allocatable 的现场读数。按本分支 GitOps 声明汇总（含尚未合并的 OpenMausBot 试验单元）：

- 已声明的集群内 **requests 约 3.5 Gi**，**limits 约 7.83 Gi**（OpenMausBot 单独为 request 2 Gi / limit 3 Gi）。
- 去掉 OpenMausBot 后约为 requests 1.5 Gi / limits 4.83 Gi。
- #1047 已说明该节点约 **8 GiB** 共享单节点，宿主机上还有 AI 桌面、聚合网关、QMD 等，不在上述 K8s 数字里。

因此本 PR：保持 OpenMausBot 缩水配额（`OMB_TURNS_MAX_RUNNING=2`，2 Gi / 3 Gi）；SIT Bridge 使用 128 Mi / 256 Mi；**不**把第二套 XRD 编码器放进集群。若现场只读发现余量不足以同时放下 OpenMausBot 3 Gi limit 与安全水位，应先暂停对该单元对账，而不是再叠加桌面进程。

## Flux

三个单元的 GitRepository 暂时跟随 `main`（与 #1047 的 `openmausbot-sit-config` 相同原因：路径不在 `sit-k3s-v6-contabo-r29` 标签里）。下次切 `sit-k3s-v6-contabo-r*` 后应去掉跟随 `main` 的特例，改与其他子源一起钉标签。

# PROD-K3S-V6 可观测性与商业服务控制手册

本目录纳管 `prod-k3s-v6` 生产集群的可观测性栈，包含权威源 VictoriaMetrics 自建体系与观测云（Guance Cloud）香港商业版数据上报。

---

## 一、双集群版本分流规范

| 集群环境 | 观测云空间版本 | Vault KV v2 权威路径 | 目标网关域名 | 计费与配额策略 |
| :--- | :--- | :--- | :--- | :--- |
| **SIT (`sit-k3s-v6`)** | 香港商业版 (cn6) | `kv/data/observability/datakit/hk-commercial` | `https://cn6-openway.guance.com` | SIT 指标上报到指定香港商业空间 |
| **PROD (`prod-k3s-v6`)** | 香港商业版 (cn6) | `kv/data/observability/datakit/hk-commercial` | `https://cn6-openway.guance.com` | PROD 指标上报到指定香港商业空间 |

---

## 二、GitOps 商业服务启停控制契约

商业 SaaS 服务伴随数据吞吐量计费。通过 GitOps 声明式管理，运维团队拥有三层精准启停与熔断机制：

### 1. 正常运行
- `datakit-helmrelease.yaml`：`spec.suspend: false`；
- `kustomization.yaml`：包含 `datakit-helmrelease.yaml`；
- `datakit-vault-secret.yaml`：`remoteRef.key: observability/datakit/hk-commercial`。

### 2. 停用采集器

#### 级别 1：紧急止损 / 物理卸载（立即截断商业计费）
- **操作**：在 `kustomization.yaml` 中注释或删除 `datakit-helmrelease.yaml`：
  ```yaml
  resources:
    - datakit-vault-secret.yaml
    - datakit-helmrepository.yaml
    # - datakit-helmrelease.yaml   # <--- 注释此行
  ```
- **效果**：Flux 剪除该 HelmRelease 后，由 Helm 控制器卸载采集器；须检查实际运行状态和云端写入停止情况。

#### 级别 2：调整凭据来源
- 当前约定 PROD 与 SIT 统一使用香港商业版 `observability/datakit/hk-commercial`（`https://cn6-openway.guance.com`）。若需变更，由凭据所有者确认后更新声明，并验收采集器及云端数据。

#### 级别 3：静默保持 / 临时暂停同步
- **操作**：修改 `datakit-helmrelease.yaml` 中的 `spec.suspend: true`。
- **效果**：FluxCD 暂停对该组件的自动对账；已运行的采集器继续运行和上报。

---

## 三、已知声明与运行时漂移（待实机确认）

> 以下条目需要实时集群 `kubectl`/Vault/上游 Registry 确认后方可变更声明，切勿在未验证前盲改：

1. **`observability-agent` 与 `otelcol-lite` 漂移**：
   - `environments/clusters/prod-k3s-v6/observability-kustomization.yaml` 设置 `prune: false` 并指向 `./services/prod-k3s-v6/observability-prod`（声明启用 `vmagent` 与 `blackboxExporter`，且 `remoteWrite.url` 指向 `https://observability.svc.plus/ingest/metrics/api/v1/write`；同时 `observability-ingest-route.yaml` 已从 `main` 移除）。
   - `otelcol-lite`（`observability-otel-collector`）实际声明在 `./services/prod-k3s-v6-ulhost/observability-prod/`；需实机确认 `kubectl -n flux-system get kustomization observability-prod -o yaml` 与 `kubectl -n observability-prod get deploy,ds,pod` 后决定是否切换目录或清理遗留负载。
   - 未变更 `agent-release.yaml`，因 `tests/test_v6_observability_agent_probes.py` 契约仍要求 `vmagent.enabled: true` 与 `blackboxExporter.enabled: true`。
2. **Flagger `-metrics-server` 指向已暂停的 VictoriaMetrics**：
   - `services/prod-k3s-v6/web-saas-prod/helmrelease.yaml` 的 `flagger.metricsServer` 仍指向 `http://observability-observability-stack-victoria-metrics.observability-prod:8428`，但本目录 `helmrelease.yaml` 为 `spec.suspend: true`。当前 4 个 `Canary` 对象仅依赖 webhook 探测；变更前需确认 `web-saas-fullstack` chart 对空/缺省 `metricsServer` 的渲染行为。
3. **Flux 控制器与 `metrics-server` 资源限制及高重启次数**：
   - `source-controller`/`helm-controller`/`kustomize-controller` 与 `kube-system/metrics-server` 不在本仓 `gitops` 声明内（由集群 bootstrap / Playbooks 管理），需结合节点内存水位与 Pod `lastState.terminated` 证据在 bootstrap 归属仓处置。
4. **未固定 Digest 与过期签名密钥过渡窗口**：
   - `services/prod-k3s-v6/ingress-prod/fluxgate-helmrelease.yaml`（`fluxgate:main`、`pullPolicy: Always`）与 `services/prod-k3s-v6/web-saas-prod/cloudflared-pg-tunnel.yaml`（`cloudflared:2025.2.0`）需从上游 Registry 查询真实 `@sha256` digest 后固定，禁止编造 digest。
   - `services/prod-k3s-v6/web-saas-prod/helmrelease.yaml` 中 `XCONNECT_OVERLAY_PREVIOUS_SIGNING_NOT_AFTER: "2026-12-03T00:00:00Z"` 已过期，移除前需确认线上无存量客户端依赖 `zero-signing-current` 且新签名密钥已生效。

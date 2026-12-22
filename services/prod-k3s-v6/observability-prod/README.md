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

1. **`observability-agent` 与 `otelcol-lite` 已决策单轨收敛至 `obs-ingest`**：
   - `environments/clusters/prod-k3s-v6/observability-kustomization.yaml` 已切换至 `./services/prod-k3s-v6-ulhost/observability-prod`（仅保留 `otelcol-lite` -> `https://obs-ingest.svc.plus/ingest/otlp`，`vmagent.enabled: false`，`prune: false` 保护现有 `otel-collector-queue` PVC）。
   - 本目录（`services/prod-k3s-v6/observability-prod/`）中的旧版 `vector-logs` / `victoria-metrics` / `vmauth` / `grafana` 声明已标记为废弃，待实机确认无残留负载且同步迁移 `tests/test_v6_observability_agent_probes.py` / `tests/test_v6_observability_dataflow.py` 后物理删除。
2. **Flagger `-metrics-server` 已切换至 `obs-ingest`**：
   - `services/prod-k3s-v6/web-saas-prod/helmrelease.yaml` 的 `flagger.metricsServer` 已于 `#1256` 指向 `https://obs-ingest.svc.plus/vmetrics`。
3. **Flux 控制器与 `metrics-server` 资源限制及高重启次数**：
   - `source-controller`/`helm-controller`/`kustomize-controller` 与 `kube-system/metrics-server` 不在本仓 `gitops` 声明内（由集群 bootstrap / Playbooks 管理），需结合节点内存水位与 Pod `lastState.terminated` 证据在 bootstrap 归属仓处置。
4. **已于 `main` 闭环的历史漂移项（参考）**：
   - `services/prod-k3s-v6/ingress-prod/fluxgate-helmrelease.yaml`（`fluxgate:main`、`pullPolicy: IfNotPresent`）与 `services/prod-k3s-v6/web-saas-prod/cloudflared-pg-tunnel.yaml`（`cloudflared:2025.2.0`）已于 `#1255` 固定不可变 `@sha256` digest。
   - `services/prod-k3s-v6/web-saas-prod/helmrelease.yaml` 中已过期的 `XCONNECT_OVERLAY_PREVIOUS_SIGNING_NOT_AFTER` 过渡窗口已于 `#1254` 移除。

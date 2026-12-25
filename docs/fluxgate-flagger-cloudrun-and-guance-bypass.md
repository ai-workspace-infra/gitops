# FluxGate + Flagger Canary + Cloud Run 弹性发布与观测云旁路验证手册

适用集群：`prod-k3s-v6`（单节点 `2 vCPU / 3.8Gi RAM`，可用内存约 `701Mi`，Limit 超卖率 `126.6%`）  
配套模板：`services/prod-k3s-v6/web-saas-prod/guance-bypass-configmap.example.yaml`（默认未挂载，不影响现网）

---

## 1. FluxGate + Flagger Canary + Cloud Run Mode A 端到端流程

1. **不可变镜像分发**：由 `shipyard-kit/distribution`（`catalog/canary-images.yaml` / `mirror-canary-image.yml`）将 `ghcr.io/shipyard-kit/<svc>:sha-...` 同步至 `asia-northeast1-docker.pkg.dev/xworktech/serverless/<svc>`（严禁 `:latest`）。
2. **Mode A 弹性预晋级实例**：调用 `shipyard-kit/.github/.github/workflows/reusable-canary-offload.yml` 部署 `canary-<svc>-<shortid>`（`minScale=0`, `maxScale=1`, `DB_MAX_OPEN_CONNS=2`, `DB_MAX_IDLE_CONNS=1`）。
   - `billing-service` 使用 `BILLING_INGEST_MODE=disabled`（已原生支持，自动关闭 exporter pull、snapshot push 与后台 FinOps/欠费暂停 syncer）。
3. **无副作用六大链路探测**：运行 `templates/flagger/six-chain-canary-checks.yaml`（仅 `200`/`400`/`401` 只读或 fail-closed 探针）。
4. **发布成功彻底清理灰度副本**：
   - `reusable-canary-offload.yml` 默认 `cleanup_after_probe: true`，探针完成后立即删除 Cloud Run 临时服务并执行 `gcloud run services describe` 二次确认不存在。
   - 若因保留观察窗传了 `cleanup_after_probe: false`，可通过 `canary-offload-reaper.yml`（`service_filter=canary-<svc>-<shortid>`, `force_immediate=true`, `dry_run=false`）在晋级后立即清理，或由 `*/15` cron 与 `90m` 硬上限兜底回收。

---

## 2. 双平面发布后清理验收（Dual-Plane Cleanup Check）

晋级完成后，导出集群与 Cloud Run 只读快照并执行 `shipyard-kit/.github/scripts/verify_canary_cleanup.py`：

```bash
kubectl -n web-saas-prod get canary -o json > /tmp/canaries.json
kubectl -n web-saas-prod get deploy -o json > /tmp/deployments.json
gcloud run services list --project=xworktech --region=asia-northeast1 --format=json > /tmp/cloudrun.json

python3 scripts/verify_canary_cleanup.py \
  --canaries-json /tmp/canaries.json \
  --deployments-json /tmp/deployments.json \
  --cloudrun-services-json /tmp/cloudrun.json \
  --released-service billing \
  --released-sha <shortsha>
```

通过条件（退出码 `0`）：
- `Canary.status.phase == "Succeeded"` 且 `status.canaryWeight == 0`；
- 目标 `Deployment` 的 `spec.replicas == 0` 且 `status.readyReplicas == 0`（确认 `prod-k3s-v6` 无残留 Surge Pod）；
- 目标服务/SHA 对应的 Cloud Run `canary-*`（`managed-by=canary-offloader`）已彻底消失，且无超期/孤儿实例。

> **FluxGate Phase 2（Mode B）可选片段（当前不启用）**：若未来在 Hyperdrive/PgBouncer 稳定后启用线上加权灰度，在 `fluxgate-helmrelease.yaml` 中添加 `hybrid_proxy` 上游时必须保持默认 `weight 0`、沿用 `connect_timeout 1500ms` / `read_timeout 5000ms` / `fallback_on_status 429 500 501 502 503 504 522 524`，并继续将 `@agent_origin_only`（SSE/心跳/注册）钉死在集群内 Go 服务。删除临时实例前必须确认边缘权重已归 `0%`。

---

## 3. 观测云（Guance）旁路验证流程（RUM + `@cloudcare/gfeature-web` 零硬编码）

`prod-k3s-v6` 当前 `observability-prod/datakit` 为 `0/0`，推荐通过 **Public OpenWay**（`site` + `clientToken` + `applicationId`）以旁路模式接入，不引入强制 npm 依赖，不改动构建镜像：

1. **基线验证（默认关闭）**：确认未设置 `GUANCE_BYPASS_ENABLED=true` 时，浏览器 Network 面板对 `static.guance.com` / DataWay **零请求**，`window.__SHIPYARD_GUANCE_BYPASS__` 为 `undefined`。
2. **注入运行时配置**：
   - 预晋级 Cloud Run：临时注入 `GUANCE_BYPASS_ENABLED=true`、`GUANCE_CANARY_LANE=mode-a-<shortsha>` 及对应 Secret Manager 凭据；
   - `prod-k3s-v6` 集群：将凭据写入 Vault `kv/prod/observability/guance-rum`，参考 `guance-bypass-configmap.example.yaml` 挂载 `envFrom`。
3. **浏览器旁路核验**：
   - 访问非 `/email*` 页面，在 DevTools Console 检查：
     - `window.__SHIPYARD_GUANCE_BYPASS__.status`（仅含脱敏元数据，不含 `clientToken` / `applicationId`）；
     - `await window.__SHIPYARD_GUANCE_BYPASS__.evaluateFlag('<flag_key>', false, { targetingKey: 'smoke-user' })`（返回 `remote_ofrep` 或 `openfeature_bridge`；网络中断时自动 fail-open 返回默认值）。
   - 在观测云 RUM Action Explorer 核对 `gfeature_flag_evaluation` 事件与 `canary_lane` 标签。
4. **回退与关闭**：将 `GUANCE_BYPASS_ENABLED` 置回 `"false"`（或移除 `envFrom`）并重启/清理临时 Cloud Run 实例即可恢复零外部请求状态。

# xworkmate-bridge-sit secrets

Vault 路径占位：`kv/sit/xworkmate-bridge-sit/runtime`。秘密值不得进入 Git。

| Secret 键 | Vault property | 用途 |
| --- | --- | --- |
| `BRIDGE_ACCOUNTS_SERVICE_TOKEN` | `bridge_accounts_service_token` | 调用 Accounts 内省时的服务令牌；可选。未配置时 Deployment 仍启动。 |

Playbooks 身份负责人需在目标集群 issuer 上配置 JWT 角色后，本 ExternalSecret 才会 Ready。Flux 单元 `wait: false`。

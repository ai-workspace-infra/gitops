# openmausbot-sit secrets

No Secret values live in Git. `vault-secrets.yaml` declares an ExternalSecret
that syncs optional runtime keys from Vault. Deployments reference
`openmausbot-runtime` with `optional: true`, so the pod can start before the
KV path, ACL policy and JWT role are provisioned.

These contracts are placeholders until the Vault owner creates the path and
the Playbooks identity owner configures the cluster JWT role against this
target's K3s issuer. Flux does not install Vault roles.

## Vault-synced secrets (External Secrets)

Vault path (API `kv/data/...`) and fields:

| Vault path | Fields | Owner |
| --- | --- | --- |
| `kv/sit/openmausbot/runtime` | `omb_license_key`, `omb_signin_smtp_url`, `omb_signin_smtp_from`, `omb_signin_emails`, `omb_signin_member_emails` | OpenMausBot only |

They land in one ExternalSecret/Secret, `openmausbot-runtime`:

| Secret key | ← Vault field | Used by |
| --- | --- | --- |
| `OMB_LICENSE_KEY` | `kv/sit/openmausbot/runtime#omb_license_key` | env `OMB_LICENSE_KEY` (optional) |
| `OMB_SIGNIN_SMTP_URL` | `kv/sit/openmausbot/runtime#omb_signin_smtp_url` | env `OMB_SIGNIN_SMTP_URL` (optional) |
| `OMB_SIGNIN_SMTP_FROM` | `kv/sit/openmausbot/runtime#omb_signin_smtp_from` | env `OMB_SIGNIN_SMTP_FROM` (optional) |
| `OMB_SIGNIN_EMAILS` | `kv/sit/openmausbot/runtime#omb_signin_emails` | env `OMB_SIGNIN_EMAILS` (optional) |
| `OMB_SIGNIN_MEMBER_EMAILS` | `kv/sit/openmausbot/runtime#omb_signin_member_emails` | env `OMB_SIGNIN_MEMBER_EMAILS` (optional) |

Engine CLI sign-ins (Claude / Codex / Grok, etc.) stay in the `/data` PVC after
an operator with exec rights signs them in. They are not stored in Vault or Git.

Identity (base): `security/vault/workload-identities/sit-k3s-v6-openmausbot-reader.yaml`,
policy `openmausbot-reader`.

Contabo overlay remaps the SecretStore JWT mount to `jwt-sit-k3s-v6-contabo-vps`
and role `sit-k3s-v6-contabo-vps-openmausbot-reader` (see
`security/vault/workload-identities/sit-k3s-v6-contabo-vps-openmausbot-reader.yaml`).

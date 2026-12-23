# Cloud-Neutral Toolkit GitOps

This repository is the **authoritative** GitOps declaration layer for the Cloud-Neutral Toolkit.

Consumers reference it by URL and ref rather than vendoring copies — for example the
`setup-iac-env` composite action in `platform-ops-toolkit`, which takes `gitops_repo_name`
and `gitops_repo_ref` as inputs. Declarations live here; the pipelines that act on them
live in their own repositories and pin the ref they consume.

The [execution ownership migration standard](https://github.com/shipyard-products/xworkspace-core-skills/blob/main/skills/engineering-standards/execution-ownership-migration/SKILL.md) governs cross-repository cutovers. GitOps remains declaration-only: do not migrate imperative execution scripts into this repository.

## Scope

**In scope — declarative state:**

- Kubernetes resources and Flux Kustomizations.
- Non-sensitive multi-environment values.
- **IaC topology declarations**: the desired set of hosts, their sizes, groups, and service
  domains per environment. These are inputs consumed by Terraform renderers and by CMDB /
  inventory generators.

**Out of scope:**

- Application charts and Helm templates — these belong in the dedicated chart repository.
- Imperative automation: Ansible playbooks, roles, and hand-maintained inventories.
- Secrets of any kind. Credentials are distributed at runtime through Vault, never committed
  here. Topology declarations may contain SSH **public** keys; nothing private.

### On topology declarations specifically

A topology declaration states *what should exist* — it is data, not automation. That it is
later rendered into Terraform HCL, or into an Ansible inventory, does not make it imperative
automation, and does not conflict with the exclusion above. The line is:

| | Belongs here | Belongs to the pipeline repo |
|---|---|---|
| Host list, plan, groups, service domains | ✅ declaration | |
| The renderer that turns it into HCL | | ✅ `iac_modules` |
| The generated `cmdb.json` / `inventory.ini` | | ✅ derived by IaC/Playbooks; build artifact |
| Playbooks and roles that configure the hosts | | ✅ `playbooks` |

Generated inventories remain out of scope. The *declaration they are generated from* is in
scope.

### Serverless edge routing config backend

Non-sensitive Cloudflare/Cloud Run/VPS routing for the web-saas domain is declared as three
mode-specific `EdgeRoutingConfig` documents under
`topology/<env>/<mode>/runtime-topology.yaml`, where `<mode>` is exactly `selfhost`,
`serverless`, or `hybrid`. The orchestrator selects the document that matches its
responsibility; it must not reinterpret one mode's declaration as another mode. These files
are complete runtime-topology pre-configurations, not runtime secrets or deployment scripts.
The mode directory is deliberately not nested under a provider directory: the declaration
covers the complete runtime topology, not only Cloudflare resources.

The serverless and hybrid orchestrators check out the selected GitOps ref and pass the matching
file to the portal and edge-gateway deployers; those repositories do not own environment
hostnames or Worker names. Keep tokens, passwords, JWT secrets, and database connection strings
in Vault. The declarations may describe public origins and the primary/fallback routing policy.

## Layout

- `environments/`: cluster-level overlays and entrypoints (`clusters/<env>/`)
- `services/`: per-service declarations shared across environments
- `topology/`: cross-service runtime topology declarations (`<env>/<mode>/`)
- `resources/`: IaC topology declarations, keyed `<project>/<env>/<provider>/`
- `skills/`: repository-scoped conventions consumed by agents
- `docs/`: repository conventions and operational documentation

The IaC declaration migration and provider/environment mapping are documented in
[`docs/iac-resource-layout.md`](docs/iac-resource-layout.md) and
[`docs/iac-resource-layout.zh.md`](docs/iac-resource-layout.zh.md).
The environment-scoped Vault contract is documented in [`docs/vault-kv-paths.md`](docs/vault-kv-paths.md).
The YAML declaration and Markdown documentation standard is documented in
[`docs/gitops-declaration-standard.md`](docs/gitops-declaration-standard.md).

For a directory-level overview, see [docs/repo-structure.md](docs/repo-structure.md).

### Flux cluster entry points

The primary operational environments are `dev-k3s-v6` for testing and `prod-k3s-v6` for production. `dev` is the shared name for non-production testing uses, including SIT and UAT. Existing `sit` and `uat` paths and resources may remain where they are referenced. Home-Lab describes the client-side compute role. The current Home-Lab host is the Mac OrbStack test cluster.

| Environment | Flux entry point | Declaration path | Purpose |
|---|---|---|---|
| `dev-k3s-v6` | `dev-k3s-v6` in `flux-system` | [`environments/clusters/dev-k3s-v6`](environments/clusters/dev-k3s-v6) | Mac OrbStack test root. Its children manage Home-Lab External Secrets, Flagger and OpenCost. |
| `prod-k3s-v6` | `prod-k3s` in `flux-system` | [`environments/clusters/prod-k3s-v6-ulhost`](environments/clusters/prod-k3s-v6-ulhost) | Production root for the live ULightHost cluster. The `cluster-identities` child uses [`services/prod-k3s-v6/cluster-identities`](services/prod-k3s-v6/cluster-identities) and `config-prod`. |

The older `sit-k3s-v6`, `sit-k3s-v6-replacement` and `homelab-orbstack` directories remain in the repository. Their presence does not establish that they are active roots. On the Mac, the former `sit-k3s` root was removed with its resources retained. The `ingress-sit` Kustomization and `ingress-sit-config` source remain active for the existing Traefik ingress. The suspended `addon-reloader` still references `config-sit`. Review live Flux references and deletion policies before removing any remaining object or directory.

The production `cluster-identities` Kustomization is independent of the removed Mac `cluster-identities-sit-config` source. Keep its operator and auditor RBAC managed through the production root.

Home-Lab OpenCost uses a separate namespace and reads Hong Kong archive batches into local VictoriaMetrics. Its Vault ExternalSecret obtains the archive reader credentials at runtime. The initial importer cursor starts one hour before its first run and later resumes from persistent state. OpenCost, archive catch-up and CloudCost require runtime verification before declaring the migration complete. The production OpenCost Kustomization currently retains the namespace while its dedicated API and metrics workloads are stopped. The Hong Kong ingest and production observability pipelines remain separate.

### `resources/` path convention

```
resources/<project>/<env>/<provider>/<declaration>.yaml
```

This shape accommodates the two conventions already in use:

| Consumer | Path |
|---|---|
| Multi-cloud account/resource matrices | `resources/svc.plus/uat/aws/` |
| Vultr VPS topology per business domain | `resources/svc.plus/uat/vultr/web-saas.yaml` |

`<project>` is the domain base or account grouping, `<env>` is `sit` / `uat` / `prod`, and
`<provider>` is the cloud the declaration targets. Keeping the provider in the path is what
lets one environment span more than one cloud without the filenames colliding.

**Do not hardcode environment-varying values inside a declaration.** Domains, hostnames and
plans are supplied by the consuming pipeline (e.g. `TARGET_DOMAIN_BASE`, `INSTANCE_PLAN_API`).
A per-file fallback default is worse than none: divergent fallbacks render output that is
valid, plausible, and wrong in only some files.

The rule above applies to the topology declarations under `resources/.../<provider>/`.
The serverless `EdgeRoutingConfig` described below is an explicit environment-scoped
configuration backend: its selected environment domains and routing targets are intentional
desired state, not renderer fallback defaults.

`resources/svc.plus/prod/aws/github-actions-oidc.yaml` is the non-secret production
declaration for the AWS GitHub Actions OIDC provider, role ARN, and the permitted
`platform-ops-toolkit` branch/tag subjects. Both the Terraform bootstrap identity module and
the selfhost orchestrator consume this file. Do not put AWS keys, GitHub App keys, or Vault
tokens in this declaration.

### Personal AI Aggregator Topology Declarations

Declarations for the selfhost/VPS AI Aggregator (New API gateway + single-account CPA OAuth instances + K3s Ingress/Caddy reverse proxy) are declared under:

```
topology/<env>/selfhost/ai-aggregator.yaml
```

Key attributes defined in this schema:
- `spec.gateway.domain`: Primary public ingress domain (e.g. `ai.svc.plus`)
- `spec.gateway.alias_domains`: Alias domains (e.g. `ai.sit.onwalk.net`)
- `spec.gateway.ingress_provider`: Gateway ingress provider (`k3s-traefik` or `caddy`)
- `spec.gateway.tls_secret`: Dedicated Kubernetes TLS secret (e.g. `shared-observability-tls`)
- `spec.cpa.instances`: Array of isolated single-account CPA instances (`cpa-codex-01`, `cpa-claude-01`, `cpa-antigravity-01`, `cpa-grok-01`)
- `spec.new_api.public_models`: Declared public model allowlist and channel mapping

Consumer Playbook: [`playbooks: deploy_ai_aggregator_v1.yml`](https://github.com/cloud-neutral-infra/playbooks/blob/main/deploy_ai_aggregator_v1.yml)

## Consuming this repository

Pin a ref. A consumer that tracks a moving branch inherits every change here at the moment it
runs, which is rarely what a deployment wants:

```yaml
- uses: ./.github/actions/setup-iac-env
  with:
    gitops_repo_name: https://github.com/cloud-neutral-infra/gitops.git
    gitops_repo_ref: ${{ inputs.gitops_repo_ref || 'main' }}
    gitops_target_path: gitops
```

**A missing declaration must fail the consuming step.** Reading a path that does not exist and
continuing — logging a warning and exiting 0 — produces a run that is green while having
configured nothing. Consumers are responsible for asserting that the declaration they expected
was actually found.

## Pull request checks

GitOps declares desired state; PR checks are limited to YAML declaration format
and redacted gitleaks scanning of the PR commit range. Checks require only
repository read access and do not retrieve Vault credentials, build or publish
artifacts, deploy workloads, migrate databases, or inspect live environments.
Domain-specific declaration tools remain available for focused manual review;
they are not automatic merge gates. Execution and runtime acceptance belong to
Playbooks and the service owners, with deployment through the declared Flux graph
or an explicitly authorized manual operation.

## License

`Apache-2.0 AND LicenseRef-MITNC-1.0`

- Primary license: [Apache-2.0](LICENSE)
- Supplemental addendum: [LICENSE-MITNC-1.0](LICENSE-MITNC-1.0) (NO CLAUDE License / `MITNC-1.0`, referencing <https://github.com/the-shop/mitnc>; applies to Cloud Neutral Infra original works and modifications only while preserving upstream/third-party notices).

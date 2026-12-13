# JP05 advanced VLESS production rollout

Accounts #375, Portal #609 and Controller #19 use pinned image digests. The standard XHTTP response remains the default. Portal opts in through cluster DNS. Controller checks eligibility, JP05 and the account proxy UUID. The Worker delegates opt-in requests to origin. Verify the public fallback separately from the internal service and Traefik origin.

## Prerequisites

- #1144 initializes the old primary and provisions ESO. Only the dedicated JWT identity reads kv/prod/services/xconnect/jp05-profiles and its own token metadata. The profiles field holds the JSON document. Never commit URIs or UUIDs.
- #1145 routes Controller origin paths through TraefikService. Direct service clients stay on primary.
- #1146 exercises a stable-image rollback. Remove the one-step drill and restore the normal threshold before advancing the candidate.

## Acceptance and recovery

Verify Flux revision, all three primary image digests, weights and endpoint readiness. Check legacy and opt-in discovery for both account groups, other nodes, and both JP05 transports. An anonymous 401 alone cannot establish account isolation.

To withdraw advanced access, remove profile entries in Vault, confirm ESO refresh and remove the corresponding edge grants. For a binary rollback restore the pre-drill image pins with Controller replicas at zero under Flagger. Keep the stable route and probes. Do not restore the drill.

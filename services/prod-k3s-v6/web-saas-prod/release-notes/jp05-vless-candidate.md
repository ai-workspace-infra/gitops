# JP05 advanced VLESS production release candidate

Status: HOLD pending revised code review, immutable build provenance, and production delivery checks.

## Request ownership

Console's BFF forwards the node discovery request to the cluster-local XConnect Controller through `RUNTIME_AGENT_SERVER_URL`. Accounts has its legacy agent routes disabled. The revised candidates are [Controller #19](https://github.com/ai-workspace-services/xconnect-controller/pull/19) and [Portal #609](https://github.com/ai-workspace-services/portal/pull/609).

Production ingress sends public node requests on `accounts.svc.plus` through Fluxgate to the Cloudflare Worker, with the Go controller available as a fallback. A single `connection_profiles=1` parameter on the versioned nodes endpoint makes the Worker signal `origin-go` before touching its caches. Fluxgate retries the original request and the Go controller authenticates the account, checks current access eligibility, and restricts advanced profiles to the provisioned JP05 UUID. Direct `workers.dev` requests receive the fallback signal. Console obtains profiles directly from Go. Legacy clients continue using the standard response.

## Declared rollback versions

At GitOps revision `58c06216`, the declared Controller version is `sha-c43ef49ae620ab71f0e37bac6c3aeb0845590e6b@sha256:be5889830a6332674b9917f2f221de1a7aa4d2769a44e901db9e3e2280980c3e`. Console is `sha-9381b8312c7bc49a66d3370fe6d01289fe894dee@sha256:aeddceb33aaec4a7820126148a0374ca170d4fada057ee9af5978a7186188af1`. Verify independently which images actually run before rollout.

## Rollout gates

1. Independently review both code candidates and verify their exact revisions and CI. Controller main merges run the production Worker deploy job, so schedule the merge under the same production change window or review a separate workflow change that decouples it. Verify both the GHCR image digest and the resulting Worker version when applicable.
2. Verify production Flux source, HelmRelease, deployment identities, and route ownership using an approved read-only identity. The current GitOps tree declares a Console Flagger Canary and an ordinary Controller deployment. It contains no Controller Canary. Establish and validate the Controller traffic and analysis path before claiming a Controller Flagger rollout.
3. Promote Controller first with advanced profiles disabled. Leave the profile path unset. Validate direct Go and public Worker standard-node behavior using a restricted test identity. Compare eligible node IDs, order, transport, port, path, and credential binding against the baseline, and ensure the advanced field is absent. Verify that an opted-in public request reaches `go_origin`, still returns standard nodes with the allowlist disabled, and leaves the subsequent legacy response unchanged. Record only the upstream name, statuses and redacted assertions.
4. Promote Console through its existing Flagger route. Before increasing traffic, check that the candidate returns the same standard QR and clipboard text on historical nodes, selects XHTTP port 443 when the node only advertises a TCP port, and isolates node data on account switch. The existing ping checks only test liveness. Bind the authenticated business checks to a verified pre-promotion gate, or require the recorded results before promotion. [Flagger webhooks](https://docs.flagger.app/usage/webhooks)
5. After standard behavior is verified, deliver the allowlist with a Controller-specific ESO Secret and a read-only file mount referenced by `XRAY_CONNECTION_PROFILES_FILE`. The currently pinned Helm chart (0.2.24, digest `52264c8303df…`) rendered the expected environment variable and read-only directory mount with a local fixture. Verify the actual credential consumer permissions and ESO file propagation. Provision both advanced variants for one test account's existing UUID. Record only status, field presence, kinds, and successful connection outcomes. Keep URIs, keys, and session tokens out of manifests, probe payloads, and logs.
6. With the approved account, verify through Console and the public endpoint that only the eligible node with address `jp-xconnect-05.svc.plus` has two advanced choices. Confirm the default stays standard XHTTP. Confirm a second account and a legacy request never receive the advanced field. Exercise both request orders, then verify standard XHTTP, REALITY and encrypted XHTTP end to end, with fresh requests after withdrawal. Run old APP 1.1.3+17 and 1.1.4+21 standard sync and import at the public boundary.

## Rollback

Withdraw the profile file first when only advanced discovery fails. Recheck the next authenticated request and the Console selection. Edge-side credential revocation is separate from withdrawing discoverability. If standard behavior regresses, check candidate traffic and restore the last verified Console or Controller image through GitOps, in reverse dependency order if both were changed. Independently verify the public Worker version, Flux reconciliation, candidate traffic, and standard sync after rollback.

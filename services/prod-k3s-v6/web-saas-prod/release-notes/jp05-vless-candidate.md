# JP05 advanced VLESS production release candidate

This draft records the Accounts and Portal candidate before production promotion.

- Accounts source 5368080794728c8ab14a9d26685c76cdbe04bd54, PR ai-workspace-services/accounts#375.
- Portal source cd4db6fd79e8ce87fbf18a5418720ffa277f26e8, PR ai-workspace-services/portal#608.
- Production image pins remain unchanged until candidate build provenance and immutable digests are verified.
- Default remains XHTTP TLS /split. Advanced profiles require JP05 and matching provisioned account UUID.
- Before promotion verify the live GitOps/Flux delivery chain, approved credential file delivery and allowlist, old-client compatibility and canary business probes.
- Verify both CI results and candidate images, then add digest pins, rollout evidence and rollback references to this PR. APP sync remains unchanged.

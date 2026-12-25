from pathlib import Path
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
NAME = "github-actions-portal-public-edge-prod"


class PortalPublicEdgeOidcContract(unittest.TestCase):
    def test_policy_only_reads_the_prod_cloudflare_kv2_value(self):
        policy = yaml.safe_load(
            (ROOT / f"security/vault/policies/{NAME}.yaml").read_text(encoding="utf-8")
        )

        self.assertEqual(policy["kind"], "VaultACLPolicy")
        self.assertEqual(policy["metadata"]["name"], NAME)
        self.assertEqual(
            policy["spec"]["paths"],
            [
                {"path": "kv/data/prod/serverless/cloudflare", "capabilities": ["read"]},
                {"path": "kv/metadata/prod/serverless/cloudflare", "capabilities": ["read"]},
            ],
        )

    def test_role_is_bound_to_portal_public_edge_main_workflow_and_prod_env(self):
        role = yaml.safe_load(
            (ROOT / f"security/vault/roles/{NAME}.yaml").read_text(encoding="utf-8")
        )
        spec = role["spec"]

        self.assertEqual(role["kind"], "VaultJWTAuthRole")
        self.assertEqual(role["metadata"]["name"], NAME)
        self.assertEqual(spec["bound_audiences"], ["vault"])
        self.assertEqual(spec["bound_claims_type"], "glob")
        self.assertEqual(spec["bound_claims"]["repository"], "shipyard-kit/portal")
        self.assertEqual(spec["bound_claims"]["environment"], "prod")
        self.assertEqual(spec["bound_claims"]["ref"], ["refs/heads/main"])
        self.assertEqual(spec["bound_claims"]["ref_protected"], "true")
        self.assertEqual(
            spec["bound_claims"]["job_workflow_ref"],
            [
                "shipyard-kit/portal/.github/workflows/"
                "portal-public-edge-pipeline.yml@refs/heads/main"
            ],
        )
        self.assertEqual(spec["token_policies"], [NAME])
        self.assertTrue(spec["token_no_default_policy"])
        self.assertEqual(spec["token_type"], "batch")
        self.assertEqual(spec["token_ttl"], "30m")
        self.assertEqual(spec["token_max_ttl"], "30m")
        self.assertEqual(spec["token_explicit_max_ttl"], "30m")


if __name__ == "__main__":
    unittest.main()

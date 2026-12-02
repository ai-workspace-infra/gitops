"""Contract tests for DataKit DDTrace, throttled host_processes, Plan A probes, and web-saas DDTrace envs."""
from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]


class TestDataKitDDTraceContract(unittest.TestCase):
    def test_datakit_releases_replicas_and_enable_ddtrace_and_throttled_host_processes(self):
        expected_releases = [
            "services/prod-k3s-v6/observability-prod/datakit-helmrelease.yaml",
            "services/sit-k3s-v6/observability-sit/datakit-helmrelease.yaml",
            "services/prod-k3s-v6-ulhost/observability-prod/datakit-helmrelease.yaml",
        ]
        for rel in expected_releases:
            doc = yaml.safe_load((ROOT / rel).read_text())
            values = doc["spec"]["values"]
            self.assertEqual(values["workload"]["kind"], "Deployment")
            self.assertIn(values["workload"]["replicas"], (0, 1), rel)
            inputs = {x.strip() for x in values["datakit"]["default_enabled_inputs"].split(",")}
            self.assertTrue({"dk", "prom", "host_processes", "ddtrace"}.issubset(inputs), rel)
            dkconfig = {item["name"]: item for item in values["dkconfig"]}
            self.assertIn("host-processes.conf", dkconfig)
            self.assertIn('metric_interval = "60s"', dkconfig["host-processes.conf"]["value"])
            self.assertIn('object_interval = "5m"', dkconfig["host-processes.conf"]["value"])
            self.assertIn("ddtrace.conf", dkconfig)

    def test_prod_and_sit_datakit_include_plan_a_progressive_release_probes_and_flagger(self):
        for rel, expected_svc_ns in (
            ("services/prod-k3s-v6/observability-prod/datakit-helmrelease.yaml", "observability-prod"),
            ("services/prod-k3s-v6-ulhost/observability-prod/datakit-helmrelease.yaml", "observability-prod"),
            ("services/sit-k3s-v6/observability-sit/datakit-helmrelease.yaml", "observability-sit"),
        ):
            doc = yaml.safe_load((ROOT / rel).read_text())
            dkconfig = {item["name"]: item for item in doc["spec"]["values"]["dkconfig"]}
            self.assertIn("progressive-release-probes.conf", dkconfig)
            probes_val = dkconfig["progressive-release-probes.conf"]["value"]
            self.assertEqual(probes_val.count("[[inputs.prom]]"), 10)
            self.assertIn(f"observability-agent-blackbox.{expected_svc_ns}.svc:9115/probe", probes_val)
            self.assertIn("flagger-metrics.conf", dkconfig)
            self.assertIn("traefik-canary.conf", dkconfig)

    def test_platform_prod_datakit_values_preserves_zero_replicas_and_ddtrace(self):
        values = yaml.safe_load((ROOT / "services/platform-observability/prod-datakit/values.yaml").read_text())
        self.assertEqual(values["workload"]["replicas"], 0)
        inputs = {x.strip() for x in values["datakit"]["default_enabled_inputs"].split(",")}
        self.assertTrue({"dk", "prom", "host_processes", "ddtrace"}.issubset(inputs))
        dkconfig = {item["name"]: item for item in values["dkconfig"]}
        self.assertIn("host-processes.conf", dkconfig)
        self.assertIn("ddtrace.conf", dkconfig)

    def test_web_saas_deployments_use_tracing_configmap_and_reloader(self):
        cases = [
            (
                "services/prod-k3s-v6/web-saas-prod/helmrelease.yaml",
                "services/prod-k3s-v6/web-saas-prod/tracing-configmap.yaml",
                "datakit-service.observability-prod.svc",
                "prod",
            ),
            (
                "services/sit-k3s-v6/web-saas-sit/helmrelease.yaml",
                "services/sit-k3s-v6/web-saas-sit/tracing-configmap.yaml",
                "datakit-service.observability-sit.svc",
                "sit",
            ),
        ]
        for rel, cm_rel, expected_host, expected_env in cases:
            cm = yaml.safe_load((ROOT / cm_rel).read_text())
            self.assertEqual(cm["kind"], "ConfigMap")
            self.assertEqual(cm["metadata"]["name"], "web-saas-tracing-config")
            self.assertIn(cm["data"]["DD_TRACE_ENABLED"], ("true", "false"))
            self.assertEqual(cm["data"]["DD_AGENT_HOST"], expected_host)
            self.assertEqual(cm["data"]["DD_TRACE_AGENT_PORT"], "9529")

            doc = yaml.safe_load((ROOT / rel).read_text())
            values = doc["spec"]["values"]
            for comp in ("accounts", "billing", "content"):
                env = values[comp]["workload"]["env"]
                self.assertEqual(env["DD_SERVICE"], f"web-saas-{comp}")
                self.assertEqual(env["DD_ENV"], expected_env)

            patches_by_dep = {}
            for p in doc["spec"]["postRenderers"][0]["kustomize"]["patches"]:
                patches_by_dep.setdefault(p["target"]["name"], []).append(yaml.safe_load(p["patch"]))
            global_tracing_cm = values.get("global", {}).get("tracing", {}).get("configMapName")
            if global_tracing_cm != "web-saas-tracing-config":
                for dep in ("web-saas-console", "web-saas-accounts", "web-saas-billing", "web-saas-content"):
                    self.assertIn(dep, patches_by_dep, f"{rel} missing Reloader patch for {dep}")
                    dep_patches = patches_by_dep[dep]
                    self.assertTrue(
                        any(
                            p.get("metadata", {}).get("annotations", {}).get("configmap.reloader.stakater.com/reload")
                            == "web-saas-tracing-config"
                            for p in dep_patches
                        ),
                        f"{rel} {dep} missing reloader annotation",
                    )
                    self.assertTrue(
                        any(
                            item.get("configMapRef", {}).get("name") == "web-saas-tracing-config"
                            for p in dep_patches
                            for c in p.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
                            for item in c.get("envFrom", [])
                        ),
                        f"{rel} {dep} missing configMapRef web-saas-tracing-config",
                    )

            c_env = {
                e["name"]: e.get("value")
                for p in patches_by_dep["web-saas-console"]
                for c in p.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
                for e in c.get("env", [])
            }
            self.assertEqual(c_env["DD_SERVICE"], "web-saas-console")
            self.assertEqual(c_env["DD_ENV"], expected_env)

    def test_clusters_enable_stakater_reloader_kustomization(self):
        for cluster in ("prod-k3s-v6", "prod-k3s-v6-ulhost", "sit-k3s-v6"):
            kust = yaml.safe_load((ROOT / f"environments/clusters/{cluster}/kustomization.yaml").read_text())
            self.assertIn("reloader-kustomization.yaml", kust["resources"], cluster)
            rel_k = yaml.safe_load((ROOT / f"environments/clusters/{cluster}/reloader-kustomization.yaml").read_text())
            self.assertEqual(rel_k["spec"]["path"], "./services/platform/k3s-addons/reloader")

    def test_prod_datakit_binds_hk_commercial_cn6_vault_record(self):
        policy = yaml.safe_load((ROOT / "security/vault/policies/prod-k3s-v6-datakit-dataway-reader.yaml").read_text())
        self.assertIn("kv/data/observability/datakit/hk-commercial", {p["path"] for p in policy["spec"]["paths"]})
        for rel in (
            "services/prod-k3s-v6/observability-prod/datakit-vault-secret.yaml",
            "services/prod-k3s-v6-ulhost/observability-prod/datakit-vault-secret.yaml",
        ):
            docs = list(yaml.safe_load_all((ROOT / rel).read_text()))
            ext = next(d for d in docs if d["kind"] == "ExternalSecret")
            for item in ext["spec"]["data"]:
                self.assertEqual(item["remoteRef"]["key"], "observability/datakit/hk-commercial", rel)


if __name__ == "__main__":
    unittest.main()

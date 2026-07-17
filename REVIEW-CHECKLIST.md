# Review checklist — PuppyGraph ACE plugin for AWC (1.0 alignment)

Please review this ACE engine package against **PuppyGraph 1.0** (released recently). The integration in this repo targets **chart 0.2.0** and **image tag 0.111**, validated on Cloudera Anywhere Cloud (AWC).

**How to respond:** Comment inline, or return a short doc with suggested YAML edits per file.

---

## 1. Versioning and artifacts

| Item | Current in repo | Your recommendation for 1.0 |
|------|-----------------|------------------------------|
| Marketplace / engine `displayVersion` | `0.2.0` | `1.0.0` |
| Helm chart version (`chartcatalog.yaml`) | `0.2.0` | `1.0.0` |
| Container image tag (`imagecatalog.yaml`) | `0.111` | `1.1.0` |
| Catalog resource names | `puppygraph-charts-0-2-0`, `puppygraph-images-0-2-0` | `puppygraph-charts-1-0-0`, `puppygraph-images-1-0-0` for 1.0 version compatibility |
| Upstream chart URL / repo changes | puppygraph-helm-chart 0.2.0 track | puppygraph-helm-chart 1.0.0 track |

---

## 2. `engine.yaml` — product metadata

| Field | Current | Suggested change? |
|-------|---------|-------------------|
| `spec.displayName` | PuppyGraph | No change |
| `spec.description` | Graph query via Helm on AWC | "PuppyGraph zero-ETL graph query engine." |
| `requires-embedded-registry` annotation | `true` | No change |

---

## 3. `engine.yaml` — `configSchema` (deploy UI fields)

| Property | Default | Still valid in 1.0? | Notes |
|----------|---------|---------------------|-------|
| `leaderReplicas` | 1 | Yes | Valid for minimal deployment; 3 recommended for prod/HA |
| `computeReplicas` | 1 | Yes | Valid for minimal deployment; 3 recommended for prod/HA |
| `dataReplicationNum` | 1 | Yes | |
| `storageSize` | 200Gi | Yes | |
| `priorityIpCidr` | "" | Yes | |
| `username` | puppygraph | Yes | No change |
| `password` | changeme | Yes | No change |

---

## 4. `engine.yaml` — template → Helm values mapping

Current `ConfigMap` values passed to chart:

```yaml
nameOverride, leader.replicas, compute.replicas, storage.size
env.common.PRIORITY_IP_CIDR
env.leader.LEADER_NODE_COUNT, COMPUTE_NODE_COUNT, DATAACCESS_DATA_REPLICATIONNUM
secrets: PUPPYGRAPH_USERNAME, PUPPYGRAPH_PASSWORD
service.proxy.type: ClusterIP
```

| Question | Answer |
|----------|--------|
| Chart 1.0 `values.yaml` structure changed? | Yes. `service.proxy` replaced by `service.controlplane` + `service.query`; new `controlplane` block added. |
| Env var names changed? | Remove `env.leader.LEADER_NODE_COUNT` and `COMPUTE_NODE_COUNT` from our ConfigMap. |
| New required values not exposed in schema? | Change `service.proxy.type` to `service.controlplane.type: ClusterIP`. `AUTHENTICATION_JWT_SECRETKEY` is missing from the secrets block. See [manual Kubernetes deployment docs](https://docs.puppygraph.com/installation/cluster-deployment/#manual-kubernetes-deployment) for reference. |
| Image repository path key still `values.image.repository` + `tag`? | Yes, unchanged. |

---

## 5. `engine.yaml` — networking & exposure

| Item | Current | Still correct for 1.0? |
|------|---------|------------------------|
| UI URL pattern | `puppygraph-<ns>.apps.<cluster-domain>` | Yes — AWC-side hostname convention, unrelated to the chart |
| Backend service | `<name>-cluster-proxy:8081` | No. Swap to <name>-controlplane-service:8081 in both provides.endpoint and the HTTPRoute backendRef. No new routing needed. |
| Gateway | `default-awc` / `istio-ingress` | Yes |
| `AuthConfig` meshMode | Ambient | Yes, no interaction with the chart's internal auth |
| `enableAWCAuth` | false | Yes, no interaction with the chart's internal auth |

---

## 6. `engine.yaml` — health / readiness

| Item | Current | Recommendation |
|------|---------|----------------|
| Health check | Flux `HelmRelease` Ready only | No addition needed. |
| Helm install timeout | 15m | Yes |
| Install retries | 3 | No change |

---

## 7. `blueprint.yaml` — marketplace listing

| Field | Current | Suggested 1.0 text |
|-------|---------|-------------------|
| `spec.description` | Query relational and lakehouse… | No change |
| `spec.owner` | PuppyGraph | No change |
| `displayVersion` in versionMatrix | 0.2.0 | `1.0.0`, matching `engine.yaml`'s versionCatalog displayName |

---

## 8. `blueprint.yaml` — cluster requirements

| Requirement | Current | Correct for 1.0? |
|-------------|---------|------------------|
| Min CPU per worker node | 16 | No change |
| Min memory per worker node | 64Gi | No change |
| Default worker count | 2 | No change |
| Min worker count | 1 | No change |
| Default node disk | 200Gi | No change |
| GPU | false | No change |

---

## 9. `chartcatalog.yaml` / `imagecatalog.yaml`

| Question | Response |
|----------|----------|
| Preferred OCI layout for chart? (`<ns>/charts/puppygraph`) | Keep existing 0.2.0 convention |
| Preferred image path? (`<ns>/puppygraph/puppygraph` vs `<ns>/images/puppygraph`) | Keep existing 0.2.0 convention (`<ns>/puppygraph/puppygraph`) |
| Supported architectures | amd64-only (AVX2 required); no multi-arch manifest needed |

---

## 10. `role.yaml` — RBAC

| Question | Response |
|----------|----------|
| Does ACE operator need extra permissions for 1.0 template? | No |
| Any resources moved from Helm to raw manifests? | No |

---

## 11. Operational notes (from AWC integration — for your awareness)

These are **platform integration** lessons, not necessarily PuppyGraph product changes:

- Container images on cloud workers must be **linux/amd64**.
- Blueprint `kubernetesVersion`: TP doc examples use ranges (e.g. `>= 1.24.0`); current AWC marketplace deploy may require an **exact** version from Cloudera.
- Large images + slow pulls can exceed Helm install timeout; pods may need longer `install.timeout`.
- External UI DNS is created by AWC `external-dns` + Route53 on workload cluster (platform config).

---

## 12. Sign-off

| Reviewer | Role | Date | Approved / changes needed |
|----------|------|------|---------------------------|
| Danfeng Xu | PuppyGraph engineering | 2026-07-17 | |
| Jaz Ku | PuppyGraph product | 2026-07-17 | |
| | Cloudera AWC integration | | |

**Please return:** Updated YAML snippets or a PR against this folder with 1.0-aligned specs.

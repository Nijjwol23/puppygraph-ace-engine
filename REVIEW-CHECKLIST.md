# Review checklist — PuppyGraph ACE plugin for AWC (1.0 alignment)

Please review this ACE engine package against **PuppyGraph 1.0** (released recently). The integration in this repo targets **chart 0.2.0** and **image tag 0.111**, validated on Cloudera Anywhere Cloud (AWC).

**How to respond:** Comment inline, or return a short doc with suggested YAML edits per file.

---

## 1. Versioning and artifacts

| Item | Current in repo | Your recommendation for 1.0 |
|------|-----------------|------------------------------|
| Marketplace / engine `displayVersion` | `0.2.0` | |
| Helm chart version (`chartcatalog.yaml`) | `0.2.0` | |
| Container image tag (`imagecatalog.yaml`) | `0.111` | |
| Catalog resource names | `puppygraph-charts-0-2-0`, `puppygraph-images-0-2-0` | New names for 1.0? |
| Upstream chart URL / repo changes | puppygraph-helm-chart 0.2.0 track | |

---

## 2. `engine.yaml` — product metadata

| Field | Current | Suggested change? |
|-------|---------|-------------------|
| `spec.displayName` | PuppyGraph | |
| `spec.description` | Graph query via Helm on AWC | |
| `requires-embedded-registry` annotation | `true` | Still required? |

---

## 3. `engine.yaml` — `configSchema` (deploy UI fields)

| Property | Default | Still valid in 1.0? | Notes |
|----------|---------|---------------------|-------|
| `leaderReplicas` | 1 | | |
| `computeReplicas` | 1 | | |
| `dataReplicationNum` | 1 | | Must be ≤ computeReplicas |
| `storageSize` | 200Gi | | |
| `priorityIpCidr` | "" | | Required for your product? |
| `username` | puppygraph | | |
| `password` | changeme | | OK for marketplace default? |

**Missing fields for 1.0?** (e.g. catalog connection, license, JVM opts, ingress toggles)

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
| Chart 1.0 `values.yaml` structure changed? | |
| Env var names changed? | |
| New required values not exposed in schema? | |
| Image repository path key still `values.image.repository` + `tag`? | |

---

## 5. `engine.yaml` — networking & exposure

| Item | Current | Still correct for 1.0? |
|------|---------|------------------------|
| UI URL pattern | `puppygraph-<ns>.apps.<cluster-domain>` | |
| Backend service | `<name>-cluster-proxy:8081` | |
| Gateway | `default-awc` / `istio-ingress` | |
| `AuthConfig` meshMode | Ambient | |
| `enableAWCAuth` | false | |

---

## 6. `engine.yaml` — health / readiness

| Item | Current | Recommendation |
|------|---------|----------------|
| Health check | Flux `HelmRelease` Ready only | Should we also check app HTTP health? |
| Helm install timeout | 15m | Sufficient for 1.0 image size? |
| Install retries | 3 | |

---

## 7. `blueprint.yaml` — marketplace listing

| Field | Current | Suggested 1.0 text |
|-------|---------|-------------------|
| `spec.description` | Query relational and lakehouse… | |
| `spec.owner` | PuppyGraph | |
| `displayVersion` in versionMatrix | 0.2.0 | |

---

## 8. `blueprint.yaml` — cluster requirements

| Requirement | Current | Correct for 1.0? |
|-------------|---------|------------------|
| Min CPU per worker node | 16 | |
| Min memory per worker node | 64Gi | |
| Default worker count | 2 | |
| Min worker count | 1 | |
| Default node disk | 200Gi | |
| GPU | false | |

**Pod resource requests in chart 1.0:** Do they still require 16 CPU / 64Gi per leader/compute pod?

---

## 9. `chartcatalog.yaml` / `imagecatalog.yaml`

| Question | Response |
|----------|----------|
| Preferred OCI layout for chart? (`<ns>/charts/puppygraph`) | |
| Preferred image path? (`<ns>/puppygraph/puppygraph` vs `<ns>/images/puppygraph`) | |
| Supported architectures | amd64 only? multi-arch manifest? |

---

## 10. `role.yaml` — RBAC

| Question | Response |
|----------|----------|
| Does ACE operator need extra permissions for 1.0 template? | |
| Any resources moved from Helm to raw manifests? | |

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
| | PuppyGraph engineering | | |
| | PuppyGraph product | | |
| | Cloudera AWC integration | | |

**Please return:** Updated YAML snippets or a PR against this folder with 1.0-aligned specs.

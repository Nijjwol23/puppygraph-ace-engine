# PuppyGraph ACE Engine for Cloudera Anywhere Cloud (AWC)

This folder contains the **ACE (Anywhere Cloud Ecosystem) plugin** that packages PuppyGraph for deployment through the **AWC Marketplace**. It was developed and validated on AWC 0.2.x in June 2026.

**Current packaged versions in this tree:**

| Artifact | Version in this repo |
|----------|----------------------|
| Engine / Blueprint (marketplace) | `0.2.0` |
| Helm chart | `0.2.0` |
| Container image tag | `0.111` |

> **Action requested:** PuppyGraph **1.0** was released recently. Please review these specs against 1.0 chart values, image tags, resource requirements, and product descriptions. See [REVIEW-CHECKLIST.md](./REVIEW-CHECKLIST.md).

---

## What this is (and is not)

| This repo | Not included |
|-----------|----------------|
| ACE `Engine`, `Blueprint`, catalogs, RBAC | Cloudera-internal runbooks, kubeconfigs, or registry credentials |
| How PuppyGraph is installed **on AWC** | General PuppyGraph product documentation |
| Marketplace-facing metadata and deploy templates | AWC platform install / Taikun provisioning |

---

## How it fits in AWC

```text
Partner publishes ACE bundle (OCI)
        ↓
AWC Console syncs marketplace → user selects "PuppyGraph"
        ↓
Deploy job: Taikun cluster + platform bootstrap (cert-manager, istio, ACE operator)
        ↓
EngineInstance created → ACE operator renders Flux HelmRelease + HTTPRoute
        ↓
PuppyGraph leader/compute pods + UI via AWC gateway
```

**Detailed file-by-file guide:** [ACE-ENGINE-CONFIG-GUIDE.md](./ACE-ENGINE-CONFIG-GUIDE.md)

---

## Directory layout

| File | ACE kind | Role |
|------|----------|------|
| `engine.yaml` | `Engine` | Runtime plugin: config schema, deploy template, health checks |
| `blueprint.yaml` | `Blueprint` | Marketplace listing: display name, cluster sizing, K8s version |
| `chartcatalog.yaml` | `ChartCatalog` | Pointer to OCI Helm chart |
| `imagecatalog.yaml` | `ImageCatalog` | Pointer to container image |
| `role.yaml` | RBAC | Permissions for ACE operator to apply PuppyGraph resources |
| `examples/instance.yaml` | `EngineInstance` | Example direct install (non-UI testing) |

---

## Before you publish to a registry

1. Mirror **Helm chart** and **container image** to your OCI registry (`linux/amd64` for typical cloud Kubernetes workers).
2. Update `chartcatalog.yaml` and `imagecatalog.yaml` with real `registry` / `repository` / `version` / `tag`.
3. Set `blueprint.yaml` `kubernetesVersion` per your AWC environment. The ACE Technical Preview doc uses semver ranges (e.g. `>= 1.24.0`); for marketplace deploy on current AWC builds, Cloudera will specify the supported **exact** version (e.g. `v1.35.0`).
4. Align `versionMatrix`, `versionCatalog`, and catalog metadata when bumping to **1.0**.
5. Publish with Cloudera `awc-marketplace` CLI (engine + blueprint) — your AWC contact can provide access and target registry paths.

---

## Validation notes from first AWC integration (0.2.0 / image 0.111)

These are **integration findings** for your review when moving to 1.0:

- **Worker sizing:** Blueprint requests **16 CPU / 64Gi** per node minimum (chart pod requests). Smaller instance types leave pods `Pending`.
- **Image architecture:** Images must be **amd64** for AWS workers; arm64 images fail with `exec format error`.
- **Config mapping:** `engine.yaml` maps `configSchema` fields into Helm values and PuppyGraph env vars (`LEADER_NODE_COUNT`, `COMPUTE_NODE_COUNT`, `DATAACCESS_DATA_REPLICATIONNUM`, `PRIORITY_IP_CIDR`).
- **External URL:** UI exposed at `https://puppygraph-<namespace>.apps.<cluster-domain>` via Gateway API `HTTPRoute` to the chart's cluster-proxy service (port 8081).
- **Health check:** EngineInstance readiness follows Flux `HelmRelease` Ready condition.

---

## Documents in this package

| Document | Purpose |
|----------|---------|
| [ACE-ENGINE-CONFIG-GUIDE.md](./ACE-ENGINE-CONFIG-GUIDE.md) | Explains each YAML file and AWC runtime behavior |
| [REVIEW-CHECKLIST.md](./REVIEW-CHECKLIST.md) | Structured review ask for PuppyGraph 1.0 alignment |

---

## Contact

For AWC marketplace publishing and test environments, coordinate with your Cloudera AWC integration contact.

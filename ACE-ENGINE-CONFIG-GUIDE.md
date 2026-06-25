# ACE Engine Config Guide — PuppyGraph on AWC

This document explains **each YAML file** in the PuppyGraph ACE plugin, how AWC uses it at publish time vs runtime, and what the PuppyGraph team should verify for **1.0** alignment.

---

## AWC concepts (minimal context)

| Concept | What it is |
|---------|------------|
| **ACE** | Anywhere Cloud Ecosystem — Kubernetes-native packaging for marketplace workloads on AWC |
| **Engine** | Plugin definition: how to deploy one product (templates, config, health) |
| **Blueprint** | Marketplace product listing: name, description, cluster requirements, version matrix |
| **ChartCatalog / ImageCatalog** | OCI pointers to Helm chart and container image |
| **EngineInstance** | A deployed instance of an Engine (created by AWC deploy or manually) |
| **ACE operator** | Controller on each AWC **workload** cluster that reconciles `EngineInstance` and applies templates |

**Publish flow:** Partner runs `awc-marketplace publish` → OCI artifacts (`engines/…`, `blueprints/…`) → AWC Console syncs → appears in Marketplace UI.

**Deploy flow:** User deploys from UI → AWC creates Taikun cluster → bootstraps platform → creates `EngineInstance` → ACE operator renders YAML from `engine.yaml` `template` → Flux installs Helm chart.

---

## File overview

```text
puppygraph-external/
├── engine.yaml           # Engine CRD manifest (core plugin)
├── blueprint.yaml        # Blueprint CRD manifest (marketplace + cluster reqs)
├── chartcatalog.yaml     # Helm chart OCI location
├── imagecatalog.yaml     # Container image location
├── role.yaml             # RBAC for ACE operator
├── examples/
│   └── instance.yaml     # Sample EngineInstance (dev/test)
├── README.md
├── ACE-ENGINE-CONFIG-GUIDE.md   (this file)
└── REVIEW-CHECKLIST.md
```

---

## `engine.yaml` — Engine (`puppygraph-plugin`)

**API:** `ecosystem.awc.cloudera.com/v1alpha9` / `kind: Engine`

This is the **runtime plugin**. The ACE operator loads it when an `EngineInstance` references `spec.engine: puppygraph-plugin`.

### Metadata

| Field | Value | Notes |
|-------|--------|------|
| `metadata.name` | `puppygraph-plugin` | Must match `blueprint.yaml` `instances[].engine` |
| `annotations.requires-embedded-registry` | `"true"` | AWC copies embedded registry creds to workload namespace (for restricted pulls) |

### `spec.displayName` / `spec.description`

Shown in ACE/marketplace metadata. **Review for 1.0:** update copy to reflect 1.0 positioning and features.

### `spec.versionCatalog`

Links marketplace **display versions** to catalogs:

```yaml
versionCatalog:
  - displayName: "0.2.0"
    imageCatalog: puppygraph-images-0-2-0   # → imagecatalog.yaml metadata.name
    chartCatalog: puppygraph-charts-0-2-0   # → chartcatalog.yaml metadata.name
    metadata:
      buildVersion: "0.2.0"
```

**For 1.0:** Add a new catalog pair (e.g. `puppygraph-images-1-0-0`, `puppygraph-charts-1-0-0`) or bump existing entries consistently across all files.

### `spec.provides`

Capabilities exposed to AWC / other engines:

| Name | Capability | Purpose |
|------|------------|---------|
| `puppygraphUi` | `landing-page` | External HTTPS URL for UI (console links) |
| `endpoint` | `endpoint` | In-cluster HTTP URL to cluster-proxy |

URL templates use Go template variables from ACE:

- `{{ .Metadata.Namespace }}` — experience namespace (e.g. `puppygraphv9`)
- `{{ .Cluster.DomainName }}` — workload cluster DNS domain
- `{{ .Metadata.Name }}` — EngineInstance name

**Review for 1.0:** Confirm hostname pattern and service/port still match chart 1.0 (currently port **8081**, service `*-cluster-proxy`).

### `spec.configSchema`

JSON Schema for **deploy-time user inputs** in AWC UI. Each property becomes a form field; values are available in template as `{{ .Config.<field> }}`.

| Property | Type | Default | Maps to (in template) |
|----------|------|---------|------------------------|
| `leaderReplicas` | integer | 1 | Helm `leader.replicas`, env `LEADER_NODE_COUNT` |
| `computeReplicas` | integer | 1 | Helm `compute.replicas`, env `COMPUTE_NODE_COUNT` |
| `dataReplicationNum` | integer | 1 | env `DATAACCESS_DATA_REPLICATIONNUM` |
| `storageSize` | string | `200Gi` | Helm `storage.size` (PVC) |
| `priorityIpCidr` | string | `""` | env `PRIORITY_IP_CIDR` — **recommended** set to node/pod CIDR |
| `username` | string | `puppygraph` | Secret `PUPPYGRAPH_USERNAME` |
| `password` | string | `changeme` | Secret `PUPPYGRAPH_PASSWORD` |

**Review for 1.0:**

- New or renamed Helm values / env vars in chart 1.0?
- Defaults still valid for minimal dev vs production?
- Should password remain in schema or use external secret management only?
- HA sizing hints (replication vs replica counts)?

### `spec.template`

Multi-document YAML (separated by `---`) rendered by ACE operator when `EngineInstance` is created. Documents applied in order:

#### 1. `AuthConfig` (`security.awc.cloudera.com/v1alpha1`)

```yaml
meshMode: Ambient
enableAWCAuth: false
```

Istio ambient mesh; AWC centralized auth disabled for PuppyGraph UI (uses chart credentials).

#### 2. `HelmRepository` (Flux)

OCI source for chart:

```yaml
url: oci://{{ .Chart.puppygraph.registry }}/{{ dir .Chart.puppygraph.repository }}
```

`Chart.puppygraph` resolved from `chartcatalog.yaml` at deploy time.

#### 3. `ConfigMap` — Helm values overlay

Builds `values.yaml` passed to `HelmRelease` via `valuesFrom`. Bridges `configSchema` → chart values + PuppyGraph-specific env.

**Review for 1.0:** Compare against official `values.yaml` for chart 1.0 — add/remove keys as needed.

#### 4. `HelmRelease` (Flux v2)

| Setting | Value | Why |
|---------|--------|-----|
| `install.timeout` | 15m | Large image pull + pod startup |
| `install.remediation.retries` | 3 | Retry failed installs |
| `values.image` | From `ImageCatalog` | Registry/repo/tag |
| `image.pullPolicy` | `Always` | Pick up retagged images |

Image resolved from `imagecatalog.yaml` as `{{ .Image.puppygraph.* }}`.

#### 5. `HTTPRoute` (Gateway API)

Routes external hostname to in-cluster service:

- Host: `puppygraph-{{ .Metadata.Namespace }}.apps.{{ .Cluster.DomainName }}`
- Gateway: `default-awc` in `istio-ingress`
- Backend: `{{ .Metadata.Name }}-cluster-proxy:8081`

**Review for 1.0:** Service name, port, TLS, path prefixes if chart changed.

### `spec.healthChecks`

EngineInstance phase **Running** when:

```yaml
HelmRelease/<instance-name> condition Ready=True
```

**Review for 1.0:** Should readiness also wait for PuppyGraph app health (custom health endpoint) vs only Helm?

---

## `blueprint.yaml` — Blueprint (`puppygraph`)

**API:** `ecosystem.awc.cloudera.com/v1alpha9` / `kind: Blueprint`

Marketplace **product listing** and **cluster prerequisites**. Cluster-scoped CRD read by the AWC Console to drive the deploy wizard; applying a Blueprint alone does not create workloads (no operator reconciler).

### Identity

| Field | Purpose |
|-------|---------|
| `metadata.name` | Internal blueprint id (`puppygraph`) |
| `spec.owner` | Vendor name |
| `spec.displayName` | Marketplace title |
| `spec.description` | Marketplace subtitle — **review for 1.0** |

### `versionMatrix`

Maps UI “version” dropdown to engine versions:

```yaml
versionMatrix:
  - displayVersion: "0.2.0"
    instances:
      - name: "puppygraph"
        version: "0.2.0"
```

`instances[].name` must match `spec.instances[].name`. `version` must exist in `engine.yaml` `versionCatalog`.

**For 1.0:** Add row e.g. `displayVersion: "1.0.0"` → engine version `1.0.0`.

### `spec.instances`

```yaml
instances:
  - name: "puppygraph"
    engine: "puppygraph-plugin"
```

Single-engine blueprint (no multi-engine bundle).

### `spec.cluster`

Requirements for **new Taikun cluster** created at deploy time.

#### `kubernetesVersion`

The ACE Technical Preview doc examples use semver ranges (e.g. `>= 1.24.0`). For marketplace deploy on current AWC builds, Cloudera will specify the supported **exact** version string (e.g. `v1.35.0`) for your target environment.

Placeholder in this package: `"<KUBERNETES_VERSION>"` — set per deployment environment.

#### `nodeGroups` — `puppygraph-compute`

| Field | Current value | AWC uses it for |
|-------|---------------|-----------------|
| `category` | `worker` | Worker node pool (not control plane) |
| `nodeCount.default` | 2 | Default worker count in UI |
| `resources.minimum.cpu` | `16` | Flavor filter + validation |
| `resources.minimum.memory` | `64Gi` | Flavor filter + validation |
| `storage.disk.default` | `200Gi` | Node root/data disk size |

**Review for 1.0:**

- Are 16 CPU / 64Gi still correct per pod requests in chart 1.0?
- Minimum vs recommended for dev/HA?
- GPU field (`hasGPU: false`) — any GPU SKUs in 1.0?

---

## `chartcatalog.yaml` — ChartCatalog

**API:** `ecosystem.awc.cloudera.com/v1alpha9` / `kind: ChartCatalog`

Points ACE to the **OCI Helm chart** location.

| Field | Meaning |
|-------|---------|
| `metadata.name` | Referenced by `engine.yaml` `chartCatalog` |
| `spec.charts[].id` | Logical id (`puppygraph`) — used in templates as `Chart.puppygraph` |
| `registry` | OCI registry host (no `oci://` prefix) |
| `repository` | Path to chart in registry |
| `version` | Chart semver |

**Partner action:** Replace `<REGISTRY_HOST>` and `<REGISTRY_NAMESPACE>` before publish.

**For 1.0:** Bump `version` to chart 1.0.x; consider new catalog name `puppygraph-charts-1-0-0`.

---

## `imagecatalog.yaml` — ImageCatalog

**API:** `ecosystem.awc.cloudera.com/v1alpha9` / `kind: ImageCatalog`

Points ACE to the **container image** for PuppyGraph pods.

| Field | Meaning |
|-------|---------|
| `metadata.name` | Referenced by `engine.yaml` `imageCatalog` |
| `spec.images[].id` | Logical id (`puppygraph`) — used as `Image.puppygraph` |
| `registry` / `repository` / `tag` | Image pull spec |

**Important:** Image must match chart 1.0 expectations. Build for **`linux/amd64`** unless AWC workers are arm64.

**For 1.0:** Update `tag` to 1.0 image tag; align `repository` path with your publishing convention.

---

## `role.yaml` — RBAC

Not an ACE CRD — standard Kubernetes RBAC installed with the engine bundle.

Grants **ACE operator** service account permission to manage resources the template creates:

| API group | Resources | Verbs |
|-----------|-----------|-------|
| `source.toolkit.fluxcd.io` | `helmrepositories` | full mutate set |
| `helm.toolkit.fluxcd.io` | `helmreleases` | full mutate set |
| `gateway.networking.k8s.io` | `httproutes` | full mutate set |
| `security.awc.cloudera.com` | `authconfigs` | full mutate set |
| `""` | `configmaps` | full mutate set |

**Review for 1.0:** If template adds `Secret`, `Service`, `StatefulSet`, or other resources managed by operator directly (unusual — chart usually owns these via Helm), RBAC may need extension. Current design lets **Helm** own workload RBAC inside the chart.

---

## `examples/instance.yaml` — EngineInstance

**API:** `ecosystem.awc.cloudera.com/v1alpha9` / `kind: EngineInstance`

Example for **direct apply** on a cluster that already has ACE operator + engine installed (bypasses AWC UI):

```bash
kubectl apply -f examples/instance.yaml -n <namespace>
```

| Field | Notes |
|-------|--------|
| `spec.engine` | Must match `engine.yaml` metadata.name |
| `spec.version` | Must match `versionCatalog` / blueprint version |
| `spec.config` | Keys must match `configSchema.properties` |

**Review for 1.0:** Update `version` and config defaults for 1.0 testing.

---

## How catalogs, engine, and blueprint connect

```text
blueprint.yaml                    engine.yaml
  versionMatrix ──version──►      versionCatalog
  instances[].engine ─────────►   metadata.name (puppygraph-plugin)
                                  │
                                  ├─ chartCatalog ──► chartcatalog.yaml
                                  └─ imageCatalog ──► imagecatalog.yaml

User deploy (UI) ──► EngineInstance
                       spec.engine + spec.version + spec.config
                              │
                              ▼
                     ACE operator renders engine.yaml template
                              │
                              ▼
                     Flux HelmRelease installs chartcatalog chart
                     with imagecatalog image + configSchema values
```

---

## Version bump checklist (0.2.0 → 1.0)

When PuppyGraph 1.0 is ready, update **all** of the following consistently:

1. `chartcatalog.yaml` — chart `version`
2. `imagecatalog.yaml` — image `tag` (and repository if changed)
3. `engine.yaml` — `versionCatalog`, `buildVersion`, optional new catalog names
4. `blueprint.yaml` — `versionMatrix`, `displayVersion`
5. `examples/instance.yaml` — `spec.version`
6. `configSchema` + `template` — Helm values / env mapping for 1.0 chart
7. `spec.provides` URLs if service naming changed
8. `blueprint.yaml` descriptions and resource minimums

Then republish engine + blueprint OCI bundles to marketplace registry.

---

## Reference: upstream PuppyGraph Helm chart

This ACE plugin wraps the official chart (currently **0.2.0** track):

- Chart repo: https://puppygraph.github.io/puppygraph-helm-chart/

For 1.0, diff your chart's `values.yaml` against the `ConfigMap` section in `engine.yaml` `template`.

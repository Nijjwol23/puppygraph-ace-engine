# PuppyGraph ACE Engine for Cloudera Anywhere Cloud (AWC)

ACE plugin that packages **PuppyGraph 1.1.0** for deployment through the **AWC Marketplace**.

| Artifact | Version |
|----------|---------|
| Engine / Blueprint (marketplace) | `1.1.0` |
| Helm chart | `1.0.0` |
| Container image tag | `1.1.0` |

## Directory layout

| File | Role |
|------|------|
| `engine.yaml` | ACE Engine — Flux HelmRelease template, config schema, health checks |
| `blueprint.yaml` | Marketplace listing — cluster sizing, K8s version placeholder |
| `chartcatalog.yaml` | OCI Helm chart pointer |
| `imagecatalog.yaml` | Container image pointer |
| `role.yaml` | RBAC for ACE operator |
| `examples/instance.yaml` | Example EngineInstance for direct testing |

## Before you publish

1. Mirror the **PuppyGraph Helm chart 1.0.0** and **image 1.1.0** (`linux/amd64`) to your OCI registry.
2. Update `chartcatalog.yaml` and `imagecatalog.yaml` — replace `<REGISTRY_HOST>` and `<REGISTRY_NAMESPACE>`.
3. Set `blueprint.yaml` `kubernetesVersion` to a version supported by your AWC environment.
4. Validate and publish with the Cloudera `awc-marketplace` CLI:

```bash
awc-marketplace validate /path/to/this/folder
awc-marketplace validate --blueprint /path/to/this/folder/blueprint.yaml

awc-marketplace publish --force --push --version 1.1.0 \
  --destination-registry <your-registry> \
  --namespace <your-namespace>/awc-marketplace \
  /path/to/this/folder

awc-marketplace publish --force --push --version 1.1.0 \
  --destination-registry <your-registry> \
  --namespace <your-namespace>/awc-marketplace \
  --blueprint /path/to/this/folder/blueprint.yaml
```

5. Restart AWC console (or wait for marketplace sync) and deploy from the Marketplace UI.

## Architecture (1.x)

PuppyGraph 1.x on AWC deploys **controlplane + leader + compute** pods (not the 0.x cluster-proxy layout). The UI is exposed via Gateway API HTTPRoute to the controlplane service on port 8081.

## Worker sizing

Blueprint minimum: **16 CPU / 64Gi** per worker node. Smaller instance types may leave compute pods `Pending`.

## Connect to Iceberg

After deploy, configure an **Apache Iceberg** catalog in the PuppyGraph UI (Iceberg REST → Cloudera catalog or Apache Polaris). No changes to this ACE engine bundle are required for catalog connectivity.

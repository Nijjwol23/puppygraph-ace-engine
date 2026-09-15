# PuppyGraph ACE Engine for Cloudera Anywhere Cloud (AWC) — v1.1

ACE plugin that packages **PuppyGraph 1.x** for deployment through the **AWC Marketplace**.
Wraps the official Helm chart from [puppygraph-helm-chart](https://puppygraph.github.io/puppygraph-helm-chart/).

**Branch:** `release/1.1` · **Tag:** `v1.1.0`

## Validated versions

| Artifact | Version |
|----------|---------|
| Marketplace engine / blueprint | `1.1.0` |
| Upstream Helm chart | `1.0.0` (`puppygraph/puppygraph`) |
| Container image tag | `1.1.0` |
| Architecture | controlplane + leader + compute (PuppyGraph 1.x) |

Validated on AWC sandbox (`a26811`) — workload cluster `puppygraphv13`, Jul 2026.

> **Legacy 0.x plugin:** see the [`main`](https://github.com/Nijjwol23/puppygraph-ace-engine/tree/main) branch (chart `0.2.0`, image `0.111`).

## What this is

| Included | Not included |
|----------|--------------|
| ACE `Engine`, `Blueprint`, catalogs, RBAC | Cloudera-internal kubeconfigs or registry credentials |
| Flux `HelmRelease` deploy template | AWC platform / Taikun install |
| Operational runbooks | General PuppyGraph product docs |

## Quick start

```bash
git clone -b release/1.1 https://github.com/Nijjwol23/puppygraph-ace-engine.git
cd puppygraph-ace-engine
```

1. Mirror **Helm chart** (`puppygraph-1.0.0.tgz` or upstream `1.0.0`) and **image** (`1.1.0`, `linux/amd64`) to your OCI registry.
2. Edit `chartcatalog.yaml` and `imagecatalog.yaml` — replace `<REGISTRY_HOST>` and `<REGISTRY_NAMESPACE>`.
3. Set exact `kubernetesVersion` in `blueprint.yaml` for your Taikun cluster.
4. Publish with `awc-marketplace publish` — see [RUNBOOK.md](./RUNBOOK.md).

## Docs

| Document | Purpose |
|----------|---------|
| [RUNBOOK.md](./RUNBOOK.md) | Marketplace publish, AWC deploy, troubleshooting |
| [DEPLOYMENT-COMMANDS.md](./DEPLOYMENT-COMMANDS.md) | Command log from validated sandbox deploys |
| [TAIKUN-WORKLOAD-EXTERNAL-DNS-GAP.md](./TAIKUN-WORKLOAD-EXTERNAL-DNS-GAP.md) | external-dns / Route53 gap on new workload clusters |

## Component summary

| Aspect | Detail |
|--------|--------|
| Engine name | `puppygraph-plugin` |
| Blueprint | `puppygraph` |
| UI URL | `https://puppygraph-<namespace>.apps.<cluster-domain>` |
| Backend service (1.x) | `<name>-controlplane-service:8081` |

## Minimum sizing (dev)

| Tier | CPU | Memory |
|------|-----|--------|
| Worker node (minimum) | 8 vCPU | 32 GiB |
| Worker node (recommended) | 16 vCPU | 64 GiB |
| Leader pod | 2 | 8 GiB |
| Compute pod | 6 | 24 GiB |
| PVC | — | 200 GiB |

For AWC marketplace publishing and test environments, coordinate with your Cloudera AWC integration contact.

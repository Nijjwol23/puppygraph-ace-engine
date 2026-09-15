# PuppyGraph ACE Engine for Cloudera Anywhere Cloud (AWC)

Public ACE plugin packaging for deploying **PuppyGraph** through the **AWC Marketplace**.

## Which version to use

| Branch / tag | PuppyGraph | Helm chart | Image | Use when |
|--------------|------------|------------|-------|----------|
| **[`release/1.1`](https://github.com/Nijjwol23/puppygraph-ace-engine/tree/release/1.1)** · [`v1.1.0`](https://github.com/Nijjwol23/puppygraph-ace-engine/releases/tag/v1.1.0) | **1.1.0** | **1.0.0** | **1.1.0** | **Current — AWC-validated 1.x architecture** |
| [`main`](https://github.com/Nijjwol23/puppygraph-ace-engine/tree/main) | 0.111 | 0.2.0 | 0.111 | Legacy 0.x only |

```bash
# Recommended for new AWC deployments
git clone -b release/1.1 https://github.com/Nijjwol23/puppygraph-ace-engine.git
cd puppygraph-ace-engine
```

See the [release/1.1 README](https://github.com/Nijjwol23/puppygraph-ace-engine/blob/release/1.1/README.md) for publish steps, sizing, and runbooks.

## What this repo contains

ACE `Engine`, `Blueprint`, `ChartCatalog`, `ImageCatalog`, and RBAC YAML that wrap the upstream [PuppyGraph Helm chart](https://puppygraph.github.io/puppygraph-helm-chart/) for Flux-based deploy on AWC workload clusters.

For AWC marketplace publishing and test environments, coordinate with your Cloudera AWC integration contact.

# Taikun workload cluster: external-dns bootstrap gap

**Audience:** Taikun / AWC platform  
**Environment:** tpm-pup (`a26811.test.cldr.work`), ACE marketplace workload clusters  
**Observed:** 2026-06 (v9), 2026-07 (v13) — **reproducible on each new workload cluster**

---

## Summary

AWC **management** clusters appear to run **external-dns** with AWS credentials and region configured, so console and platform DNS work. **Taikun-provisioned workload clusters** deploy **external-dns** in namespace `external-dns`, but the deployment is **not bootstrapped** with Route53 credentials or `AWS_DEFAULT_REGION`. external-dns runs but **never creates Route53 records** for HTTPRoute hostnames under `*.apps.<cluster-domain>`.

Customer-facing symptoms: deploy succeeds, HTTPRoute and Istio gateway are healthy, but **browser URL does not resolve** (`NXDOMAIN` / `ERR_NAME_NOT_RESOLVED`).

This is **not** an ACE engine or PuppyGraph chart issue. The app is reachable when the Istio gateway IP is used with the correct `Host` header.

---

## Expected behavior

1. User deploys an experience from AWC console → Taikun creates a **workload** Kubernetes cluster.
2. Platform installs Istio (`default-awc` gateway), **external-dns**, Flux, ACE operator, etc.
3. ACE creates an **HTTPRoute** with hostname e.g.  
   `puppygraph-<namespace>.apps.<workload-cluster-domain>`.
4. **external-dns** observes the route and **creates/updates** a Route53 record pointing at the ingress/gateway.
5. Corporate DNS (or Route53) resolves the hostname; user opens HTTPS URL.

---

## Actual behavior

| Component | Status on workload cluster |
|-----------|----------------------------|
| Pods / HelmRelease / EngineInstance | OK |
| HTTPRoute → backend Service | OK |
| Istio Gateway (ELB) | OK — private IP in AWS |
| Route53 record for HTTPRoute hostname | **Missing** |
| external-dns | Pod **Running**, logic **failing every reconcile** |

**external-dns logs (repeating ~every 30s):**

```text
Failed to do run once: soft error
records retrieval failed: soft error
failed to list hosted zones: operation error Route 53: ListHostedZones,
failed to resolve service endpoint, endpoint rule error,
Invalid Configuration: Missing Region
(consecutive soft errors: NNNN)
```

**Client:**

```text
dig +short <httproute-hostname>   → (empty)
nslookup                         → NXDOMAIN
```

---

## Proof the gap is DNS-only (not the app)

On the **workload** kubeconfig:

```bash
GW=$(kubectl get gateway -n istio-ingress default-awc -o jsonpath='{.status.addresses[0].value}')
IP=$(dig +short "$GW" | head -1)
HOST=<hostname from HTTPRoute>

curl -sk --resolve "${HOST}:443:${IP}" "https://${HOST}/" -w "HTTP %{http_code}\n"
# Observed: HTTP 200 (PuppyGraph UI HTML)
```

Gateway is typically a **private** ELB (`10.119.x.x`); VPN may still be required after DNS is fixed.

---

## Root cause (as observed)

On the **management** AWC cluster (same tpm-pup estate), namespace `external-dns` includes:

- Secret **`external-dns-route53`** (AWS access key material for Route53)
- Deployment **external-dns** with env vars **`AWS_ACCESS_KEY_ID`**, **`AWS_SECRET_ACCESS_KEY`**, **`AWS_DEFAULT_REGION`** (e.g. `us-west-2`)

On **new workload** clusters, external-dns is present but **without** that secret and **without** region/credential env → Route53 API cannot be called.

**Gap:** Workload cluster bootstrap does **not** replicate the management external-dns AWS configuration (or equivalent IRSA/instance role wired the same way).

---

## Manual fix (per workload cluster)

Until bootstrap is fixed, operators copy configuration from **management** to **workload**:

```bash
# 1) Export secret from MANAGEMENT cluster
export KUBECONFIG=<management-kubeconfig>   # e.g. tpm-pup AWC management
kubectl get secret external-dns-route53 -n external-dns -o yaml \
  | grep -v '^\s*resourceVersion:\|^\s*uid:\|^\s*creationTimestamp:' \
  > /tmp/external-dns-route53.yaml

# 2) Apply on WORKLOAD cluster
export KUBECONFIG=<workload-kubeconfig>     # per Taikun deploy / downloaded kubeconfig
kubectl apply -f /tmp/external-dns-route53.yaml

# 3) Patch external-dns deployment
kubectl patch deployment external-dns -n external-dns --type='json' -p='[
  {
    "op": "add",
    "path": "/spec/template/spec/containers/0/env",
    "value": [
      {"name": "AWS_ACCESS_KEY_ID", "valueFrom": {"secretKeyRef": {"name": "external-dns-route53", "key": "aws-access-key-id"}}},
      {"name": "AWS_SECRET_ACCESS_KEY", "valueFrom": {"secretKeyRef": {"name": "external-dns-route53", "key": "aws-secret-access-key"}}},
      {"name": "AWS_DEFAULT_REGION", "value": "us-west-2"}
    ]
  }
]'

# 4) Verify
kubectl rollout status deployment/external-dns -n external-dns
kubectl logs -n external-dns deploy/external-dns --tail=20
# Expect CREATE/UPDATE for HTTPRoute hostnames, not Missing Region

dig +short <httproute-hostname>
```

**Note:** If the deployment already has a partial `env` block, JSON patch `add` may fail; merge env via Helm/bootstrap instead.

**Laptop workaround (not a cluster fix):** `/etc/hosts` with gateway IP + HTTPRoute hostname (VPN required for private ELB).

---

## Reproduction instances (tpm-pup)

| Workload | Context (example) | Experience NS | HTTPRoute hostname (example) | Gateway IP (example) |
|----------|-------------------|---------------|------------------------------|----------------------|
| v9 | `puppygraph-v9-2390-8114` | `puppygraphv9` | `puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work` | `10.119.49.169` |
| v13 | `puppygraphv13-2390-10776` | `puppygraphv13` | `puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work` | `10.119.51.14` |

Both clusters showed **Missing Region** in external-dns logs until the manual fix above.

---

## Request to Taikun / AWC platform

1. **Bootstrap workload clusters** so `external-dns` in `external-dns` namespace is equivalent to management AWC:
   - Route53 credentials (secret or IRSA) and **`AWS_DEFAULT_REGION`** (or region from cluster metadata).
2. **Acceptance:** After a new workload cluster is created (no manual patch):
   - `kubectl logs -n external-dns deploy/external-dns` shows successful hosted-zone sync.
   - Deploy any ACE experience with an HTTPRoute → `dig +short <hostname>` returns a record within SLA.
3. **Documentation:** If intentional gap remains, document mandatory post-provision step for AWC/ACE partners.

---

## References (internal)

- `DEPLOYMENT-COMMANDS.md` §8.1 (v13 diagnose), §9 (patch)
- `RUNBOOK.md` §10.2, §12.3

# PuppyGraph on AWC — Command Reference & Workarounds

Command log from the **tpm-pup / puppygraph-v9** onboarding (2026-06).  
Each section explains **what we ran**, **why**, and **when to use it again**.

**Related docs:** [RUNBOOK.md](./RUNBOOK.md) (procedures), [README.md](./README.md) (overview).

---

## Table of contents

1. [Kubeconfig: management vs workload](#1-kubeconfig-management-vs-workload)
2. [Marketplace publish & blueprint fix](#2-marketplace-publish--blueprint-fix)
3. [Deploy job (management cluster)](#3-deploy-job-management-cluster)
4. [Harbor / docker-private network (bootstrap failures)](#4-harbor--docker-private-network-bootstrap-failures)
5. [Workload cluster health checks (v9)](#5-workload-cluster-health-checks-v9)
6. [Image architecture fix (arm64 → amd64)](#6-image-architecture-fix-arm64--amd64)
7. [Helm / Flux recovery (Stalled HelmRelease)](#7-helm--flux-recovery-stalled-helmrelease)
8. [PuppyGraph URL & DNS workarounds](#8-puppygraph-url--dns-workarounds)
9. [external-dns patch (workload cluster)](#9-external-dns-patch-workload-cluster)
10. [ACE operator inspection](#10-ace-operator-inspection)
11. [Console / marketplace](#11-console--marketplace)
12. [Doc generation (RUNBOOK.docx)](#12-doc-generation-runbookdocx)
13. [Quick reference: which kubeconfig?](#13-quick-reference-which-kubeconfig)

---

## 1. Kubeconfig: management vs workload

**Why:** Almost every mistake was using the wrong cluster. Deploy jobs run on **management**; PuppyGraph, ACE operator, and DNS run on **workload**.

```bash
# Management — AWC console, deploy jobs, marketplace sync
export KUBECONFIG=/Users/njlamsal/cloudera/awc/ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml
kubectl config current-context
# → tpm-pup-aws-awc-proj-2390-7717

# Workload — PuppyGraph v9, ACE operator, external-dns, gateway
export KUBECONFIG=/Users/njlamsal/Downloads/puppygraph-v9-kube-config.yaml
kubectl config current-context
# → puppygraph-v9-2390-8114
```

**Verify you’re on the right cluster:**

```bash
kubectl get nodes -o custom-columns=NAME:.metadata.name,VERSION:.status.nodeInfo.kubeletVersion,ARCH:.status.nodeInfo.architecture

# Management: awc-console pods exist
kubectl get pods -n awc-core | grep awc-console

# Workload: ace-operator-system exists, no awc-console
kubectl get ns ace-operator-system
```

---

## 2. Marketplace publish & blueprint fix

**Why:** Blueprint had `kubernetesVersion: ">= 1.24.0"` which broke deploy API validation. Fixed to exact Taikun version and republished.

**Edit** `blueprint.yaml`:

```yaml
cluster:
  kubernetesVersion: "v1.35.0"   # exact version from Taikun UI — NOT ">= 1.24.0"
```

**Publish blueprint only** (after edit):

```bash
cd /Users/njlamsal/cloudera/awc/awc-marketplace-spec

REGISTRY=docker-sandbox.infra.cloudera.com
NAMESPACE=nijjwol-awc
VERSION=0.2.0

./awc-marketplace publish --force --push --version "${VERSION}" \
  --blueprint ../ace-engines/puppygraph/blueprint.yaml \
  --destination-registry "${REGISTRY}" \
  --namespace "${NAMESPACE}" \
  --instance puppygraph=puppygraph-plugin:"${VERSION}"
```

**Why restart console:** Pick up new blueprint in marketplace DB.

```bash
export KUBECONFIG=/Users/njlamsal/cloudera/awc/ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml
kubectl rollout restart deployment/awc-console -n awc-core
kubectl rollout status deployment/awc-console -n awc-core
```

**Before deploy:** UI Kubernetes dropdown must show **`v1.35.0`** (or current Taikun version), not `>= 1.24.0`.

---

## 3. Deploy job (management cluster)

**Why:** Marketplace deploy creates a short-lived Job in `awc-core`. Logs show steps 1–9. Job deleted ~30s after finish — tail **during** deploy.

```bash
export KUBECONFIG=/Users/njlamsal/cloudera/awc/ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml

# Start BEFORE clicking Deploy in UI
kubectl get pods -n awc-core -w | grep deploy

# When pod appears (example v9):
kubectl logs -n awc-core deploy-puppygraphv9-1782137757-jknnb -f

# After job exits (if still there):
kubectl logs -n awc-core deploy-puppygraphv9-1782137757-jknnb --tail=100
```

**Why `grep deploy` returned nothing:** Wrong kubeconfig (workload), or job already finished and was garbage-collected.

**Deploy steps (reference):**

| Step | Meaning |
|------|---------|
| 1–3 | Taikun project, nodes, commit |
| 4 | Wait cluster Ready |
| 5 | Kubeconfig create/download |
| 6 | Bootstrap: cert-manager, istio, knox, **ace-operator** |
| 7–8 | ACE manifests, Engine CRDs |
| 9 | EngineInstance → Running (30 min timeout) |

---

## 4. Harbor / docker-private network (bootstrap failures)

**Why:** Steps 6–8 failed with `TLS handshake timeout` or `connection reset by peer` pulling OCI charts from `docker-private`. Root cause: bad Harbor VIP **`10.81.122.215`** still in DNS rotation; **`10.81.118.29`** healthy.

**DNS chain:**

```text
docker-private.infra.cloudera.com
  → docker-private-build.kubecat-v2-longrunning-eks-prod-us-west-2.kc.cloudera.com
       ├─ 10.81.118.29   OK (HTTP 401)
       └─ 10.81.122.215  BROKEN (reset/timeout)
```

**Pin-test from management `awc-core` pod:**

```bash
export KUBECONFIG=/Users/njlamsal/cloudera/awc/ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml

for ip in 10.81.118.29 10.81.122.215; do
  echo "=== $ip ==="
  kubectl run reg-test-$RANDOM -n awc-core --rm -i --restart=Never \
    --image=curlimages/curl -- \
    curl -sS -o /dev/null -w "HTTP=%{http_code}\n" --max-time 15 \
    --resolve docker-private.infra.cloudera.com:443:$ip \
    https://docker-private.infra.cloudera.com/v2/
done
```

**Cert-manager manifest URL test (management):**

```bash
kubectl run reg-test -n awc-core --rm -it --restart=Never \
  --image=curlimages/curl -- \
  curl -v --max-time 30 \
  "https://docker-private.infra.cloudera.com/v2/cloudera-thirdparty-helm/dsp-foundational/cert-manager/manifests/1.20.0-dsp.2"
# 401 = network OK; reset/timeout = Harbor VIP issue
```

**Why workload curl could succeed while deploy failed:** Deploy job runs on **management** pods; network path to Harbor can differ from workload cluster egress.

**Workaround:** Retry deploy (v8, v9) when pin-test hits `.29`. **Permanent fix:** platform ticket to drain/repair `10.81.122.215`.

---

## 5. Workload cluster health checks (v9)

**Why:** After step 5, download workload kubeconfig and inspect bootstrap + PuppyGraph.

```bash
export KUBECONFIG=/Users/njlamsal/Downloads/puppygraph-v9-kube-config.yaml

kubectl get nodes
kubectl get ns
kubectl get pods -A | grep -vE 'kube-system|ccf-monitoring|flux-system'

# ACE / PuppyGraph
kubectl get engineinstance -n puppygraphv9
kubectl get helmrelease -n puppygraphv9
kubectl get pods -n puppygraphv9 -w

# Worker CPU (must be ≥ 16 allocatable for PuppyGraph)
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.allocatable.cpu}{"\n"}{end}'
```

**Registry test from workload** (proved egress OK even when management failed):

```bash
kubectl run reg-test --rm -it --restart=Never --image=curlimages/curl -- \
  curl -v --max-time 30 https://docker-private.infra.cloudera.com/v2/
# HTTP 401 = OK
```

---

## 6. Image architecture fix (arm64 → amd64)

**Why:** Pods crash-looped with `exec /usr/bin/bash: exec format error`. Image pushed from Mac was **arm64**; AWS nodes are **amd64**.

**Diagnose locally:**

```bash
docker pull docker-sandbox.infra.cloudera.com/nijjwol-awc/images/puppygraph:0.111
docker image inspect docker-sandbox.infra.cloudera.com/nijjwol-awc/images/puppygraph:0.111 \
  --format 'Architecture: {{.Architecture}}'
# Was: arm64
```

**Diagnose on cluster:**

```bash
kubectl logs -n puppygraphv9 puppygraphv9-leader-0 --tail=5
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.nodeInfo.architecture}{"\n"}{end}'
```

**Fix — re-push amd64:**

```bash
docker login docker-sandbox.infra.cloudera.com

docker pull --platform linux/amd64 puppygraph/puppygraph:0.111
docker image inspect puppygraph/puppygraph:0.111 --format 'Architecture: {{.Architecture}}'
# Must print: amd64

docker tag puppygraph/puppygraph:0.111 \
  docker-sandbox.infra.cloudera.com/nijjwol-awc/images/puppygraph:0.111
docker push docker-sandbox.infra.cloudera.com/nijjwol-awc/images/puppygraph:0.111
```

**Restart pods** (no full redeploy needed):

```bash
export KUBECONFIG=/Users/njlamsal/Downloads/puppygraph-v9-kube-config.yaml
kubectl delete pod -n puppygraphv9 puppygraphv9-leader-0 puppygraphv9-compute-0
kubectl get pods -n puppygraphv9 -w
```

---

## 7. Helm / Flux recovery (Stalled HelmRelease)

**Why:** Helm install timed out (15m × 4 retries) while image was crash-looping. Flux marked release **Stalled / RetriesExceeded**. Pods were healthy after amd64 fix, but `EngineInstance` stayed **Installing** and deploy job timed out at step 9.

**Check state:**

```bash
kubectl get helmrelease -n puppygraphv9
kubectl get engineinstance -n puppygraphv9
# HelmRelease READY=False, Stalled; EngineInstance Installing
```

**Annotate alone did NOT work** — terminal stalled state requires clearing failed Helm secret + spec bump.

**Recovery (validated on v9):**

```bash
export KUBECONFIG=/Users/njlamsal/Downloads/puppygraph-v9-kube-config.yaml

# 1) Confirm pods Running first
kubectl get pods -n puppygraphv9

# 2) Remove failed Helm release record (keeps StatefulSets/pods)
kubectl delete secret -n puppygraphv9 sh.helm.release.v1.puppygraphv9.v1

# 3) Bump install retries (new generation, clears Stalled)
kubectl patch helmrelease -n puppygraphv9 puppygraphv9 --type merge -p '{
  "spec": {
    "install": {
      "remediation": { "retries": 10, "retry": true }
    }
  }
}'

# 4) Force Flux reconcile
kubectl annotate helmrelease -n puppygraphv9 puppygraphv9 \
  reconcile.fluxcd.io/requestedAt="$(date +%s)" --overwrite
kubectl annotate helmrelease -n puppygraphv9 puppygraphv9 \
  reconcile.fluxcd.io/forceAt="$(date -u +%Y-%m-%dT%H:%M:%SZ)" --overwrite

# 5) Watch
kubectl get helmrelease -n puppygraphv9 -w
kubectl get engineinstance -n puppygraphv9 -w
```

**Success output:**

```text
HelmRelease READY=True  Helm install succeeded for release puppygraphv9/puppygraphv9.v1
EngineInstance PHASE=Running
```

**Plan B (suspend / resume):**

```bash
kubectl patch helmrelease -n puppygraphv9 puppygraphv9 --type merge -p '{"spec":{"suspend":true}}'
kubectl delete secret -n puppygraphv9 sh.helm.release.v1.puppygraphv9.v1 --ignore-not-found
kubectl patch helmrelease -n puppygraphv9 puppygraphv9 --type merge \
  -p '{"spec":{"suspend":false,"install":{"remediation":{"retries":10,"retry":true}}}}'
```

**Flux controller logs (if stuck):**

```bash
kubectl logs -n flux-system deployment/helm-controller --tail=30 | grep puppygraph
```

---

## 8. PuppyGraph URL & DNS workarounds

**Why:** Browser `ERR_NAME_NOT_RESOLVED` — external-dns never created Route53 record (see §9).

**Get URL from cluster:**

```bash
kubectl get httproute -n puppygraphv9 puppygraphv9-httproute \
  -o jsonpath='{.spec.hostnames[0]}'; echo

kubectl get engineinstance -n puppygraphv9 puppygraphv9 \
  -o jsonpath='{.status.provides.capabilities[?(@.name=="puppygraphUi")].value}'
```

**v9 URL:**

```text
https://puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work
```

**Get gateway IP (for hosts file):**

```bash
kubectl get gateway -n istio-ingress default-awc \
  -o jsonpath='{.status.addresses[0].value}'; echo
# → ELB hostname; resolve:
dig +short k8s-istioing-defaulta-ae15d9e27e-f8a60ee4a5e6f206.elb.us-west-2.amazonaws.com
# → 10.119.49.169 (private; VPN required)
```

**curl test (proves app works without DNS):**

```bash
curl -vk --resolve puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work:443:10.119.49.169 \
  https://puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work/
# HTTP 200 + PuppyGraph HTML
```

**Browser workaround — `/etc/hosts` (VPN on):**

```text
10.119.49.169  puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work
```

```bash
sudo sh -c 'echo "10.119.49.169  puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work" >> /etc/hosts'
```

**Login (blueprint default):** `puppygraph` / `changeme`

### 8.1 v13 (PuppyGraph 1.1.0) — diagnose & fix URL (verified 2026-07-23)

**Context:** Deploy succeeded (`EngineInstance` Running, chart `puppygraph@1.0.0`) but UI URL did not resolve.

**Kube context ≠ namespace:** context `puppygraphv13-2390-10776` is the **workload cluster**; CRs/pods live in namespace **`puppygraphv13`**.

```bash
export KUBECONFIG=~/.kube/puppygraph-v13-kube-config.yaml   # workload; adjust path
kubectl config current-context   # e.g. puppygraphv13-2390-10776

export NS=puppygraphv13

kubectl get engineinstance -A
kubectl get helmrelease -A | grep -i puppy
kubectl get pods -n "$NS"
```

**URL and routing (1.x uses controlplane service, not cluster-proxy):**

```bash
kubectl get httproute -n "$NS" puppygraphv13-httproute \
  -o jsonpath='{.spec.hostnames[0]}'; echo

kubectl get engineinstance -n "$NS" puppygraphv13 \
  -o jsonpath='{.status.provides.capabilities[?(@.name=="puppygraphUi")].value}'; echo

kubectl get httproute -n "$NS" puppygraphv13-httproute -o yaml | grep -A6 backendRefs
# → puppygraphv13-controlplane-service:8081
```

**v13 hostname:**

```text
https://puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work
```

**Confirm DNS vs app (NXDOMAIN + external-dns Missing Region = cluster fix below):**

```bash
HOST=puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work

dig +short "$HOST"
nslookup "$HOST" 2>/dev/null | tail -3

kubectl logs -n external-dns deploy/external-dns --tail=25
# → failed to list hosted zones: ... Missing Region

GW=$(kubectl get gateway -n istio-ingress default-awc -o jsonpath='{.status.addresses[0].value}')
echo "Gateway: $GW"
IP=$(dig +short "$GW" | head -1)
echo "IP: $IP"

curl -sk --resolve "${HOST}:443:${IP}" "https://${HOST}/" -o /dev/null -w "HTTP %{http_code}\n"
curl -vk --resolve "${HOST}:443:${IP}" "https://${HOST}/" 2>&1 | tail -15
# v13 verified: HTTP 200, PuppyGraph HTML (gateway IP 10.119.51.14; VPN required)
```

**Browser workaround (immediate; VPN on):**

```bash
sudo sh -c 'echo "10.119.51.14  puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work" >> /etc/hosts'
```

Replace `10.119.51.14` with `$IP` from `dig +short` on the current gateway ELB if the cluster is recreated.

**Cluster fix:** apply §9 on the **v13 workload** kubeconfig (same commands as v9; `dig` target is the v13 hostname above).

---

## 9. external-dns patch (workload cluster)

**Why:** `external-dns` logs showed `Missing Region` for Route53 — no DNS records created for PuppyGraph hostname.

**Symptom:**

```bash
kubectl logs -n external-dns deploy/external-dns --tail=20
# failed to list hosted zones: ... Missing Region
```

**Fix — copy Route53 secret from management, patch deployment:**

```bash
# Copy secret from management cluster
export KUBECONFIG=/Users/njlamsal/cloudera/awc/ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml
kubectl get secret external-dns-route53 -n external-dns -o yaml \
  | grep -v '^\s*resourceVersion:\|^\s*uid:\|^\s*creationTimestamp:' \
  > /tmp/external-dns-route53.yaml

# Apply on workload cluster (v9 or v13 — use that deploy's kubeconfig)
export KUBECONFIG=~/.kube/puppygraph-v13-kube-config.yaml   # or puppygraph-v9-kube-config.yaml
kubectl apply -f /tmp/external-dns-route53.yaml

# Patch external-dns with AWS env (same as management AWC)
kubectl patch deployment external-dns -n external-dns --type='json' -p='[
  {
    "op": "add",
    "path": "/spec/template/spec/containers/0/env",
    "value": [
      {
        "name": "AWS_ACCESS_KEY_ID",
        "valueFrom": {
          "secretKeyRef": { "name": "external-dns-route53", "key": "aws-access-key-id" }
        }
      },
      {
        "name": "AWS_SECRET_ACCESS_KEY",
        "valueFrom": {
          "secretKeyRef": { "name": "external-dns-route53", "key": "aws-secret-access-key" }
        }
      },
      { "name": "AWS_DEFAULT_REGION", "value": "us-west-2" }
    ]
  }
]'

# Verify
kubectl rollout status deployment/external-dns -n external-dns
kubectl logs -n external-dns deploy/external-dns --tail=20
dig +short puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work
# or v9: dig +short puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work
```

**Note:** Same pattern was used earlier on **management** AWC cluster for console DNS. Each new **workload** cluster may need this manual step until bootstrap is fixed upstream.

---

## 10. ACE operator inspection

**Why:** Distinguish **ACE operator** (platform) from **PuppyGraph EngineInstance** (app). ACE operator lives on **workload** cluster only.

```bash
export KUBECONFIG=/Users/njlamsal/Downloads/puppygraph-v9-kube-config.yaml

kubectl get pods -n ace-operator-system
kubectl describe deployment -n ace-operator-system ace-operator-controller-manager
kubectl logs -n ace-operator-system -l control-plane=controller-manager --tail=50

# ACE CRDs the operator manages
kubectl api-resources | grep ecosystem.awc.cloudera.com
kubectl get engines
kubectl describe engine puppygraph-plugin
kubectl get engineinstances -A
```

**v9 ACE operator (healthy):**

```text
Image: docker-private.../cloudera/ace-controller:0.1.0-b108
Replicas: 2/2 Running
Helm release: ace-operator (namespace ace-operator-system)
```

**Not on management:**

```bash
export KUBECONFIG=/Users/njlamsal/cloudera/awc/ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml
kubectl get pods -n ace-operator-system   # NotFound / empty
```

---

## 11. Console / marketplace

```bash
export KUBECONFIG=/Users/njlamsal/cloudera/awc/ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml

# Marketplace registries
kubectl get secret awc-taikun-secrets -n awc-core \
  -o jsonpath='{.data.MARKETPLACE_REGISTRIES}' | base64 -d; echo

# Sync logs
kubectl logs -n awc-core deployment/awc-console --tail=200 | \
  grep -iE 'marketplace|registry|sync|puppygraph|error'

# LDAP required for deploy
kubectl get secret ldap-bootstrap-credentials -n awc-core
```

---

## 12. Doc generation (RUNBOOK.docx)

**Why:** Word export from generator script — **not** from RUNBOOK.md directly.

```bash
cd /Users/njlamsal/cloudera/awc/ace-engines/puppygraph

# Correct package: python-docx (NOT pip install docx)
pip install python-docx

# Use the Python that has python-docx (cdp-navigator example)
/Users/njlamsal/cdp-navigator/bin/python3.14 generate_runbook_docx.py
# → RUNBOOK.docx

pip uninstall docx   # optional — wrong unrelated package
```

**Source of truth:** `RUNBOOK.md` and this file. `generate_runbook_docx.py` may lag behind.

---

## 13. Quick reference: which kubeconfig?

| Task | Kubeconfig |
|------|------------|
| Deploy job logs | **Management** `tpm-pup-kubeconfig.yaml` |
| `awc-console`, marketplace sync | **Management** |
| Harbor VIP test from deploy path | **Management** `awc-core` pods |
| PuppyGraph pods, EngineInstance | **Workload** e.g. `puppygraph-v13-kube-config.yaml` (namespace ≠ context name) |
| ACE operator | **Workload** |
| external-dns, gateway, HTTPRoute | **Workload** |
| `/etc/hosts` / curl `--resolve` | Laptop + VPN (not kubectl) |

---

## Issue → command index

| Symptom | Section |
|---------|---------|
| `No resources found` for deploy pod | §1, §3 |
| `invalid Kubernetes version '>= 1.24.0'` | §2 |
| cert-manager TLS timeout / connection reset | §4 |
| `exec format error` in pod logs | §6 |
| Pods Pending (CPU) | §5 — use `r6i.8xlarge`+ workers |
| EngineInstance Installing, Helm Stalled | §7 |
| `ERR_NAME_NOT_RESOLVED` for UI URL | §8, §9 |
| ACE operator questions | §10 |
| Wrong cluster / context | §1, §13 |

---

## Document history

| Date | Notes |
|------|--------|
| 2026-06-22 | Initial command log from tpm-pup puppygraph-v9 deployment session |
| 2026-07-23 | §8.1 v13 URL diagnose + external-dns fix commands (1.1.0 / chart 1.0.0) |

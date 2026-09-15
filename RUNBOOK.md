# AWC Marketplace Runbook: PuppyGraph ACE Engine

**Command log:** [`DEPLOYMENT-COMMANDS.md`](./DEPLOYMENT-COMMANDS.md) — every kubectl/docker/patch workaround from the v9 deploy session.

> **Word version:** [`RUNBOOK.docx`](./RUNBOOK.docx) — regenerate with `generate_runbook_docx.py` (requires **`python-docx`**, not the PyPI package `docx`).  
> **Note:** The generator script embeds its own outline; **`RUNBOOK.md` is the source of truth** until the script is updated to match.
>
> ```bash
> pip install python-docx    # NOT: pip install docx
> python3.14 generate_runbook_docx.py   # use the venv Python that has python-docx
> ```

Internal Cloudera runbook for onboarding **PuppyGraph** as a third-party ACE solution on **Anywhere Cloud (AWC)** via the marketplace model (same pattern as CAI).

**Audience:** Cloudera SE / partner engineering / platform testers.  
**Validated environments:** pseteam AWC (`a26811`), **tpm-pup AWC** (`pse-tp`, puppygraph-v9, 2026-06).

---

## Table of contents

1. [Architecture overview](#1-architecture-overview)
2. [Why docker-sandbox first (not awc-demo)](#2-why-docker-sandbox-first-not-awc-demo)
3. [Prerequisites](#3-prerequisites)
4. [ACE plugin layout](#4-ace-plugin-layout)
5. [Stage artifacts in docker-sandbox](#5-stage-artifacts-in-docker-sandbox)
6. [Validate and publish marketplace bundles](#6-validate-and-publish-marketplace-bundles)
7. [Wire the AWC console to your registry](#7-wire-the-awc-console-to-your-registry)
8. [Verify marketplace sync](#8-verify-marketplace-sync)
9. [End-to-end deploy from Marketplace UI](#9-end-to-end-deploy-from-marketplace-ui)
10. [Post-deploy: URL, DNS, and browser access](#10-post-deploy-url-dns-and-browser-access)
11. [Troubleshooting](#11-troubleshooting)
12. [Platform / networking escalation](#12-platform--networking-escalation)
13. [Fallback: publish to awc-demo](#13-fallback-publish-to-awc-demo)
14. [Appendix: environments & cheat sheet](#14-appendix-environments--cheat-sheet)

---

## 1. Architecture overview

| Layer | What it is | PuppyGraph example |
|-------|------------|-------------------|
| **ACE plugin** | `Engine` + catalogs + optional `Blueprint` YAML in `ace-engines/` | `puppygraph-plugin` engine, `puppygraph` blueprint |
| **Marketplace publish** | `awc-marketplace publish` pushes engine/blueprint BOM to OCI | `engines/puppygraph-plugin:0.2.0`, `blueprints/puppygraph:0.2.0` |
| **Console sync** | `awc-console` reads `MARKETPLACE_REGISTRIES` from `awc-taikun-secrets` | Must include your OCI namespace path |
| **Runtime deploy** | User deploys from UI → **deploy-job** on **management** cluster → Taikun workload cluster → `EngineInstance` | Flux `HelmRelease` installs PuppyGraph chart `0.2.0` |

**Two Kubernetes clusters (critical):**

| Cluster | Kubeconfig | Use for |
|---------|------------|---------|
| **Management** (AWC console host) | e.g. `tpm-pup-kubeconfig.yaml` | Deploy job logs, `awc-console`, marketplace, `awc-core` |
| **Workload** (Taikun per deploy) | Downloaded per deploy, e.g. `puppygraph-v9-kube-config.yaml` | PuppyGraph pods, `EngineInstance`, `external-dns`, gateway |

Deploy job pods run on **management** `awc-core`. They are **short-lived** (`ttlSecondsAfterFinished` ~30s). Tail logs **during** deploy:

```bash
export KUBECONFIG=/path/to/management-kubeconfig.yaml
kubectl get pods -n awc-core -w | grep deploy
kubectl logs -n awc-core deploy-puppygraphv9-XXXXX -f
```

**Not used for ACE marketplace engines:**

- Taikun **Import Repository** UI — that is for catalog/deploy of Helm/OCI apps (e.g. `anywhere-cloud`), not ACE marketplace registration.

**Reference pattern:** `ace-engines/cai/` (CAI engine + blueprint).

---

## 2. Why docker-sandbox first (not awc-demo)

| Registry | Path | Typical use |
|----------|------|-------------|
| **`container.repository.cloudera.com`** | `cloudera/awc-marketplace/awc-demo` | Shared demo marketplace; **console already syncs this** |
| **`docker-sandbox.infra.cloudera.com`** | `<project>/…` (e.g. `nijjwol-awc`) | Personal/sandbox OCI for dev and partner testing |

**We used docker-sandbox first because:**

1. **No push access to `awc-demo`** — partner/SE accounts can publish to **docker-sandbox** under their project namespace; **OCI push to `awc-demo` requires elevated permissions**.
2. **Admin guidance** — multiple registries in `MARKETPLACE_REGISTRIES` are supported; interim workaround for single registry credential is **public read** on the sandbox Harbor project.
3. **Iterative dev** — validate engine/blueprint/catalog paths without touching shared demo content.

**Known limitation:** `docker-sandbox.infra.cloudera.com` is **corp/VPN DNS only** on some AWC VPCs. See [§11](#11-troubleshooting) and [§12](#12-platform--networking-escalation).

---

## 3. Prerequisites

### 3.1 Access and URLs

**pseteam (original):**

| Item | Value |
|------|--------|
| AWC console | https://console.pseteam.a26811.test.cldr.work/ |
| Kubeconfig (management) | `~/.kube/pseteam-aws-awc-proj-kube-config.yaml` |
| Console namespace | `awc-core` |

**tpm-pup (validated v9 deploy):**

| Item | Value |
|------|--------|
| AWC console | https://console.pse-tp.a26811.test.cldr.work/ |
| Kubeconfig (management) | `ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml` |
| Context | `tpm-pup-aws-awc-proj-2390-7717` |
| Console namespace | `awc-core` |
| Workload example (v9) | context `puppygraph-v9-2390-8114`, domain `puppygraph-v9.a26811.test.cldr.work` |

Always verify cluster before debugging:

```bash
kubectl config current-context
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.nodeInfo.kubeletVersion}{"\t"}{.status.nodeInfo.architecture}{"\n"}{end}'
```

### 3.2 Tools

```bash
cd /path/to/awc-marketplace-spec
make cli   # produces ./awc-marketplace
./awc-marketplace --help
```

Also required: `docker`, `helm` (v3, OCI), `kubectl`, **VPN** for docker-sandbox from a laptop.

### 3.3 Sandbox registry

| Item | Value |
|------|--------|
| Registry host | `docker-sandbox.infra.cloudera.com` |
| Project / namespace | `nijjwol-awc` |
| Harbor project | Set to **public** for console pull (single cred limitation) |

### 3.4 VPN

```bash
nslookup docker-sandbox.infra.cloudera.com
# Off VPN: NXDOMAIN — connect VPN before login/publish
```

---

## 4. ACE plugin layout

Directory: `ace-engines/puppygraph/`

| File | Purpose |
|------|---------|
| `engine.yaml` | `puppygraph-plugin` — Flux `HelmRelease`, `AuthConfig`, `HTTPRoute`, `configSchema` |
| `blueprint.yaml` | Marketplace listing, `versionMatrix`, **cluster sizing & K8s version** |
| `chartcatalog.yaml` | OCI path to mirrored PuppyGraph Helm chart |
| `imagecatalog.yaml` | OCI path to mirrored PuppyGraph image |
| `role.yaml` | ACE role bindings |
| `examples/instance.yaml` | Local `EngineInstance` test |

**Versions:**

- Engine / blueprint marketplace version: **`0.2.0`**
- Helm chart: **`puppygraph` `0.2.0`**
- Image tag: **`0.111`**

### 4.1 Blueprint: Kubernetes version (important)

Use an **exact** Taikun-supported version (e.g. `v1.33.5`, `v1.35.0`). **Do not** use semver constraints like `>= 1.24.0`:

```yaml
cluster:
  kubernetesVersion: "v1.35.0"   # match Taikun dropdown in UI
```

| Format | App details API | Deploy API (`POST /deployApp`) |
|--------|-----------------|--------------------------------|
| `">= 1.24.0"` | May work if Taikun intersects | **Fails** — `invalid Kubernetes version format` |
| `"v1.35.0"` | Works | Works |

If Taikun version fetch fails, UI may offer the raw constraint string — deploy will fail. Republish blueprint with exact version after any change.

### 4.2 Worker sizing

Blueprint minimum: **16 CPU / 64Gi** per PuppyGraph pod. Taikun worker flavor must have **allocatable CPU ≥ 16** (Kubernetes reserves ~100m per node).

| Flavor | Allocatable CPU | PuppyGraph |
|--------|-----------------|------------|
| `r5a.4xlarge` / `m6i.4xlarge` | ~15900m | **Pending** (insufficient CPU) |
| `r6i.8xlarge` / `m4.10xlarge` | ~32 vCPU | **OK** (validated on v9) |

---

## 5. Stage artifacts in docker-sandbox

All commands assume **VPN connected**.

### 5.1 Registry login

```bash
docker login docker-sandbox.infra.cloudera.com
helm registry login docker-sandbox.infra.cloudera.com
```

### 5.2 Mirror / push container image (**linux/amd64**)

AWS Taikun workers are **amd64**. Pushing from **Apple Silicon Mac** without `--platform` produces **arm64** → pod error `exec /usr/bin/bash: exec format error`.

```bash
# ALWAYS pin amd64 on Mac
docker pull --platform linux/amd64 puppygraph/puppygraph:0.111

# Verify BEFORE push
docker image inspect puppygraph/puppygraph:0.111 --format 'Architecture: {{.Architecture}}'
# Must print: amd64

# Tag to paths your chart/catalog actually use (v9 pods pulled from images/ path)
docker tag puppygraph/puppygraph:0.111 \
  docker-sandbox.infra.cloudera.com/nijjwol-awc/images/puppygraph:0.111

docker tag puppygraph/puppygraph:0.111 \
  docker-sandbox.infra.cloudera.com/nijjwol-awc/puppygraph/puppygraph:0.111

docker push docker-sandbox.infra.cloudera.com/nijjwol-awc/images/puppygraph:0.111
docker push docker-sandbox.infra.cloudera.com/nijjwol-awc/puppygraph/puppygraph:0.111
```

**Diagnose arch mismatch on workload cluster:**

```bash
kubectl logs -n <ns> <pod> --tail=5
# exec format error → wrong image arch

kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.nodeInfo.architecture}{"\n"}{end}'
```

### 5.3 Mirror / push Helm chart to OCI

```bash
helm repo add puppygraph https://puppygraph.github.io/puppygraph-helm-chart/
helm repo update
helm pull puppygraph/puppygraph --version 0.2.0

helm push puppygraph-0.2.0.tgz \
  oci://docker-sandbox.infra.cloudera.com/nijjwol-awc/charts

helm show chart oci://docker-sandbox.infra.cloudera.com/nijjwol-awc/charts/puppygraph:0.2.0
```

### 5.4 Update catalogs

Ensure `chartcatalog.yaml` and `imagecatalog.yaml` match pushed paths, then publish (§6).

---

## 6. Validate and publish marketplace bundles

From `awc-marketplace-spec`:

```bash
REGISTRY=docker-sandbox.infra.cloudera.com
NAMESPACE=nijjwol-awc
VERSION=0.2.0
ENGINE_DIR=/path/to/ace-engines/puppygraph
```

### 6.1 Validate

```bash
./awc-marketplace validate "${ENGINE_DIR}"
./awc-marketplace validate --blueprint "${ENGINE_DIR}/blueprint.yaml"
```

### 6.2 Publish engine

```bash
./awc-marketplace publish --force --push --version "${VERSION}" \
  --destination-registry "${REGISTRY}" \
  --namespace "${NAMESPACE}" \
  "${ENGINE_DIR}"
```

**CLI gotcha:** `--destination-registry` is **host only** (no `oci://`, no path).

### 6.3 Publish blueprint (required after `blueprint.yaml` changes)

```bash
./awc-marketplace publish --force --push --version "${VERSION}" \
  --blueprint "${ENGINE_DIR}/blueprint.yaml" \
  --destination-registry "${REGISTRY}" \
  --namespace "${NAMESPACE}" \
  --instance puppygraph=puppygraph-plugin:"${VERSION}"
```

Restart console to pick up blueprint changes:

```bash
export KUBECONFIG=/path/to/management-kubeconfig.yaml
kubectl rollout restart deployment/awc-console -n awc-core
```

---

## 7. Wire the AWC console to your registry

### 7.1 Config location

| Item | Location |
|------|----------|
| Secret | `awc-taikun-secrets` in `awc-core` |
| Key | `MARKETPLACE_REGISTRIES` |

### 7.2 Single-credential limitation

Console uses **one** pull secret (`awc-console-registry-creds`). Second private registry → make sandbox Harbor project **public**, or republish to `awc-demo`.

### 7.3 MARKETPLACE_REGISTRIES example

```text
docker-private.infra.cloudera.com/cloudera/awc-marketplace/int,docker-sandbox.infra.cloudera.com/nijjwol-awc
```

(tpm-pup also syncs `int` for Cloudera engines; sandbox for PuppyGraph.)

```bash
kubectl get secret awc-taikun-secrets -n awc-core \
  -o jsonpath='{.data.MARKETPLACE_REGISTRIES}' | base64 -d; echo

kubectl rollout restart deployment/awc-console -n awc-core
```

---

## 8. Verify marketplace sync

```bash
export KUBECONFIG=/path/to/management-kubeconfig.yaml

kubectl logs -n awc-core deployment/awc-console --tail=200 | \
  grep -iE 'marketplace|registry|sync|puppygraph|error'
```

**Healthy:**

```text
INFO OCI marketplace sync enabled registries="[... docker-sandbox.../nijjwol-awc]"
INFO OCI marketplace sync cycle complete synced=N errors=0
```

UI: **Marketplace** → **PuppyGraph** appears.

---

## 9. End-to-end deploy from Marketplace UI

### 9.1 Pre-deploy checklist

- [ ] Blueprint `kubernetesVersion` is **exact** (matches Taikun dropdown, e.g. `v1.35.0`)
- [ ] Image pushed as **linux/amd64**
- [ ] Worker flavor **≥ 16 allocatable CPU** (e.g. `r6i.8xlarge`)
- [ ] Set **`priorityIpCidr`** to cluster node/pod CIDR (`kubectl get nodes -o wide`)
- [ ] `ldap-bootstrap-credentials` exists in management `awc-core`
- [ ] Management kubeconfig ready for deploy log tail

### 9.2 Deploy job steps (9 total)

| Step | What happens | Common failure |
|------|----------------|----------------|
| 1–3 | Taikun project, nodes, commit | Quota / flavor |
| 4 | Wait cluster Ready (~10–25 min) | Taikun provisioning |
| 5 | Kubeconfig create/download | Taikun 500 (platform) |
| 6 | Bootstrap: cert-manager, istio, knox, ACE | **docker-private TLS timeout / connection reset** |
| 7–8 | ACE manifests, Engine CRDs | Registry pull |
| 9 | EngineInstance → Running (30 min max) | Image arch, Helm timeout, CPU Pending |

### 9.3 Tail deploy logs (management cluster)

```bash
export KUBECONFIG=/path/to/management-kubeconfig.yaml

# Start BEFORE clicking Deploy in UI
kubectl get pods -n awc-core -w | grep deploy

kubectl logs -n awc-core deploy-puppygraphv9-1782137757-jknnb -f
```

### 9.4 Monitor workload cluster (after step 5)

Download kubeconfig from Taikun / AWC UI, then:

```bash
export KUBECONFIG=/path/to/puppygraph-vN-kube-config.yaml
kubectl config current-context   # must NOT be management context

kubectl get pods -A | grep -vE 'kube-system|ccf-monitoring|flux-system'
kubectl get engineinstance -n <experience-namespace> -w
kubectl get helmrelease -n <experience-namespace> -w
```

### 9.5 Validated success (puppygraph-v9)

| Component | Status |
|-----------|--------|
| Taikun cluster | Ready, `r6i.8xlarge` workers |
| Bootstrap | cert-manager, istio, knox, ace-operator |
| Pods | `puppygraphv9-leader-0`, `puppygraphv9-compute-0` → **1/1 Running** |
| HelmRelease | **Ready** — `Helm install succeeded` |
| EngineInstance | **Running** |
| UI | PuppyGraph Schema page loads |

Deploy job may show **Failed** (step 9 timeout) even after manual recovery — workload can still be healthy.

---

## 10. Post-deploy: URL, DNS, and browser access

### 10.1 Find the PuppyGraph URL

**From workload cluster:**

```bash
kubectl get engineinstance -n puppygraphv9 puppygraphv9 \
  -o jsonpath='{.status.provides.capabilities[?(@.name=="puppygraphUi")].value}'

kubectl get httproute -n puppygraphv9 puppygraphv9-httproute \
  -o jsonpath='{.spec.hostnames[0]}'
```

**URL pattern:**

```text
https://puppygraph-<namespace>.apps.<workload-cluster-domain>
```

**v9 example:**

```text
https://puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work
```

**v13 example (1.1.0, chart 1.0.0):**

```text
https://puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work
```

Namespace **`puppygraphv13`** (not kube context `puppygraphv13-2390-10776`). Full command sequence: `DEPLOYMENT-COMMANDS.md` **§8.1** and **§9**.

**Default login (blueprint):** `puppygraph` / `changeme`

### 10.2 DNS: external-dns on workload cluster

Workload `external-dns` must create Route53 records. If broken, browser shows **`ERR_NAME_NOT_RESOLVED`**.

**Symptom in logs:**

```text
failed to list hosted zones: ... Missing Region
```

**Fix (same pattern as management AWC):**

```bash
export KUBECONFIG=/path/to/management-kubeconfig.yaml
kubectl get secret external-dns-route53 -n external-dns -o yaml \
  | grep -v '^\s*resourceVersion:\|^\s*uid:\|^\s*creationTimestamp:' \
  > /tmp/external-dns-route53.yaml

export KUBECONFIG=/path/to/workload-kubeconfig.yaml
kubectl apply -f /tmp/external-dns-route53.yaml   # creates secret in external-dns NS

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

kubectl logs -n external-dns deploy/external-dns -f --tail=20
dig +short puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work
# v9: dig +short puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work
```

See **`DEPLOYMENT-COMMANDS.md` §8.1** for v13 diagnose (`curl --resolve`, gateway IP) and **`§9`** for copy/paste fix from management → workload.

### 10.3 Browser workaround (before DNS fix)

Get Istio gateway address:

```bash
kubectl get gateway -n istio-ingress default-awc \
  -o jsonpath='{.status.addresses[0].value}'
dig +short <elb-hostname>
```

**`/etc/hosts` (VPN required for private IP):**

```text
10.119.49.169  puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work
```

**curl test:**

```bash
curl -vk --resolve puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work:443:10.119.49.169 \
  https://puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work/
# Expect HTTP 200 + PuppyGraph HTML
```

Browser shows **Not Secure** — cert is `Cloudera AWC Internal CA` (same as AWC console). Trust CA or proceed for testing.

---

## 11. Troubleshooting

### 11.1 Decision tree

```text
Deploy fails at step 6 (cert-manager / istio)?
  → docker-private Harbor issue (see §11.2)
  → Test from management awc-core pod: curl docker-private /v2/

Deploy fails: invalid Kubernetes version '>= 1.24.0'?
  → Blueprint needs exact version (§4.1); republish blueprint

Pods CrashLoopBackOff: exec format error?
  → Image is arm64 on amd64 nodes (§5.2); re-push --platform linux/amd64

Pods Pending (insufficient cpu)?
  → Worker flavor too small (§4.2); use r6i.8xlarge or m4.10xlarge

EngineInstance Installing; HelmRelease Stalled / RetriesExceeded?
  → §11.4 (Flux recovery after image fix)

ERR_NAME_NOT_RESOLVED for PuppyGraph URL?
  → §10.2 external-dns on workload cluster

kubectl logs -n awc-core -l app=awc-deploy → No resources found?
  → Wrong kubeconfig (workload vs management) or job already deleted
```

### 11.2 docker-private Harbor VIP (bootstrap failures)

Deploy job pulls OCI charts from management `awc-core` pods. Intermittent failures:

```text
TLS handshake timeout
connection reset by peer
read tcp ...->10.81.122.215:443: read: connection reset by peer
```

**DNS chain:**

```text
docker-private.infra.cloudera.com
  └─ CNAME docker-private-build.kubecat-v2-longrunning-eks-prod-us-west-2.kc.cloudera.com
       ├─ A  10.81.118.29   ← HEALTHY (HTTP 401 on /v2/)
       └─ A  10.81.122.215  ← BROKEN (TLS reset / timeout)
```

**Pin-test from management `awc-core` pod:**

```bash
for ip in 10.81.118.29 10.81.122.215; do
  echo "=== $ip ==="
  kubectl run reg-test-$RANDOM -n awc-core --rm -i --restart=Never \
    --image=curlimages/curl -- \
    curl -sS -o /dev/null -w "HTTP=%{http_code}\n" --max-time 15 \
    --resolve docker-private.infra.cloudera.com:443:$ip \
    https://docker-private.infra.cloudera.com/v2/
done
```

Retry deploy often succeeds when DNS hits `.29`. File platform ticket (§12) if `.215` stays broken.

**Note:** Workload cluster egress to docker-private may work (401) while **management** deploy-job path fails — different network paths.

### 11.3 Wrong kubeconfig

| Symptom | You are on |
|---------|------------|
| `awc-console`, `awc-ui`, postgres pods visible | **Management** ✓ for deploy logs |
| `ace-operator-system`, `puppygraphv9` pods | **Workload** ✓ for EngineInstance |
| `No resources found` for `awc-deploy` pods | Workload kubeconfig, or job finished |

```bash
kubectl config current-context
```

### 11.4 HelmRelease Stalled after pod crash loops

**Symptom:** Pods healthy but `HelmRelease READY=False`, `Stalled: RetriesExceeded`, EngineInstance `Installing`. Deploy job timed out at step 9.

**Cause:** Helm install timed out (15m) while image was crash-looping; Flux gave up.

**Recovery (pods already Running):**

```bash
export KUBECONFIG=/path/to/workload-kubeconfig.yaml

# Remove failed helm release record (keeps StatefulSets/pods)
kubectl delete secret -n puppygraphv9 sh.helm.release.v1.puppygraphv9.v1

# Bump retries + force reconcile
kubectl patch helmrelease -n puppygraphv9 puppygraphv9 --type merge -p '{
  "spec": { "install": { "remediation": { "retries": 10, "retry": true } } }
}'

kubectl annotate helmrelease -n puppygraphv9 puppygraphv9 \
  reconcile.fluxcd.io/requestedAt="$(date +%s)" --overwrite
kubectl annotate helmrelease -n puppygraphv9 puppygraphv9 \
  reconcile.fluxcd.io/forceAt="$(date -u +%Y-%m-%dT%H:%M:%SZ)" --overwrite

kubectl get helmrelease -n puppygraphv9 -w
kubectl get engineinstance -n puppygraphv9 -w
```

**Success:**

```text
HelmRelease READY=True  Helm install succeeded
EngineInstance PHASE=Running
```

**Plan B (suspend / resume):**

```bash
kubectl patch helmrelease -n puppygraphv9 puppygraphv9 --type merge -p '{"spec":{"suspend":true}}'
kubectl delete secret -n puppygraphv9 sh.helm.release.v1.puppygraphv9.v1 --ignore-not-found
kubectl patch helmrelease -n puppygraphv9 puppygraphv9 --type merge \
  -p '{"spec":{"suspend":false,"install":{"remediation":{"retries":10,"retry":true}}}}'
```

### 11.5 Marketplace / publish issues

| Mistake | Fix |
|---------|-----|
| Catalogs point at `docker-private` | Update to sandbox paths you pushed |
| `--destination-registry` includes path | Host only; use `--namespace` |
| Publish without VPN | Sandbox NXDOMAIN from laptop |
| Blueprint `>= 1.24.0` | Use exact `v1.35.0` (§4.1) |

### 11.6 docker-sandbox DNS from AWC management pods

| Hostname | Pod in awc-core | Fix |
|----------|-----------------|-----|
| `container.repository.cloudera.com` | Resolves | — |
| `docker-sandbox.infra.cloudera.com` | Often NXDOMAIN | Route53 resolver forward / §12 ticket |

---

## 12. Platform / networking escalation

### 12.1 Harbor VIP — docker-private (bootstrap)

**Subject:** `docker-private.infra.cloudera.com` — unhealthy Kubecat VIP breaks AWC deploy bootstrap

**Environment:** AWC management cluster (deploy-job pods in `awc-core`, source `10.233.x.x`)

**Issue:** Bootstrap step [6/9] fails pulling cert-manager / istio OCI charts.

**Repro (pin VIP from `awc-core` pod):**

```text
10.81.118.29  → HTTP 401 (healthy)
10.81.122.215 → connection reset / TLS timeout (broken)
```

**DNS:**

```text
docker-private.infra.cloudera.com
  → docker-private-build.kubecat-v2-longrunning-eks-prod-us-west-2.kc.cloudera.com
```

**Request:** Repair or drain backend `10.81.122.215` on Kubecat ALB/NLB for `docker-private`.

### 12.2 docker-sandbox DNS from AWC VPC

**Subject:** AWC cluster cannot resolve `docker-sandbox.infra.cloudera.com`

**Request:** Route 53 Resolver forward rule for `infra.cloudera.com` from AWC VPC, or publish to `awc-demo`.

**Acceptance:**

```bash
kubectl run -n awc-core dns-test --rm -it --image=busybox:1.36 --restart=Never -- \
  nslookup docker-sandbox.infra.cloudera.com
```

### 12.3 Workload external-dns

**Subject:** Taikun workload cluster — external-dns Missing Region — no Route53 records for `*.apps.<cluster-domain>`

**Request:** Ensure bootstrap copies `external-dns-route53` secret and `AWS_DEFAULT_REGION=us-west-2` to workload `external-dns` deployment (or document as manual post-deploy step).

**Shareable brief for Taikun:** [`TAIKUN-WORKLOAD-EXTERNAL-DNS-GAP.md`](./TAIKUN-WORKLOAD-EXTERNAL-DNS-GAP.md) (summary, logs, repro, manual fix, acceptance criteria).

---

## 13. Fallback: publish to awc-demo

Use when sandbox DNS cannot be fixed or policy requires shared registry.

1. Request OCI push to `container.repository.cloudera.com/cloudera/awc-marketplace/awc-demo`.
2. Update catalogs to `container.repository` paths.
3. Re-push chart/image (amd64).
4. Publish engine + blueprint to `awc-demo`.
5. `MARKETPLACE_REGISTRIES` can be awc-demo only.
6. Restart console and verify UI.

```bash
REGISTRY=container.repository.cloudera.com
NAMESPACE=cloudera/awc-marketplace/awc-demo
VERSION=0.2.0
ENGINE_DIR=/path/to/ace-engines/puppygraph

./awc-marketplace publish --force --push --version "${VERSION}" \
  --destination-registry "${REGISTRY}" --namespace "${NAMESPACE}" "${ENGINE_DIR}"

./awc-marketplace publish --force --push --version "${VERSION}" \
  --blueprint "${ENGINE_DIR}/blueprint.yaml" \
  --destination-registry "${REGISTRY}" --namespace "${NAMESPACE}" \
  --instance puppygraph=puppygraph-plugin:"${VERSION}"
```

---

## 14. Appendix: environments & cheat sheet

### 14.1 tpm-pup (validated v9)

| Item | Value |
|------|--------|
| AWC console | https://console.pse-tp.a26811.test.cldr.work/ |
| Management kubeconfig | `ccf-awc-ds2-automation/tpm-pup-kubeconfig.yaml` |
| Management context | `tpm-pup-aws-awc-proj-2390-7717` |
| v9 workload kubeconfig | `puppygraph-v9-kube-config.yaml` |
| v9 workload context | `puppygraph-v9-2390-8114` |
| v9 cluster domain | `puppygraph-v9.a26811.test.cldr.work` |
| PuppyGraph URL (v9) | `https://puppygraph-puppygraphv9.apps.puppygraph-v9.a26811.test.cldr.work` |
| Gateway LB (v9) | `k8s-istioing-defaulta-ae15d9e27e-...elb.us-west-2.amazonaws.com` → `10.119.49.169` |
| v13 workload context | `puppygraphv13-2390-10776` |
| v13 cluster domain | `puppygraphv13.a26811.test.cldr.work` |
| PuppyGraph URL (v13) | `https://puppygraph-puppygraphv13.apps.puppygraphv13.a26811.test.cldr.work` |
| Gateway LB (v13) | `k8s-istioing-defaulta-c7856b99d2-...elb.us-west-2.amazonaws.com` → `10.119.51.14` |
| Workers (v9) | `r6i.8xlarge` × 2 |
| Experience namespace (v9) | `puppygraphv9` |
| Experience namespace (v13) | `puppygraphv13` |

### 14.2 Published artifacts (sandbox)

| Artifact | OCI reference |
|----------|----------------|
| Engine | `docker-sandbox.infra.cloudera.com/nijjwol-awc/engines/puppygraph-plugin:0.2.0` |
| Blueprint | `docker-sandbox.infra.cloudera.com/nijjwol-awc/blueprints/puppygraph:0.2.0` |
| Chart | `oci://docker-sandbox.infra.cloudera.com/nijjwol-awc/charts/puppygraph:0.2.0` |
| Image (catalog) | `docker-sandbox.infra.cloudera.com/nijjwol-awc/puppygraph/puppygraph:0.111` |
| Image (runtime v9) | `docker-sandbox.infra.cloudera.com/nijjwol-awc/images/puppygraph:0.111` |

### 14.3 Current known state (tpm-pup, 2026-06)

| Step | Status |
|------|--------|
| ACE plugin + publish to sandbox | Done |
| Marketplace UI shows PuppyGraph | Done |
| v9 end-to-end deploy | **Done** (pods + UI) |
| v13 end-to-end deploy (1.1.0) | **Done** (pods + UI via hosts or external-dns fix) |
| Management → docker-private | Intermittent (VIP `.215`) |
| Workload external-dns | Manual fix required per cluster |
| Browser URL without `/etc/hosts` | Pending external-dns fix |

### 14.4 Command cheat sheet

```bash
# --- Management cluster ---
export KUBECONFIG=/path/to/management-kubeconfig.yaml
kubectl config current-context

# Deploy logs (during UI deploy only)
kubectl get pods -n awc-core -w | grep deploy
kubectl logs -n awc-core deploy-puppygraphv9-XXXXX -f

# Marketplace sync
kubectl logs -n awc-core deployment/awc-console --tail=100 | grep -iE 'sync|puppygraph|error'

# Harbor VIP test
for ip in 10.81.118.29 10.81.122.215; do
  kubectl run rt-$RANDOM -n awc-core --rm -i --restart=Never --image=curlimages/curl -- \
    curl -sS -o /dev/null -w "$ip HTTP=%{http_code}\n" --max-time 10 \
    --resolve docker-private.infra.cloudera.com:443:$ip https://docker-private.infra.cloudera.com/v2/
done

# --- Workload cluster ---
export KUBECONFIG=/path/to/puppygraph-vN-kube-config.yaml
kubectl get pods -n puppygraphv9
kubectl get engineinstance,helmrelease -n puppygraphv9

# PuppyGraph URL
kubectl get httproute -n puppygraphv9 puppygraphv9-httproute -o jsonpath='{.spec.hostnames[0]}'; echo

# Flux recovery (after image fix)
kubectl delete secret -n puppygraphv9 sh.helm.release.v1.puppygraphv9.v1
kubectl annotate helmrelease -n puppygraphv9 puppygraphv9 reconcile.fluxcd.io/requestedAt="$(date +%s)" --overwrite

# --- Publish (VPN, from awc-marketplace-spec) ---
REGISTRY=docker-sandbox.infra.cloudera.com
NAMESPACE=nijjwol-awc
VERSION=0.2.0
ENGINE_DIR=../ace-engines/puppygraph

docker pull --platform linux/amd64 puppygraph/puppygraph:0.111
docker tag puppygraph/puppygraph:0.111 ${REGISTRY}/${NAMESPACE}/images/puppygraph:0.111
docker push ${REGISTRY}/${NAMESPACE}/images/puppygraph:0.111

./awc-marketplace publish --force --push --version ${VERSION} \
  --blueprint ${ENGINE_DIR}/blueprint.yaml \
  --destination-registry ${REGISTRY} --namespace ${NAMESPACE} \
  --instance puppygraph=puppygraph-plugin:${VERSION}
```

### 14.5 Glossary

| Term | Meaning |
|------|---------|
| **Management cluster** | Hosts AWC console; deploy-job runs here |
| **Workload cluster** | Taikun-provisioned per marketplace deploy |
| **EngineInstance** | ACE CR; phase `Running` = deploy success |
| **HelmRelease** | Flux CR; must be `Ready=True` for EngineInstance |
| **MARKETPLACE_REGISTRIES** | OCI roots console syncs for engines/blueprints |
| **exec format error** | Container image CPU arch ≠ node arch |

---

## Document history

| Date | Notes |
|------|--------|
| 2026-05-26 | Initial runbook from pseteam PuppyGraph onboarding; sandbox-first |
| 2026-06-22 | **Major update:** tpm-pup v9 validated deploy; Harbor VIP; amd64 image; blueprint K8s version; Helm/Flux recovery; external-dns; two-kubeconfig model; URL/DNS access |

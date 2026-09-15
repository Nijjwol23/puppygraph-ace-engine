#!/usr/bin/env python3
"""Generate RUNBOOK.docx from structured runbook content.

Requires: pip install python-docx   (NOT the unrelated PyPI package "docx")

If import fails, use the same Python that has python-docx installed, e.g.:
  python3.14 generate_runbook_docx.py

Source of truth for operational detail: RUNBOOK.md (this script may lag behind).
"""

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt, RGBColor
from pathlib import Path

OUTPUT = Path(__file__).parent / "RUNBOOK.docx"

# Cloudera-ish accent
HEADER_FILL = "1F3864"  # dark blue
CODE_FILL = "F2F2F2"


def set_cell_shading(cell, fill_hex: str):
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill_hex)
    cell._tc.get_or_add_tcPr().append(shading)


def style_header_row(table, fill_hex: str = HEADER_FILL):
    for cell in table.rows[0].cells:
        set_cell_shading(cell, fill_hex)
        for p in cell.paragraphs:
            for run in p.runs:
                run.font.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)


def add_code_block(doc, text: str):
    for line in text.strip("\n").split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run(line if line else " ")
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        # shading on paragraph
        pPr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), CODE_FILL)
        pPr.append(shd)


def add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    hdr = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = h
    style_header_row(table)
    for r_idx, row in enumerate(rows):
        cells = table.rows[r_idx + 1].cells
        for c_idx, val in enumerate(row):
            cells[c_idx].text = str(val)
    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return table


def add_bullets(doc, items):
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def add_numbered(doc, items):
    for item in items:
        doc.add_paragraph(item, style="List Number")


def build():
    doc = Document()

    # Page margins
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Title block
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tr = title.add_run("AWC Marketplace Runbook")
    tr.bold = True
    tr.font.size = Pt(24)
    tr.font.color.rgb = RGBColor(31, 56, 100)

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sr = subtitle.add_run("PuppyGraph ACE Engine")
    sr.font.size = Pt(16)
    sr.font.color.rgb = RGBColor(68, 84, 106)

    doc.add_paragraph()
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.add_run(
        "Internal Cloudera — SE / partner engineering / platform testers\n"
        "Example environment: pseteam AWC test (a26811)"
    ).font.size = Pt(10)

    doc.add_page_break()

    # TOC
    doc.add_heading("Table of Contents", level=1)
    toc_items = [
        "1. Architecture overview",
        "2. Why docker-sandbox first (not awc-demo)",
        "3. Prerequisites",
        "4. ACE plugin layout",
        "5. Stage artifacts in docker-sandbox",
        "6. Validate and publish marketplace bundles",
        "7. Wire the AWC console to your registry",
        "8. Verify marketplace sync and deploy",
        "9. Troubleshooting (summary)",
        "10. Platform / networking escalation",
        "11. Fallback: publish to awc-demo",
        "12. Appendix: pseteam environment & cheat sheet",
    ]
    add_numbered(doc, toc_items)
    doc.add_page_break()

    # --- Section 1 ---
    doc.add_heading("1. Architecture overview", level=1)
    add_table(
        doc,
        ["Layer", "What it is", "PuppyGraph example"],
        [
            ("ACE plugin", "Engine + catalogs + Blueprint YAML in ace-engines/", "puppygraph-plugin engine, puppygraph blueprint"),
            ("Marketplace publish", "awc-marketplace publish pushes BOM to OCI", "engines/puppygraph-plugin:0.2.0, blueprints/puppygraph:0.2.0"),
            ("Console sync", "awc-console reads MARKETPLACE_REGISTRIES", "Must include your OCI namespace path"),
            ("Runtime deploy", "EngineInstance → Flux HelmRepository + HelmRelease", "Official PuppyGraph Helm chart 0.2.0"),
        ],
        [1.4, 2.2, 2.4],
    )
    p = doc.add_paragraph()
    p.add_run("Not used for ACE marketplace engines: ").bold = True
    doc.add_paragraph(
        "Taikun Import Repository UI — for catalog/deploy of Helm/OCI apps (e.g. anywhere-cloud), "
        "not ACE marketplace registration.",
        style="List Bullet",
    )
    doc.add_paragraph("Reference pattern: ace-engines/cai/ (CAI engine + blueprint).")

    # --- Section 2 ---
    doc.add_heading("2. Why docker-sandbox first (not awc-demo)", level=1)
    add_table(
        doc,
        ["Registry", "Path", "Typical use"],
        [
            ("container.repository.cloudera.com", "cloudera/awc-marketplace/awc-demo", "Shared demo marketplace; console already syncs this"),
            ("docker-sandbox.infra.cloudera.com", "<project>/… (e.g. nijjwol-awc)", "Personal/sandbox OCI for dev and partner testing"),
        ],
        [2.0, 2.0, 2.0],
    )
    doc.add_paragraph("We used docker-sandbox first because:").runs[0].bold = True
    add_numbered(
        doc,
        [
            "No push access to awc-demo — partner/SE accounts can publish to docker-sandbox under their project namespace, "
            "but OCI push to container.repository.../awc-demo requires elevated permissions we did not have at the start.",
            "Admin guidance (option 2) — multiple registries in MARKETPLACE_REGISTRIES are supported; interim workaround "
            "for single registry credential (CCF limitation) is public read on the sandbox project.",
            "Iterative dev — validate engine/blueprint/catalog paths without touching shared demo content.",
        ],
    )
    note = doc.add_paragraph()
    note.add_run("Known limitation (pseteam env): ").bold = True
    note.add_run(
        "docker-sandbox.infra.cloudera.com is corp/VPN DNS only. The AWC cluster resolves container.repository "
        "(public DNS) but cannot resolve sandbox until networking adds DNS forwarding. See §9 and §11."
    )

    # --- Section 3 ---
    doc.add_heading("3. Prerequisites", level=1)
    doc.add_heading("3.1 Access and URLs (pseteam)", level=2)
    add_table(
        doc,
        ["Item", "Value"],
        [
            ("AWC console", "https://console.pseteam.a26811.test.cldr.work/"),
            ("CCF project", "https://app-latest.osc1.sjc.cloudera.com/projects/project-detail/6060/kubernetes-servers"),
            ("Kubeconfig", "~/.kube/pseteam-aws-awc-proj-kube-config.yaml"),
            ("K8s namespace (console)", "awc-core"),
        ],
        [1.8, 4.2],
    )

    doc.add_heading("3.2 Tools", level=2)
    add_code_block(
        doc,
        """# Clone / use awc-marketplace-spec for the CLI
cd /path/to/awc-marketplace-spec
make cli   # produces ./awc-marketplace

# Verify
./awc-marketplace --help""",
    )
    doc.add_paragraph("Also required: docker, helm (v3, OCI support), kubectl, VPN when talking to docker-sandbox from a laptop.")

    doc.add_heading("3.3 Sandbox registry (pseteam example)", level=2)
    add_table(
        doc,
        ["Item", "Value"],
        [
            ("Registry host", "docker-sandbox.infra.cloudera.com"),
            ("Project / namespace", "nijjwol-awc"),
            ("Login", "njlamsal (your sandbox user)"),
        ],
        [1.8, 4.2],
    )

    doc.add_heading("3.4 VPN", level=2)
    doc.add_paragraph(
        "docker-sandbox resolves only on the Cloudera network (VPN). Off VPN, nslookup returns NXDOMAIN. "
        "Connect VPN before docker login, helm push, and awc-marketplace publish to sandbox."
    )
    add_code_block(doc, "nslookup docker-sandbox.infra.cloudera.com\n# ** server can't find docker-sandbox.infra.cloudera.com: NXDOMAIN")

    # --- Section 4 ---
    doc.add_heading("4. ACE plugin layout", level=1)
    doc.add_paragraph("Directory: ace-engines/puppygraph/")
    add_table(
        doc,
        ["File", "Purpose"],
        [
            ("engine.yaml", "puppygraph-plugin — Flux HelmRelease, AuthConfig, HTTPRoute, configSchema"),
            ("blueprint.yaml", "puppygraph marketplace listing, versionMatrix"),
            ("chartcatalog.yaml", "OCI path to mirrored PuppyGraph Helm chart"),
            ("imagecatalog.yaml", "OCI path to mirrored PuppyGraph image"),
            ("role.yaml", "ACE role bindings"),
            ("examples/instance.yaml", "Local EngineInstance test"),
        ],
        [2.0, 4.0],
    )
    doc.add_paragraph("Versions: engine/blueprint 0.2.0 | Helm chart puppygraph 0.2.0 | Image tag 0.111")
    doc.add_paragraph("Ensure chartcatalog.yaml and imagecatalog.yaml point at real OCI locations:")
    add_code_block(
        doc,
        """# chartcatalog.yaml
registry: docker-sandbox.infra.cloudera.com
repository: nijjwol-awc/charts/puppygraph
version: "0.2.0"

# imagecatalog.yaml
registry: docker-sandbox.infra.cloudera.com
repository: nijjwol-awc/puppygraph/puppygraph
tag: "0.111" """,
    )

    # --- Section 5 ---
    doc.add_heading("5. Stage artifacts in docker-sandbox", level=1)
    doc.add_paragraph("All commands assume VPN connected.").runs[0].italic = True

    doc.add_heading("5.1 Registry login", level=2)
    add_code_block(
        doc,
        """docker login docker-sandbox.infra.cloudera.com
# Username: njlamsal
# Password: <sandbox token or password>

helm registry login docker-sandbox.infra.cloudera.com
# same credentials""",
    )

    doc.add_heading("5.2 Mirror / push container image", level=2)
    add_code_block(
        doc,
        """docker pull puppygraph/puppygraph:0.111   # or your approved mirror source

docker tag puppygraph/puppygraph:0.111 \\
  docker-sandbox.infra.cloudera.com/nijjwol-awc/puppygraph/puppygraph:0.111

docker push docker-sandbox.infra.cloudera.com/nijjwol-awc/puppygraph/puppygraph:0.111""",
    )

    doc.add_heading("5.3 Mirror / push Helm chart to OCI", level=2)
    add_code_block(
        doc,
        """helm repo add puppygraph https://puppygraph.github.io/puppygraph-helm-chart/
helm repo update
helm pull puppygraph/puppygraph --version 0.2.0

helm push puppygraph-0.2.0.tgz \\
  oci://docker-sandbox.infra.cloudera.com/nijjwol-awc/charts

helm show chart oci://docker-sandbox.infra.cloudera.com/nijjwol-awc/charts/puppygraph:0.2.0""",
    )

    doc.add_heading("5.4 Update catalogs", level=2)
    doc.add_paragraph("Edit chartcatalog.yaml and imagecatalog.yaml to match the paths above, then commit.")

    # --- Section 6 ---
    doc.add_heading("6. Validate and publish marketplace bundles", level=1)
    add_code_block(
        doc,
        """export KUBECONFIG=~/.kube/pseteam-aws-awc-proj-kube-config.yaml

REGISTRY=docker-sandbox.infra.cloudera.com
NAMESPACE=nijjwol-awc
VERSION=0.2.0
ENGINE_DIR=/path/to/ace-engines/puppygraph""",
    )

    doc.add_heading("6.1 Validate", level=2)
    add_code_block(
        doc,
        """./awc-marketplace validate "${ENGINE_DIR}"
./awc-marketplace validate --blueprint "${ENGINE_DIR}/blueprint.yaml" """,
    )

    doc.add_heading("6.2 Publish engine", level=2)
    add_code_block(
        doc,
        """./awc-marketplace publish --force --push --version "${VERSION}" \\
  --destination-registry "${REGISTRY}" \\
  --namespace "${NAMESPACE}" \\
  "${ENGINE_DIR}" """,
    )
    doc.add_paragraph(
        "CLI gotcha: --destination-registry is host only (no oci://, no path). Namespace is separate via --namespace."
    )

    doc.add_heading("6.3 Publish blueprint", level=2)
    add_code_block(
        doc,
        """./awc-marketplace publish --force --push --version "${VERSION}" \\
  --blueprint "${ENGINE_DIR}/blueprint.yaml" \\
  --destination-registry "${REGISTRY}" \\
  --namespace "${NAMESPACE}" \\
  --instance puppygraph=puppygraph-plugin:"${VERSION}" """,
    )

    # --- Section 7 ---
    doc.add_heading("7. Wire the AWC console to your registry", level=1)
    doc.add_heading("7.1 Where config lives", level=2)
    add_table(
        doc,
        ["Item", "Location"],
        [
            ("Secret", "awc-taikun-secrets"),
            ("Namespace", "awc-core"),
            ("Key", "MARKETPLACE_REGISTRIES"),
        ],
        [1.5, 4.5],
    )
    doc.add_paragraph("Not Taikun Import Repository.")

    doc.add_heading("7.2 Single-credential limitation (CCF)", level=2)
    doc.add_paragraph(
        "Console supports one registry credential set (awc-console-registry-creds). "
        "A second private registry needs public read on sandbox (admin workaround) or republish to awc-demo."
    )

    doc.add_heading("7.3 Make sandbox project public", level=2)
    doc.add_paragraph(
        "In docker-sandbox (Harbor UI): set project nijjwol-awc to public so awc-console can pull without sandbox credentials."
    )

    doc.add_heading("7.4 Update MARKETPLACE_REGISTRIES", level=2)
    add_code_block(
        doc,
        """kubectl get secret awc-taikun-secrets -n awc-core \\
  -o jsonpath='{.data.MARKETPLACE_REGISTRIES}' | base64 -d; echo

# Target value:
# container.repository.cloudera.com/cloudera/awc-marketplace/awc-demo,docker-sandbox.infra.cloudera.com/nijjwol-awc

echo -n 'container.repository.cloudera.com/cloudera/awc-marketplace/awc-demo,docker-sandbox.infra.cloudera.com/nijjwol-awc' | base64

kubectl patch secret awc-taikun-secrets -n awc-core --type merge -p '{"data":{"MARKETPLACE_REGISTRIES":"Y29udGFpbmVyLnJlcG9zaXRvcnkuY2xvdWRlcmEuY29tL2Nsb3VkZXJhL2F3Yy1tYXJrZXRwbGFjZS9hd2MtZGVtbyxkb2NrZXItc2FuZGJveC5pbmZyYS5jbG91ZGVyYS5jb20vbmlqand3b2wtYXdj"}}'""",
    )

    doc.add_heading("7.5 Restart console", level=2)
    add_code_block(
        doc,
        """kubectl rollout restart deployment/awc-console -n awc-core
kubectl rollout status deployment/awc-console -n awc-core""",
    )

    # --- Section 8 ---
    doc.add_heading("8. Verify marketplace sync and deploy", level=1)
    doc.add_heading("8.1 Console sync logs", level=2)
    add_code_block(
        doc,
        """kubectl logs -n awc-core deploy/awc-console --tail=200 | \\
  grep -iE 'marketplace|registry|sync|puppygraph|nijjwol|error'""",
    )
    doc.add_paragraph("Healthy: synced=N errors=0 for both registries.")

    doc.add_heading("8.2–8.3 Pull and DNS tests", level=2)
    add_code_block(
        doc,
        """helm show chart oci://docker-sandbox.infra.cloudera.com/nijjwol-awc/charts/puppygraph:0.2.0

kubectl run -n awc-core dns-test --rm -it --image=busybox:1.36 --restart=Never -- \\
  nslookup container.repository.cloudera.com

kubectl run -n awc-core dns-test --rm -it --image=busybox:1.36 --restart=Never -- \\
  nslookup docker-sandbox.infra.cloudera.com""",
    )

    doc.add_heading("8.4 Marketplace UI", level=2)
    doc.add_paragraph(
        "Open https://console.pseteam.a26811.test.cldr.work/ → Marketplace → confirm PuppyGraph engine and blueprint."
    )

    doc.add_heading("8.5 Deploy test", level=2)
    add_code_block(
        doc,
        """kubectl get nodes -o wide
kubectl apply -f ace-engines/puppygraph/examples/instance.yaml -n <your-namespace>""",
    )
    doc.add_paragraph("Set priorityIpCidr on the instance to your cluster node pod CIDR.")

    # --- Section 9 ---
    doc.add_heading("9. Troubleshooting (summary)", level=1)
    doc.add_heading("Decision tree", level=2)
    add_code_block(
        doc,
        """Publish/validate fails?
  → Fix catalog paths; --destination-registry is host only

UI missing PuppyGraph?
  → MARKETPLACE_REGISTRIES includes your path? Console restarted? Check sync logs

Sync error: "no such host" for docker-sandbox?
  → DNS issue (pseteam); see §10

Sync after DNS fixed: timeout?
  → VPC routing / TGW / firewall (HTTPS 443)

Import Repository UI?
  → Wrong tool — use MARKETPLACE_REGISTRIES only""",
    )

    doc.add_heading("DNS comparison (pseteam)", level=2)
    add_table(
        doc,
        ["Hostname", "Laptop off VPN", "Laptop on VPN", "Pod in awc-core"],
        [
            ("container.repository.cloudera.com", "Resolves (public AWS)", "Resolves", "Resolves"),
            ("docker-sandbox.infra.cloudera.com", "NXDOMAIN", "Resolves", "NXDOMAIN (observed)"),
        ],
        [2.0, 1.3, 1.3, 1.4],
    )

    doc.add_heading("Common publish mistakes", level=2)
    add_table(
        doc,
        ["Mistake", "Fix"],
        [
            ("Catalogs point at docker-private", "Update to sandbox paths you pushed"),
            ("--skip-images --skip-charts but BOM fails", "Push artifacts first"),
            ("Publish without VPN", "Sandbox hostname won't resolve"),
        ],
        [2.5, 3.5],
    )

    # --- Section 10 ---
    doc.add_heading("10. Platform / networking escalation", level=1)
    doc.add_paragraph("Use when pod nslookup docker-sandbox fails but container.repository works.")
    doc.add_heading("Info to attach", level=2)
    add_bullets(
        doc,
        [
            "Console: https://console.pseteam.a26811.test.cldr.work/",
            "CCF: project 6060",
            "VPC: usw2-vpc-sandbox-goes-pse (vpc-0767b28e25270ca70, 10.119.48.0/21)",
            "Route table rtb-0a7c85e710054069d: 0.0.0.0/0 → tgw-04bd9fa75a5e78dfc",
            "awc-console log: lookup docker-sandbox.infra.cloudera.com: no such host",
            "Pod + laptop nslookup output",
        ],
    )
    doc.add_heading("Short ticket", level=2)
    doc.add_paragraph("Subject: pseteam AWC — cluster cannot resolve docker-sandbox.infra.cloudera.com")
    doc.add_paragraph(
        "Request: Enable DNS (and HTTPS egress if needed) from usw2-vpc-sandbox-goes-pse / awc-core pods "
        "to docker-sandbox.infra.cloudera.com for marketplace sync."
    )
    doc.add_paragraph("Acceptance: pod nslookup + curl to /v2/ succeed; awc-console sync errors=0 for sandbox.")

    # --- Section 11 ---
    doc.add_heading("11. Fallback: publish to awc-demo", level=1)
    doc.add_paragraph("Use when networking cannot wire sandbox DNS, platform restricts to awc-demo, or you receive push access.")
    add_numbered(
        doc,
        [
            "Request OCI push to container.repository.cloudera.com/cloudera/awc-marketplace/awc-demo.",
            "Update chartcatalog.yaml / imagecatalog.yaml to container.repository paths.",
            "Re-push chart/image if required by BOM mirror.",
            "Republish engine and blueprint (see commands below).",
            "MARKETPLACE_REGISTRIES can remain awc-demo only.",
            "Restart console and verify UI.",
        ],
    )
    add_code_block(
        doc,
        """REGISTRY=container.repository.cloudera.com
NAMESPACE=cloudera/awc-marketplace/awc-demo
VERSION=0.2.0
ENGINE_DIR=/path/to/ace-engines/puppygraph

./awc-marketplace publish --force --push --version "${VERSION}" \\
  --destination-registry "${REGISTRY}" --namespace "${NAMESPACE}" "${ENGINE_DIR}"

./awc-marketplace publish --force --push --version "${VERSION}" \\
  --blueprint "${ENGINE_DIR}/blueprint.yaml" \\
  --destination-registry "${REGISTRY}" --namespace "${NAMESPACE}" \\
  --instance puppygraph=puppygraph-plugin:"${VERSION}" """,
    )

    # --- Section 12 ---
    doc.add_heading("12. Appendix: pseteam environment & cheat sheet", level=1)
    doc.add_heading("Environment reference", level=2)
    add_table(
        doc,
        ["Item", "Value"],
        [
            ("AWC console", "https://console.pseteam.a26811.test.cldr.work/"),
            ("CCF Kubernetes", "https://app-latest.osc1.sjc.cloudera.com/projects/project-detail/6060/kubernetes-servers"),
            ("Kubeconfig", "~/.kube/pseteam-aws-awc-proj-kube-config.yaml"),
            ("Console namespace", "awc-core"),
            ("Marketplace secret", "awc-taikun-secrets / MARKETPLACE_REGISTRIES"),
            ("VPC", "usw2-vpc-sandbox-goes-pse (vpc-0767b28e25270ca70)"),
            ("VPC CIDR", "10.119.48.0/21"),
            ("Route table", "rtb-0a7c85e710054069d"),
            ("TGW", "tgw-04bd9fa75a5e78dfc"),
            ("S3 gateway endpoint", "vpce-07e9cf0c402587efb"),
            ("Route 53 (public)", "a26811.test.cldr.work (Z00187553PBD4KIC1VUZ7)"),
            ("Route 53 (private)", "a26811.test.cldr.work (Z01280093U9DQ85NU9JHW)"),
            ("Route 53 (awc-test)", "a26811.awc-test.cldr.work (Z0437541IQ53QT543CLT)"),
        ],
        [1.8, 4.2],
    )

    doc.add_heading("Published artifacts (sandbox)", level=2)
    add_table(
        doc,
        ["Artifact", "OCI reference"],
        [
            ("Engine", "docker-sandbox.infra.cloudera.com/nijjwol-awc/engines/puppygraph-plugin:0.2.0"),
            ("Blueprint", "docker-sandbox.infra.cloudera.com/nijjwol-awc/blueprints/puppygraph:0.2.0"),
            ("Chart", "oci://docker-sandbox.infra.cloudera.com/nijjwol-awc/charts/puppygraph:0.2.0"),
            ("Image", "docker-sandbox.infra.cloudera.com/nijjwol-awc/puppygraph/puppygraph:0.111"),
        ],
        [1.2, 5.8],
    )

    doc.add_heading("Current known state (pseteam)", level=2)
    add_table(
        doc,
        ["Step", "Status"],
        [
            ("ACE plugin + validate", "Done"),
            ("Publish to docker-sandbox", "Done (0.2.0)"),
            ("MARKETPLACE_REGISTRIES updated", "Done"),
            ("Sandbox project public read", "Per admin guidance"),
            ("awc-demo sync", "Works (synced=9)"),
            ("Sandbox sync from cluster", "Blocked — DNS no such host"),
            ("Marketplace UI for PuppyGraph", "Pending DNS fix or awc-demo fallback"),
        ],
        [2.5, 3.5],
    )

    doc.add_heading("Command cheat sheet", level=2)
    add_code_block(
        doc,
        """export KUBECONFIG=~/.kube/pseteam-aws-awc-proj-kube-config.yaml
REGISTRY=docker-sandbox.infra.cloudera.com
NAMESPACE=nijjwol-awc
VERSION=0.2.0

docker login docker-sandbox.infra.cloudera.com
helm registry login docker-sandbox.infra.cloudera.com
helm show chart oci://${REGISTRY}/${NAMESPACE}/charts/puppygraph:${VERSION}

./awc-marketplace validate ../ace-engines/puppygraph
./awc-marketplace publish --force --push --version ${VERSION} \\
  --destination-registry ${REGISTRY} --namespace ${NAMESPACE} ../ace-engines/puppygraph
./awc-marketplace publish --force --push --version ${VERSION} \\
  --blueprint ../ace-engines/puppygraph/blueprint.yaml \\
  --destination-registry ${REGISTRY} --namespace ${NAMESPACE} \\
  --instance puppygraph=puppygraph-plugin:${VERSION}

kubectl get secret awc-taikun-secrets -n awc-core \\
  -o jsonpath='{.data.MARKETPLACE_REGISTRIES}' | base64 -d; echo
kubectl rollout restart deployment/awc-console -n awc-core
kubectl logs -n awc-core deploy/awc-console --tail=200 | grep -iE 'marketplace|sync|error'""",
    )

    doc.add_heading("Document history", level=2)
    add_table(
        doc,
        ["Date", "Notes"],
        [
            ("2026-05-26", "Initial runbook from pseteam PuppyGraph onboarding; sandbox-first; DNS blocker documented"),
        ],
        [1.2, 5.8],
    )

    # Footer on first section - document properties
    doc.core_properties.title = "AWC Marketplace Runbook: PuppyGraph ACE Engine"
    doc.core_properties.subject = "Internal Cloudera runbook"
    doc.core_properties.author = "Cloudera SE"

    doc.save(OUTPUT)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    build()

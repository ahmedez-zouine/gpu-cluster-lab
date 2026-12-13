---
title: Overview
hide:
  - navigation
  - toc
---

<div class="g-hero-wrap">
<div class="g-hero">
  <div class="g-hero-copy">
    <div class="g-status-line"><span class="g-live"></span>Next · {{NEXT_STEP}}</div>
    <h1 class="g-title">Bare-metal GPU cluster, built from scratch</h1>
    <p class="g-lead">
      Step-by-step build notes, real terminal output, and sanitized configs across 150 steps:
      PXE boot, VLANs and BMC hardening, MAAS, Ansible, Slurm, ZFS, and day-two incident fixes.
    </p>
    <div class="g-actions">
      <a class="g-btn g-btn--primary" href="phases/phase-00-foundations/">Start at Phase 0</a>
      <a class="g-btn g-btn--quiet" href="progress/">All 150 steps</a>
    </div>
    <div class="g-progress">
      <div class="g-progress-row">
        <span>Overall progress · {{SECTIONS_DONE}}/{{SECTIONS_TOTAL}} sections done</span>
        <span><strong>{{STEPS_DONE}} / {{STEPS_TOTAL}}</strong> ({{STEPS_PCT}}%)</span>
      </div>
      <div class="g-bar"><span style="width:{{STEPS_PCT}}%"></span></div>
    </div>
  </div>
  <figure class="g-shot">
    <div class="g-shot-media">
      <img src="assets/cluster-room.jpg" alt="Isometric 3D lab room: access door, crash cart with admin laptop, two racks holding GPU nodes and sw-core01, and researcher workstation" loading="eager" fetchpriority="high" />
    </div>
    <figcaption class="g-shot-bar">
      <span>R01 + R02 · 6 servers · 16 GPUs · 6 VLANs</span>
      <span>Click to zoom</span>
    </figcaption>
  </figure>
</div>
</div>

{{ROADMAP}}

<div class="g-section-head">
  <div>
    <h2 class="g-h" id="network-plan">VLAN &amp; Rack Inspector</h2>
    <p class="g-sub">Select a VLAN to inspect its subnet, switch ports, ACL policy, and attached rack hosts</p>
  </div>
</div>

<div class="g-inspector" data-vlan-inspector>
  <div class="g-vlan-tabs" role="tablist" aria-label="Cluster VLANs">
    <button type="button" role="tab" class="g-vlan-tab v10 is-active" data-vlan-btn="10" aria-selected="true">
      <span class="g-vlan-tab-id">VLAN 10</span>
      <span class="g-vlan-tab-name">BMC_OOB</span>
    </button>
    <button type="button" role="tab" class="g-vlan-tab v20" data-vlan-btn="20" aria-selected="false">
      <span class="g-vlan-tab-id">VLAN 20</span>
      <span class="g-vlan-tab-name">OS_MGMT</span>
    </button>
    <button type="button" role="tab" class="g-vlan-tab v30" data-vlan-btn="30" aria-selected="false">
      <span class="g-vlan-tab-id">VLAN 30</span>
      <span class="g-vlan-tab-name">DATA_NET</span>
    </button>
    <button type="button" role="tab" class="g-vlan-tab v40" data-vlan-btn="40" aria-selected="false">
      <span class="g-vlan-tab-id">VLAN 40</span>
      <span class="g-vlan-tab-name">PXE_PROV</span>
    </button>
    <button type="button" role="tab" class="g-vlan-tab v50" data-vlan-btn="50" aria-selected="false">
      <span class="g-vlan-tab-id">VLAN 50</span>
      <span class="g-vlan-tab-name">STORAGE</span>
    </button>
    <button type="button" role="tab" class="g-vlan-tab v60" data-vlan-btn="60" aria-selected="false">
      <span class="g-vlan-tab-id">VLAN 60</span>
      <span class="g-vlan-tab-name">GPU_FABRIC</span>
    </button>
  </div>
  <div class="g-inspector-body" role="tabpanel">
    <div>
      <div class="g-vlan-head">
        <span class="g-vlan-pill" data-v-id>VLAN 10</span>
        <span class="g-vlan-title" data-v-name>BMC_OOB</span>
        <span class="g-vlan-cidr"><span data-v-subnet>10.10.0.0/24</span> · <span data-v-gw>gw 10.10.0.1</span></span>
      </div>
      <p class="g-vlan-role" data-v-role>Out-of-band BMC web console and Redfish API (HTTPS 443). No DHCP.</p>
      <dl class="g-vlan-facts">
        <div class="g-vlan-fact"><dt>Ports</dt><dd data-v-ports>Eth1/1, 1/4, 1/7, 1/10, 1/13, 1/16, 1/47</dd></div>
        <div class="g-vlan-fact"><dt>Allow</dt><dd class="is-allow" data-v-allow>sre-laptop &amp; MAAS controller -> TCP 443</dd></div>
        <div class="g-vlan-fact"><dt>Deny</dt><dd class="is-deny" data-v-deny>VLAN 30 researchers -> Any (ACL enforced in Step 1.10)</dd></div>
      </dl>
    </div>
    <div class="g-rack-map">
      <div class="g-rack-caption"><span>Attached hosts</span><span>sw-core01 (default deny)</span></div>
      <div class="g-rack-grid">
        <div class="g-node is-lit" data-node="gpu01"><span class="g-node-name">gpu01</span><span class="g-node-slot">R01-U10</span></div>
        <div class="g-node is-lit" data-node="gpu02"><span class="g-node-name">gpu02</span><span class="g-node-slot">R01-U12</span></div>
        <div class="g-node is-lit" data-node="gpu03"><span class="g-node-name">gpu03</span><span class="g-node-slot">R01-U14</span></div>
        <div class="g-node is-lit" data-node="gpu04"><span class="g-node-name">gpu04</span><span class="g-node-slot">R01-U16</span></div>
        <div class="g-node is-lit" data-node="storage01"><span class="g-node-name">storage01</span><span class="g-node-slot">R02-U04</span></div>
        <div class="g-node is-lit" data-node="mgmt01"><span class="g-node-name">mgmt01</span><span class="g-node-slot">R02-U06</span></div>
        <div class="g-node is-lit" data-node="laptop"><span class="g-node-name">sre-laptop</span><span class="g-node-slot">Eth1/47</span></div>
        <div class="g-node" data-node="ws"><span class="g-node-name">ws-research01</span><span class="g-node-slot">Eth1/40</span></div>
      </div>
    </div>
  </div>
</div>

<div class="g-section-head">
  <div>
    <h2 class="g-h" id="what-it-covers">Core areas</h2>
    <p class="g-sub">Jump directly into any layer of the build</p>
  </div>
</div>

<div class="g-block" markdown="1">

<div class="grid cards" markdown>

-   :lucide-cable:{ .lg } **Network &amp; BMC**

    Switch VLANs, LLDP cable checks, static BMC IPs, credential vaulting, Redfish over HTTPS.

    [Phase 1](phases/phase-01-network-bmc/index.md)

-   :lucide-hard-drive-download:{ .lg } **Provisioning**

    PXE bench (`dnsmasq`, TFTP, GRUB, autoinstall), then MAAS enlistment and deployment.

    [Phase 0](phases/phase-00-foundations/index.md) · [Phase 2](phases/phase-02-pxe-maas/index.md)

-   :lucide-git-branch:{ .lg } **Automation &amp; Identity**

    Ansible canary and rolling baselines from Git, FreeIPA HBAC/sudo, Prometheus &amp; Grafana.

    [Phase 3](phases/phase-03-ansible-baseline/index.md)

-   :lucide-server:{ .lg } **Compute &amp; Storage**

    Signed GPU drivers, containers, Slurm with MUNGE, ZFS quotas/snapshots, RAID0 scratch.

    [Phase 4](phases/phase-04-gpu-slurm-storage/index.md)

-   :lucide-network:{ .lg } **Multi-Node Training**

    Lossless RoCE (`MTU 9000`, PFC/ECN), 16-GPU Slurm jobs, checkpoint/requeue, preemption.

    [Track F](tracks/track-f-gpu-fabric/index.md)

-   :lucide-wrench:{ .lg } **Day-Two Incidents**

    GPU off bus, ECC memory, worn NVMe, MUNGE mismatch, Secure Boot driver, BMC SAN cert.

    [Track D](tracks/track-d-incidents/index.md)

</div>

</div>

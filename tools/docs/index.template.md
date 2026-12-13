---
title: Overview
hide:
  - navigation
  - toc
---

<div class="g-hero">
  <div>
    <div class="g-meta"><span class="g-live"></span>Next · {{NEXT_STEP}}</div>
    <h1 class="g-title">Building a bare-metal GPU cluster from the first cable</h1>
    <p class="g-lead">
      My working notes from a 150-step lab. Each page has the commands I ran,
      the output I got and the config files, from PXE boot and switch VLANs
      to Slurm, ZFS and day-two incident fixes.
    </p>
    <div class="g-actions">
      <a class="g-btn g-btn--primary" href="phases/phase-00-foundations/">Start at Phase 0</a>
      <a class="g-btn g-btn--quiet" href="progress/">See progress</a>
    </div>
    <div class="g-progress">
      <div class="g-progress-row">
        <span>Overall</span>
        <span><strong>{{STEPS_DONE}} / {{STEPS_TOTAL}}</strong> steps · {{STEPS_PCT}}%</span>
      </div>
      <div class="g-bar"><span style="width:{{STEPS_PCT}}%"></span></div>
    </div>
  </div>
  <figure class="g-shot">
    <img src="assets/cluster-room.jpg" alt="The lab room: access door, crash cart with the admin laptop, two racks with GPU nodes and the core switch, and a researcher desk" />
  </figure>
</div>

<div class="g-stats">
  <div class="g-stat">
    <div class="g-stat-label">Steps done</div>
    <div class="g-stat-value">{{STEPS_DONE}}/{{STEPS_TOTAL}}</div>
    <div class="g-stat-note">{{STEPS_PCT}}% of the lab</div>
  </div>
  <div class="g-stat">
    <div class="g-stat-label">Sections finished</div>
    <div class="g-stat-value">{{SECTIONS_DONE}}/{{SECTIONS_TOTAL}}</div>
    <div class="g-stat-note">10 phases, 4 tracks</div>
  </div>
  <div class="g-stat">
    <div class="g-stat-label">Servers</div>
    <div class="g-stat-value">6</div>
    <div class="g-stat-note">4 GPU, 1 storage, 1 mgmt</div>
  </div>
  <div class="g-stat">
    <div class="g-stat-label">GPUs</div>
    <div class="g-stat-value">16</div>
    <div class="g-stat-note">4 per node, 48 GB each</div>
  </div>
</div>

<h2 class="g-h" id="roadmap">Roadmap</h2>
<p class="g-sub">One row per phase, one port per step. Updated from STEPS.md on every build</p>

{{ROADMAP}}

<h2 class="g-h" id="what-it-covers">What it covers</h2>
<p class="g-sub">Grouped by the network each part of the work lives on</p>

<div class="g-block" markdown="1">

<div class="grid cards" markdown>

-   :lucide-cable:{ .lg } **Network and BMC**

    ---

    Switch VLANs and access ports, cable checks with LLDP, static BMC addresses, credential rotation, IPMI off, Redfish over HTTPS.

    [Phase 1](phases/phase-01-network-bmc/index.md)

-   :lucide-hard-drive-download:{ .lg } **Provisioning**

    ---

    DHCP, TFTP and GRUB on a bench, an unattended Ubuntu install, then MAAS enlistment, commissioning and deployment.

    [Phase 0](phases/phase-00-foundations/index.md) · [Phase 2](phases/phase-02-pxe-maas/index.md)

-   :lucide-git-branch:{ .lg } **Automation and identity**

    ---

    Ansible canary and rolling runs from Git, FreeIPA with HBAC and sudo rules, Prometheus and Grafana.

    [Phase 3](phases/phase-03-ansible-baseline/index.md)

-   :lucide-server:{ .lg } **Compute and storage**

    ---

    Signed GPU drivers, a container runtime, Slurm with MUNGE, a ZFS pool with quotas and snapshots, RAID0 scratch.

    [Phase 4](phases/phase-04-gpu-slurm-storage/index.md)

-   :lucide-network:{ .lg } **Multi-node training**

    ---

    Jumbo frames, PFC and ECN, a 16-GPU Slurm job, real scaling numbers, checkpoint and requeue, preemption.

    [Track F](tracks/track-f-gpu-fabric/index.md)

-   :lucide-wrench:{ .lg } **Day-two incidents**

    ---

    A GPU off the bus, ECC errors, a worn NVMe, a MUNGE key mismatch, Secure Boot refusing a driver, a cert without its IP.

    [Track D](tracks/track-d-incidents/index.md)

</div>

</div>

<h2 class="g-h" id="network-plan">Network plan</h2>
<p class="g-sub">Six VLANs with default deny between them. The second octet is the VLAN ID</p>

<div class="g-vlans">
  <div class="g-vlan v10"><span class="g-vlan-id">10</span><span class="g-vlan-name">BMC_OOB</span><span class="g-vlan-net">10.10.0.0/24</span><span class="g-vlan-use">BMC web and Redfish, admin laptop only</span></div>
  <div class="g-vlan v20"><span class="g-vlan-id">20</span><span class="g-vlan-name">OS_MANAGEMENT</span><span class="g-vlan-net">10.20.0.0/24</span><span class="g-vlan-use">SSH, Ansible, DNS, NTP, syslog</span></div>
  <div class="g-vlan v30"><span class="g-vlan-id">30</span><span class="g-vlan-name">DATA_NETWORK</span><span class="g-vlan-net">10.30.0.0/24</span><span class="g-vlan-use">Researchers and application traffic</span></div>
  <div class="g-vlan v40"><span class="g-vlan-id">40</span><span class="g-vlan-name">PROVISIONING</span><span class="g-vlan-net">10.40.0.0/24</span><span class="g-vlan-use">PXE boot, DHCP from MAAS only</span></div>
  <div class="g-vlan v50"><span class="g-vlan-id">50</span><span class="g-vlan-name">STORAGE</span><span class="g-vlan-net">10.50.0.0/24</span><span class="g-vlan-use">Storage backend</span></div>
  <div class="g-vlan v60"><span class="g-vlan-id">60</span><span class="g-vlan-name">GPU_FABRIC</span><span class="g-vlan-net">10.60.0.0/24</span><span class="g-vlan-use">RoCE between GPU nodes, MTU 9000</span></div>
</div>

<div class="g-block" markdown="1">

```mermaid
flowchart LR
  laptop["sre-laptop · Eth1/47"] -->|VLAN 10| sw
  ws["ws-research01 · Eth1/40"] -->|VLAN 30| sw
  sw{{"sw-core01 · L3 switch and ACLs"}}
  sw -->|"10, 20, 40"| mgmt["mgmt01 · MAAS, DNS, slurmctld"]
  sw -->|"10, 20, 30, 50"| stor["storage01 · ZFS"]
  sw -->|"10, 20, 30, 50, 60"| gpu["gpu01 to gpu04 · 4 GPUs each"]
  sw -->|trunk| fw["fw01 · uplink"]
```

</div>

<h2 class="g-h" id="how-to-read">How the notes are written</h2>
<p class="g-sub">The same shape on every phase page</p>

<div class="g-block" markdown="1">

1. **What the step is for**, in a few lines, before any command.
2. **Every command and why it runs**, with the flags spelled out.
3. **The output I actually saw**, including the mistakes, like the BMC address typed as `10.10.0.111`.
4. **Takeaways** that carry over to a real cluster.

Config files sit next to the notes in `configs/` and are linked from the step that uses them.
Passwords never go into Git; the configs only point at vault paths. Hover any underlined
term, like BMC or PXE, for a short definition.

```text
gpu-cluster-lab/
├── STEPS.md              150 checkboxes, the source of every number on this site
├── phases/phase-XX-*/    README notes, configs/, scripts/, assets/
├── tracks/track-*/       side tracks and incident runbooks
├── scripts/              update_progress.py
└── tools/docs/           builds this site from the folders above
```

</div>

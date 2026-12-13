---
title: Overview
hide:
  - navigation
  - toc
---

<div class="g-hero-wrap">
<div class="g-hero">
<div class="g-hero-copy">
<a class="g-status-line" href="{{NEXT_FOLDER}}/"><span class="g-live"></span>Next · {{NEXT_STEP}}</a>
<h1 class="g-title">Bare-metal GPU cluster, built end to end</h1>
<p class="g-lead">Build notes, terminal logs, and sanitized configs across 150 steps: PXE, VLANs, BMC/Redfish, MAAS, Ansible, Slurm, ZFS, and day-two incidents.</p>
<div class="g-actions">
<a class="g-btn g-btn--primary" href="{{NEXT_FOLDER}}/">{{NEXT_CTA}}<span class="g-btn-arrow" aria-hidden="true">&rarr;</span></a>
<a class="g-btn g-btn--quiet" href="progress/">All {{STEPS_TOTAL}} steps</a>
</div>
<div class="g-progress">
<div class="g-progress-row">
<span>{{SECTIONS_DONE}} of {{SECTIONS_TOTAL}} sections complete</span>
<span><strong>{{STEPS_DONE}} / {{STEPS_TOTAL}}</strong> &middot; {{STEPS_PCT}}%</span>
</div>
<div class="g-bar"><span style="width:{{STEPS_PCT}}%"></span></div>
</div>
</div>
<figure class="g-shot">
<img src="assets/cluster-room-light.png" width="1254" height="659" alt="Isometric 3D lab room: access door, crash cart with admin laptop, two racks holding GPU nodes and sw-core01, and researcher workstation" loading="eager" fetchpriority="high" />
<figcaption class="g-shot-bar">2 racks &middot; 6 servers &middot; 16 GPUs &middot; 6 VLANs &middot; click to zoom</figcaption>
</figure>
</div>
</div>

{{ROADMAP}}

<div class="g-section-head">
<div>
<h2 class="g-h" id="network-plan">Network &amp; Rack Topology</h2>
<p class="g-sub">Select a VLAN to inspect its subnet, switch ports, ACL policy, and attached rack hosts.</p>
</div>
</div>

<div class="g-inspector" data-vlan-inspector>
<div class="g-vlan-tabs" role="tablist" aria-label="Cluster VLANs">
<button type="button" role="tab" class="g-vlan-tab is-active" data-vlan-btn="10" aria-selected="true">
<span class="g-vlan-tab-id">10</span>
<span class="g-vlan-tab-name">BMC_OOB</span>
</button>
<button type="button" role="tab" class="g-vlan-tab" data-vlan-btn="20" aria-selected="false">
<span class="g-vlan-tab-id">20</span>
<span class="g-vlan-tab-name">OS_MGMT</span>
</button>
<button type="button" role="tab" class="g-vlan-tab" data-vlan-btn="30" aria-selected="false">
<span class="g-vlan-tab-id">30</span>
<span class="g-vlan-tab-name">DATA_NET</span>
</button>
<button type="button" role="tab" class="g-vlan-tab" data-vlan-btn="40" aria-selected="false">
<span class="g-vlan-tab-id">40</span>
<span class="g-vlan-tab-name">PXE_PROV</span>
</button>
<button type="button" role="tab" class="g-vlan-tab" data-vlan-btn="50" aria-selected="false">
<span class="g-vlan-tab-id">50</span>
<span class="g-vlan-tab-name">STORAGE</span>
</button>
<button type="button" role="tab" class="g-vlan-tab" data-vlan-btn="60" aria-selected="false">
<span class="g-vlan-tab-id">60</span>
<span class="g-vlan-tab-name">GPU_FABRIC</span>
</button>
</div>
<div class="g-inspector-body" role="tabpanel">
<div class="g-vlan-info">
<div class="g-vlan-head">
<span class="g-vlan-pill" data-v-id>VLAN 10</span>
<span class="g-vlan-title" data-v-name>BMC_OOB</span>
<span class="g-vlan-cidr"><span data-v-subnet>10.10.0.0/24</span> &middot; <span data-v-gw>gw 10.10.0.1</span></span>
</div>
<p class="g-vlan-role" data-v-role>Out-of-band BMC web console and Redfish API (HTTPS 443). No DHCP.</p>
<dl class="g-vlan-facts">
<div class="g-vlan-fact"><dt><span class="g-fact-tag">Ports</span></dt><dd data-v-ports>Eth1/1, 1/4, 1/7, 1/10, 1/13, 1/16, 1/47</dd></div>
<div class="g-vlan-fact"><dt><span class="g-fact-tag is-allow">Allow</span></dt><dd data-v-allow>sre-laptop &amp; MAAS controller -> TCP 443</dd></div>
<div class="g-vlan-fact"><dt><span class="g-fact-tag is-deny">Deny</span></dt><dd data-v-deny>VLAN 30 researchers -> Any (ACL enforced in Step 1.10)</dd></div>
</dl>
</div>
<div class="g-rack-map">
<div class="g-rack-caption"><span>Attached hosts</span><span>sw-core01 &middot; default deny</span></div>
<div class="g-rack-group">
<div class="g-rack-label">Rack R01 &middot; GPU Compute</div>
<div class="g-rack-grid">
<div class="g-node is-lit" data-node="gpu01"><span class="g-node-name">gpu01</span><span class="g-node-slot">U10</span></div>
<div class="g-node is-lit" data-node="gpu02"><span class="g-node-name">gpu02</span><span class="g-node-slot">U12</span></div>
<div class="g-node is-lit" data-node="gpu03"><span class="g-node-name">gpu03</span><span class="g-node-slot">U14</span></div>
<div class="g-node is-lit" data-node="gpu04"><span class="g-node-name">gpu04</span><span class="g-node-slot">U16</span></div>
</div>
</div>
<div class="g-rack-group">
<div class="g-rack-label">Rack R02 &amp; Endpoints</div>
<div class="g-rack-grid">
<div class="g-node is-lit" data-node="storage01"><span class="g-node-name">storage01</span><span class="g-node-slot">U04</span></div>
<div class="g-node is-lit" data-node="mgmt01"><span class="g-node-name">mgmt01</span><span class="g-node-slot">U06</span></div>
<div class="g-node is-lit" data-node="laptop"><span class="g-node-name">sre-laptop</span><span class="g-node-slot">Eth1/47</span></div>
<div class="g-node" data-node="ws"><span class="g-node-name">ws-research01</span><span class="g-node-slot">Eth1/40</span></div>
</div>
</div>
</div>
</div>
</div>

<div class="g-section-head">
<div>
<h2 class="g-h" id="what-it-covers">Core Areas</h2>
<p class="g-sub">Jump directly to any layer of the cluster build.</p>
</div>
</div>

<div class="g-areas-wrap">
<div class="g-areas">
<a class="g-area" href="phases/phase-01-network-bmc/">
<div class="g-area-top">
<span class="g-area-ico" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="4" width="20" height="6" rx="1.5"/><rect x="2" y="14" width="20" height="6" rx="1.5"/><path d="M6 7h.01M10 7h.01M6 17h.01M10 17h.01"/></svg></span>
<span class="g-area-tag">Phase 1</span>
</div>
<h3 class="g-area-title">Network &amp; BMC</h3>
<p class="g-area-desc">Switch VLANs, LLDP cable checks, static BMC IPs, vault credentials, and Redfish over HTTPS.</p>
<div class="g-area-foot">
<span class="g-area-stack">VLANs &middot; LLDP &middot; Redfish</span>
<span class="g-area-go" aria-hidden="true">&rarr;</span>
</div>
</a>
<a class="g-area" href="phases/phase-00-foundations/">
<div class="g-area-top">
<span class="g-area-ico" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><rect x="3" y="17" width="18" height="4" rx="1.5"/></svg></span>
<span class="g-area-tag">Phase 0 &middot; 2</span>
</div>
<h3 class="g-area-title">PXE &amp; Provisioning</h3>
<p class="g-area-desc">PXE bench with dnsmasq, TFTP, GRUB, and autoinstall, scaling up to MAAS bare-metal deployment.</p>
<div class="g-area-foot">
<span class="g-area-stack">PXE &middot; TFTP &middot; MAAS</span>
<span class="g-area-go" aria-hidden="true">&rarr;</span>
</div>
</a>
<a class="g-area" href="phases/phase-03-ansible-baseline/">
<div class="g-area-top">
<span class="g-area-ico" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="6" cy="18" r="2.5"/><path d="M6 8.5v7M18 8.5c0 4-3 5.5-12 5.5"/></svg></span>
<span class="g-area-tag">Phase 3</span>
</div>
<h3 class="g-area-title">Automation &amp; Identity</h3>
<p class="g-area-desc">Git-driven Ansible canary and rolling baselines, FreeIPA HBAC and sudo, Prometheus, and Grafana.</p>
<div class="g-area-foot">
<span class="g-area-stack">Ansible &middot; FreeIPA &middot; Grafana</span>
<span class="g-area-go" aria-hidden="true">&rarr;</span>
</div>
</a>
<a class="g-area" href="phases/phase-04-gpu-slurm-storage/">
<div class="g-area-top">
<span class="g-area-ico" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><rect x="10" y="10" width="4" height="4" rx="0.5"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></svg></span>
<span class="g-area-tag">Phase 4</span>
</div>
<h3 class="g-area-title">Compute &amp; Storage</h3>
<p class="g-area-desc">Signed GPU drivers, containers, Slurm with MUNGE, ZFS datasets and snapshots, and RAID0 scratch.</p>
<div class="g-area-foot">
<span class="g-area-stack">CUDA &middot; Slurm &middot; ZFS</span>
<span class="g-area-go" aria-hidden="true">&rarr;</span>
</div>
</a>
<a class="g-area" href="tracks/track-f-gpu-fabric/">
<div class="g-area-top">
<span class="g-area-ico" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="5" rx="1"/><rect x="3" y="16" width="6" height="5" rx="1"/><rect x="15" y="16" width="6" height="5" rx="1"/><path d="M12 8v4M6 16v-2a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v2"/></svg></span>
<span class="g-area-tag">Track F</span>
</div>
<h3 class="g-area-title">Multi-Node Training</h3>
<p class="g-area-desc">Lossless RoCE fabric with MTU 9000 and PFC/ECN, 16-GPU Slurm jobs, and checkpoint preemption.</p>
<div class="g-area-foot">
<span class="g-area-stack">RoCE &middot; PFC/ECN &middot; NCCL</span>
<span class="g-area-go" aria-hidden="true">&rarr;</span>
</div>
</a>
<a class="g-area" href="tracks/track-d-incidents/">
<div class="g-area-top">
<span class="g-area-ico" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l2.5-7 5 14 2.5-7H21"/></svg></span>
<span class="g-area-tag">Track D</span>
</div>
<h3 class="g-area-title">Day-Two Incidents</h3>
<p class="g-area-desc">GPU off bus, ECC memory faults, worn NVMe, MUNGE mismatch, Secure Boot drivers, and BMC SAN certs.</p>
<div class="g-area-foot">
<span class="g-area-stack">ECC &middot; NVMe &middot; Secure Boot</span>
<span class="g-area-go" aria-hidden="true">&rarr;</span>
</div>
</a>
</div>
</div>

<div class="g-visitors-wrap">
<div class="g-visitors">
<div class="g-visitors-head">
<h2 class="g-h" id="visitors">Visitor Map</h2>
<span class="g-visitors-note">Live readership across the lab docs</span>
</div>
<div class="g-visitors-map">
<iframe class="g-visitors-frame" title="Visitor Map" loading="lazy" scrolling="no" sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox" srcdoc="&lt;!doctype html&gt;&lt;html lang='en'&gt;&lt;head&gt;&lt;meta charset='utf-8'&gt;&lt;style&gt;html,body{margin:0;padding:0;background:transparent;overflow:hidden;text-align:center}img,canvas,div,a{max-width:100%!important;margin:0 auto!important}&lt;/style&gt;&lt;/head&gt;&lt;body&gt;&lt;script type='text/javascript' id='mapmyvisitors' src='https://mapmyvisitors.com/map.js?cl=080808&amp;amp;w=a&amp;amp;t=tt&amp;amp;d=9ChD7i1D2T_sHr382C3wYWz_DKj9rMN2gZ2nwKgj2Wg&amp;amp;co=ffffff&amp;amp;cmo=3acc3a&amp;amp;cmn=ff5353&amp;amp;ct=2170e0'&gt;&lt;/script&gt;&lt;/body&gt;&lt;/html&gt;"></iframe>
</div>
</div>
</div>

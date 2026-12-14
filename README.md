# gpu-cluster-lab

[![CI](https://github.com/archsys-solvers/gpu-cluster-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/archsys-solvers/gpu-cluster-lab/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-GitHub%20Pages-0369a1)](https://archsys-solvers.github.io/gpu-cluster-lab/)
![Progress](https://img.shields.io/badge/progress-20%2F150%20steps-0969da)
![Ubuntu](https://img.shields.io/badge/OS-Ubuntu%2024.04-E95420)
![Focus](https://img.shields.io/badge/focus-Slurm%20%7C%20Ansible%20%7C%20ZFS%20%7C%20GPU-2da44e)
[![Sponsor](https://img.shields.io/badge/Sponsor-Buy%20Me%20a%20Coffee-FFDD00?logo=buymeacoffee&logoColor=000000)](https://buymeacoffee.com/ahmed.ezzouine)

My personal notes, configs, and command logs from working through a 150-step bare-metal GPU cluster lab. It covers the full build from first cable and PXE boot up to Slurm, ZFS storage, monitoring, multi-node training, and day-two fault recovery.

<p align="center">
  <img src="assets/cluster-room-light.png" alt="Isometric 3D GPU cluster room layout: access-controlled door, admin crash cart, dual server and switch racks with cold/hot aisles, and research workstation on VLAN 30" width="860" />
  <br />
  <sub><em>Lab layout: access-controlled room, admin crash cart, GPU & switch racks (cold/hot aisles), and researcher workstation (VLAN 30).</em></sub>
</p>

## What This Lab Covers

| Area | Topics |
| --- | --- |
| **Network & BMC** | VLANs, switch ports, ACLs, BMC/Redfish, HTTPS certs, WireGuard |
| **Provisioning** | PXE, DHCP/TFTP, GRUB, Ubuntu autoinstall, MAAS, cloud-init, offline mirrors |
| **Automation & Identity** | Ansible baselines (canary and rolling runs), FreeIPA, HBAC, sudo rules, certmonger |
| **Compute & Storage** | GPU drivers, container runtime, Slurm (`slurmctld`/`slurmd`), MUNGE, ZFS pools, quotas, RAID0 scratch |
| **Verification & Monitoring** | CPU/RAM/disk/GPU burn-in tests, multi-GPU network checks, Prometheus, Grafana |
| **Workloads & Operations** | Multi-node training (ViT, LoRA), PFC/ECN lossless fabric, checkpoint/requeue, preemption, Open OnDemand, JupyterHub, MLflow, hardware incident fixes |

## Progress (`20 / 150` steps · `13.3%`)

Individual checkboxes for all 150 steps live in [`STEPS.md`](STEPS.md).

### Core Phases

| Phase | Focus | Steps | Status |
| --- | --- | :---: | --- |
| **Phase 0** | Foundations & design (PXE bench, IP/VLAN plan, asset inventory) | `8 / 8` | Done |
| **Phase 1** | Network & BMC (switch VLANs, Redfish, TLS certs, ACLs) | `11 / 11` | Done |
| **Phase 2** | PXE / MAAS / Ubuntu (mgmt01 bootstrap, enlistment, deploy, DNS, service VMs) | `0 / 13` | Not started |
| **Phase 3** | Ansible baseline (GitOps, hardening, FreeIPA, Prometheus & Grafana) | `0 / 14` | Not started |
| **Phase 4** | GPU, Slurm, storage (drivers, containers, Slurm, ZFS & local scratch) | `0 / 11` | Not started |
| **Phase 5** | Infrastructure verification (BMC health, burn-in tests, acceptance report) | `0 / 8` | Not started |
| **Phase 6** | Security acceptance & handover (negative/positive tests, drift, restore, WireGuard) | `0 / 10` | Not started |
| **Phase 7** | Onboarding & access (roles, project shares, POSIX ACLs, Open OnDemand, JupyterHub) | `0 / 13` | Not started |
| **Phase 8** | Research workloads (interactive shells, job arrays, LoRA training, serving, accounting) | `0 / 12` | Not started |
| **Phase 9** | Audit (allocation usage, login trails, drift review, audit report) | `0 / 8` | Not started |

### Side Tracks

| Track | Focus | Steps | Status |
| --- | --- | :---: | --- |
| **Track M** | Software without Internet (offline apt repo, Python wheelhouse, air-gap mirror) | `1 / 8` | In progress |
| **Track F** | GPU fabric and multi-node training (VLAN 60, jumbo frames, PFC/ECN, 16-GPU Slurm, preemption, MLflow) | `0 / 10` | Not started |
| **Track S** | One machine, for real (single-node Ansible, signed GPU drivers, Docker, Compose monitoring) | `0 / 11` | Not started |
| **Track D** | Day two: incidents, worked through (GPU off bus, ECC RAM, worn NVMe, MUNGE key, Secure Boot, BMC cert) | `0 / 13` | Not started |

## Layout & CI

Folders are added as I complete each phase:

```text
gpu-cluster-lab/
├── .github/workflows/ci.yml   # Repo hygiene, YAML/shell validation, and progress sync
├── .github/workflows/docs.yml # Auto-builds and deploys GitHub Pages on push to main
├── .gitignore                 # Keeps local simulator files, PDFs, and keys out of git
├── assets/                    # Lab diagrams and screenshots
├── README.md                  # Overview and phase progress
├── STEPS.md                   # Single source of truth for all 150 steps
├── phases/
│   ├── phase-00-foundations/  # Bench PXE boot, packet trace, IPAM & asset inventory
│   └── phase-01-network-bmc/  # Switch VLANs, BMC/Redfish, certs, ACLs, Gate 1
├── scripts/
│   └── update_progress.py     # Syncs badge, section counts, and status tables from STEPS.md
├── tools/docs/                # Syncs notes into docs/, checks links, and serves locally
├── zensical.toml              # Docs site config (GitHub Pages)
└── tracks/                    # Notes and incident runbooks per track
```

`STEPS.md` is the single source of truth for both this `README.md` and the live documentation site:
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request to `main`: blocks course files (`cluster-lab/`, PDFs) and private keys, validates all `.yml`/`.yaml` configs, checks all `.sh` scripts with `bash -n`, and keeps `README.md` + `STEPS.md` progress counters synced via [`scripts/update_progress.py`](scripts/update_progress.py).
- [`.github/workflows/docs.yml`](.github/workflows/docs.yml) automatically runs [`tools/docs/sync_content.py`](tools/docs/sync_content.py), builds the Zensical site, verifies all internal links and anchors with [`tools/docs/check_links.py`](tools/docs/check_links.py), and deploys to GitHub Pages whenever `STEPS.md`, `phases/**`, `tracks/**`, or site files update on `main`.
- Locally, run `bash tools/docs/serve.sh check` to sync `README.md` + `docs/` and run the full test suite in one step, or `bash tools/docs/serve.sh` for a live local preview.

## Note on Course Files

The offline lab simulator and PDFs stay local via [`.gitignore`](.gitignore). This repository only tracks my own notes, configs, and scripts.

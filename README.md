# gpu-cluster-lab

Hands-on notes, configuration snippets, and verification logs from building and operating a bare-metal GPU cluster end to end — covering networking, BMC setup, PXE/MAAS provisioning, Ansible baselines, FreeIPA identity, Slurm scheduling, ZFS storage, Prometheus/Grafana monitoring, multi-node GPU training, and day-two incident response.

## Lab Scope

| Layer | Technologies & Topics |
| --- | --- |
| **Network & Out-of-Band** | VLANs, switch ports, ACLs, BMC/Redfish, HTTPS certificates, WireGuard |
| **Provisioning** | PXE, DHCP/TFTP, GRUB, Ubuntu autoinstall, MAAS, cloud-init, offline mirrors |
| **Automation & Identity** | Ansible playbooks (canary & rolling runs), FreeIPA, HBAC, sudo rules, certmonger |
| **Compute & Storage** | GPU drivers & container runtime, Slurm (`slurmctld`/`slurmd`), MUNGE, ZFS pools, quotas & snapshots, RAID0 local scratch |
| **Verification & Monitoring** | CPU/memory/disk/GPU burn-in, multi-GPU network checks, Prometheus, Grafana |
| **Workloads & Operations** | Multi-node training (LoRA, ViT), PFC/ECN lossless fabric, checkpoint/requeue, preemption, Open OnDemand, JupyterHub, MLflow, hardware & cluster fault recovery |

## Progress (`0 / 150` steps)

Track individual step checkboxes in [`STEPS.md`](STEPS.md).

### Core Phases

| Phase | Topic | Steps | Status |
| --- | --- | :---: | --- |
| **Phase 0** | Foundations & design (PXE bench, IP/VLAN plan, asset inventory) | `0 / 8` | Not started |
| **Phase 1** | Network & BMC (switch VLANs, Redfish, TLS certs, ACLs) | `0 / 11` | Not started |
| **Phase 2** | PXE / MAAS / Ubuntu (mgmt01 bootstrap, enlistment, deployment, DNS, service VMs) | `0 / 13` | Not started |
| **Phase 3** | Ansible baseline (GitOps, hardening, FreeIPA, Prometheus & Grafana) | `0 / 14` | Not started |
| **Phase 4** | GPU, Slurm, storage (drivers, containers, Slurm, ZFS & scratch) | `0 / 11` | Not started |
| **Phase 5** | Infrastructure verification (BMC health, CPU/RAM/disk/GPU/network burn-in, acceptance report) | `0 / 8` | Not started |
| **Phase 6** | Security acceptance & handover (negative/positive tests, drift detection, backup restore, WireGuard) | `0 / 10` | Not started |
| **Phase 7** | Onboarding & access (roles, project shares, POSIX ACLs, Open OnDemand, JupyterHub, certmonger) | `0 / 13` | Not started |
| **Phase 8** | Research workloads (interactive shells, job arrays, LoRA training, serving, notebooks, accounting) | `0 / 12` | Not started |
| **Phase 9** | Audit (allocation usage, login & access trails, drift review, audit report) | `0 / 8` | Not started |

### Side Tracks

| Track | Topic | Steps | Status |
| --- | --- | :---: | --- |
| **Track M** | Software without Internet (offline apt repo, Python wheelhouse, air-gap transfer & mirror) | `0 / 8` | Not started |
| **Track F** | GPU fabric and multi-node training (VLAN 60, jumbo frames, PFC/ECN, 16-GPU Slurm, scaling, checkpoint/requeue, preemption, MLflow) | `0 / 10` | Not started |
| **Track S** | One machine, for real (single-node Ansible playbook, signed GPU drivers, Docker, Compose monitoring, multi-user ACLs) | `0 / 11` | Not started |
| **Track D** | Day two: incidents, worked through (GPU off bus, ECC memory, worn NVMe, MUNGE mismatch, Secure Boot, BMC SAN cert) | `0 / 13` | Not started |

## Repository Layout

Directories are added incrementally as each section is worked through:

```text
gpu-cluster-lab/
├── README.md        # Overview and phase-level progress
├── STEPS.md         # Full 150-step checklist
├── .gitignore       # Excludes local simulator, PDFs, keys, and secrets
├── phase-0/ ...     # Notes, configs, and command logs per phase
└── track-m/ ...     # Notes and incident write-ups per track
```

## Notes

- Local course materials (the offline simulator and cheatsheet PDFs) are excluded via [`.gitignore`](.gitignore) and are never committed.
- This repository contains only my own notes, configuration examples, and troubleshooting logs.

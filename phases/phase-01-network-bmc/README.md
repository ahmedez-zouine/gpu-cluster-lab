# Phase 1: Network & BMC

Physical racking and cabling, switch VLAN and port setup, cable verification against the MAC table, out-of-band BMC configuration, TLS certificates, Redfish checks, batch rollout across all six servers, and inter-VLAN ACL enforcement.

---

## Step 1.1: Rack, power and cable `gpu01`

### What this step is about (and why it helps)
A bare-metal server has no OS and no SSH yet. Before we touch the switch or install Ubuntu, we physically mount `gpu01` in `R01-U10`, connect redundant power feeds, and patch all three network ports into the exact switch ports documented in [`assets.csv`](../phase-00-foundations/configs/assets.csv).

One key hardware detail: the **BMC (Baseboard Management Controller)** runs on standby power. The moment a PSU gets power from a PDU, the BMC boots and brings up its network link even while the main server CPU/GPUs stay powered off.

### Physical Connections Completed (`gpu01` · `R01-U10` · Service Tag `J7K2QX3`)

<p align="center">
  <img src="assets/step-1.1-gpu01-cabling.jpg" alt="Rack R01/R02 overview and gpu01 rear panel cabled to PSU feeds and sw-core01 ports Eth1/1 (BMC), Eth1/2 (NIC1), Eth1/3 (NIC2)" width="820" />
  <br />
  <sub><em>Step 1.1 cabling: PSU 1 to PDU-A, PSU 2 to PDU-B, BMC to Eth1/1, NIC1 to Eth1/2, and NIC2 to Eth1/3 on sw-core01.</em></sub>
</p>

| Server Port | Cable / Transceiver | Connected To | Planned Network |
| --- | --- | --- | --- |
| `PSU 1` | Power cord (`C13 to C14`) | `PDU-A` (feed A) | Primary power feed |
| `PSU 2` | Power cord (`C13 to C14`) | `PDU-B` (feed B) | Redundant power feed |
| `BMC` (dedicated OOB) | `Cat6` patch + `1000BASE-T SFP` | `sw-core01 Eth1/1` (`48x SFP28`) | `VLAN 10` (`BMC_OOB`, `10.10.0.11`) |
| `NIC1` (PXE / Mgmt) | `OM4` fiber + `2x 25GBASE-SR SFP28` | `sw-core01 Eth1/2` | `VLAN 40` / `VLAN 20` (`10.20.0.11`) |
| `NIC2` (Data) | `OM4` fiber + `2x 25GBASE-SR SFP28` | `sw-core01 Eth1/3` | `VLAN 30` (`DATA_NETWORK`) |

- **Server label:** Service Tag `J7K2QX3`, BMC MAC `d0:94:66:a1:10:01`, initial BMC user `root` (rotated in Step `1.6`).

### Verification
- Both redundant PSUs connected to separate PDUs (`PDU-A` and `PDU-B`).
- BMC standby LED lit while the main host remains powered off.
- All three network cables match `assets.csv` (`Eth1/1`, `Eth1/2`, `Eth1/3`) and Service Tag (`J7K2QX3`) / initial BMC label credentials recorded.

### Quick Takeaways
- **Always split dual PSUs across `PDU-A` and `PDU-B`:** plugging both into the same PDU removes power redundancy.
- **Standby power brings the BMC online immediately:** you do not need to power on the host to reach the BMC once VLAN 10 and its IP are set.
- **Never plug an unaccepted server into a live production VLAN:** keep new hardware on dedicated onboarding/OOB VLANs until it passes verification and security acceptance.

---

## Step 1.2: Configure VLANs and switch ports

### What this step is about (and why it helps)
Out of the box, every port on `sw-core01` sits in default `VLAN 1`, meaning every plugged-in cable shares one flat broadcast domain. In this step we create the five base cluster VLANs from `ipam.csv`, assign `gpu01`, the admin laptop, and the researcher workstation to their designed access ports, and enable **LLDP** so the switch can discover what is physically connected on each port in Step `1.3`.

### Config saved in this step
- [`configs/sw-core01-vlans.cfg`](configs/sw-core01-vlans.cfg) (NX-OS-style switch configuration for VLANs `10`–`50`, access ports, and LLDP)

### How to solve it (every command explained on `sw-core01`)

#### 1. Enter configuration mode and create VLANs `10` through `50`
```text
configure terminal
vlan 10
  name BMC_OOB
vlan 20
  name OS_MANAGEMENT
vlan 30
  name DATA_NETWORK
vlan 40
  name PROVISIONING
vlan 50
  name STORAGE
```
- **What it does:** Creates five isolated Layer 2 VLANs matching `ipam.csv` with clear names so `show vlan brief` is easy to read. (`VLAN 60 GPU_FABRIC` is added later in Track F.)

#### 2. Assign `gpu01`, admin laptop, and researcher ports to their access VLANs
```text
interface Ethernet1/1
  description gpu01-bmc
  switchport mode access
  switchport access vlan 10

interface Ethernet1/2
  description gpu01-pxe
  switchport mode access
  switchport access vlan 40

interface Ethernet1/3
  description gpu01-data
  switchport mode access
  switchport access vlan 30

interface Ethernet1/47
  description sre-laptop
  switchport mode access
  switchport access vlan 10

interface Ethernet1/40
  description ws-research01
  switchport mode access
  switchport access vlan 30
```
- **What each line does:**
  - `description <label>`: tags the port with what should be plugged into it, making audits and troubleshooting much faster.
  - `switchport mode access`: sets the port as an untagged single-VLAN access port (for an end device like a BMC, NIC, or laptop) rather than a multi-VLAN trunk.
  - `switchport access vlan <id>`: puts that port into the exact VLAN from our design (`Eth1/1` & `Eth1/47` in `VLAN 10` so `sre-laptop` can reach `gpu01`'s BMC; `Eth1/40` in `VLAN 30` so the researcher workstation is kept away from BMCs and PXE).

#### 3. Enable LLDP (Link Layer Discovery Protocol)
```text
feature lldp
```
- **What it does:** Turns on IEEE `802.1AB` neighbor discovery on `sw-core01`.
- **Why we run it:** Lets us verify physical cabling from the switch CLI (`show lldp neighbors` / `show mac address-table`) in Step `1.3` instead of blindly trusting cable labels.

### Port Assignment Summary (`sw-core01`)

| Port | Description | Mode | VLAN | Purpose |
| --- | --- | --- | :---: | --- |
| `Ethernet1/1` | `gpu01-bmc` | Access | `10` (`BMC_OOB`) | `gpu01` out-of-band BMC |
| `Ethernet1/2` | `gpu01-pxe` | Access | `40` (`PROVISIONING`) | `gpu01` NIC1 PXE enlistment |
| `Ethernet1/3` | `gpu01-data` | Access | `30` (`DATA_NETWORK`) | `gpu01` NIC2 data port |
| `Ethernet1/40` | `ws-research01` | Access | `30` (`DATA_NETWORK`) | Researcher workstation |
| `Ethernet1/47` | `sre-laptop` | Access | `10` (`BMC_OOB`) | SRE admin crash-cart laptop |

### Quick Takeaways
- **Access vs Trunk:** use `switchport mode access` for single-VLAN endpoints (BMCs, workstations, initial PXE); later in Phase 2 (`2.2`), `NIC1` becomes a trunk carrying both `VLAN 40` and `VLAN 20`.
- **Always label switch ports (`description`)** right when you configure them so nobody unplugs or reassigns the wrong server port months later.
- **Remember to save switch configs in production** (`copy running-config startup-config`) so VLAN and port settings survive a power outage or switch reload.

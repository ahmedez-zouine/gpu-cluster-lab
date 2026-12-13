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

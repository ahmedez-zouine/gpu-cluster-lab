# Phase 1: Network & BMC

Physical racking and cabling, switch VLAN and port setup, cable verification against the MAC table, out-of-band BMC configuration, TLS certificates, Redfish checks, batch rollout across all six servers, and inter-VLAN ACL enforcement.

---

## Step 1.1: Rack, power and cable `gpu01`

### What this step is about (and why it helps)
A bare-metal server has no OS and no SSH yet. Before we touch the switch or install Ubuntu, we physically mount `gpu01` in `R01-U10`, connect redundant power feeds, and patch all three network ports into the exact switch ports documented in [`assets.csv`](../phase-00-foundations/configs/assets.csv).

One key hardware detail: the **BMC (Baseboard Management Controller)** runs on standby power. The moment a PSU gets power from a PDU, the BMC boots and brings up its network link even while the main server CPU/GPUs stay powered off.

### Physical Connections Completed (`gpu01` · `R01-U10` · Service Tag `J7K2QX3`)

| Server Port | Cable / Media | Connected To | Planned Network |
| --- | --- | --- | --- |
| `PSU 1` | Power cord | `PDU-A` | A-side power feed |
| `PSU 2` | Power cord | `PDU-B` | B-side redundant power feed |
| `BMC` (dedicated OOB) | Copper + SFP module | `sw-core01 Eth1/1` | `VLAN 10` (`BMC_OOB`, `10.10.0.11`) |
| `NIC1` (PXE / Mgmt) | 25G fiber | `sw-core01 Eth1/2` | `VLAN 40` / `VLAN 20` (`10.20.0.11`) |
| `NIC2` (Data) | 25G fiber | `sw-core01 Eth1/3` | `VLAN 30` (`DATA_NETWORK`) |

### Verification
- Both redundant PSUs connected to separate PDUs (`PDU-A` and `PDU-B`).
- BMC standby LED lit while the main host remains powered off.
- All three network cables match `assets.csv` (`Eth1/1`, `Eth1/2`, `Eth1/3`) and Service Tag (`J7K2QX3`) / initial BMC label credentials recorded.

### Quick Takeaways
- **Always split dual PSUs across `PDU-A` and `PDU-B`:** plugging both into the same PDU removes power redundancy.
- **Standby power brings the BMC online immediately:** you do not need to power on the host to reach the BMC once VLAN 10 and its IP are set.
- **Never plug an unaccepted server into a live production VLAN:** keep new hardware on dedicated onboarding/OOB VLANs until it passes verification and security acceptance.

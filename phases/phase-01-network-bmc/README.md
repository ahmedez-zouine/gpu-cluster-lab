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

---

## Step 1.3: Verify cable against port

### What this step is about (and why it helps)
Writing a clean switch config does not prove the physical cable is plugged into the right port. Before assigning any IP or opening a BMC web console, we cross-check what `sw-core01` actually sees on the wire (port link state, learned MAC addresses, and LLDP neighbors) against [`assets.csv`](../phase-00-foundations/configs/assets.csv).

### How to solve it (every command explained on `sw-core01`)

#### 1. Check VLAN port membership
```text
show vlan brief
```
- **What it does:** Lists each VLAN, its status (`active`), and which switch ports belong to it.
- **What to check:** `Eth1/1` and `Eth1/47` are in `VLAN 10 (BMC_OOB)`, `Eth1/3` and `Eth1/40` are in `VLAN 30 (DATA_NETWORK)`, and `Eth1/2` is in `VLAN 40 (PROVISIONING)`.

#### 2. Check physical link status, speed, and transceivers
```text
show interface status
```
- **What it does:** Shows link state (`connected`, `notconnec`, or `xcvrAbsen` = no SFP module inserted), assigned VLAN, speed, and transceiver type for every port.
- **What to check:** `Eth1/1` (`gpu01-bmc`) is `connected` at `1000 Mbps` (BMC runs on standby power), while `Eth1/2` (`gpu01-pxe`) and `Eth1/3` (`gpu01-data`) show `notconnec` because `gpu01`'s main OS/host is still powered off. `Eth1/47` (`sre-laptop`) is `notconnec` until we bring the laptop NIC up in Step `1.5`.

#### 3. Check learned MAC addresses against `assets.csv`
```text
show mac address-table
```
- **What it does:** Displays the Layer 2 forwarding table: which MAC address was learned on which VLAN and switch port.
- **What to check:** `* 10   d094.66a1.1001   dynamic   Eth1/1` matches `gpu01`'s BMC MAC (`d0:94:66:a1:10:01`) on `Eth1/1` in `VLAN 10`. (Cisco/NX-OS prints MACs in 3 dot-separated 4-hex groups instead of colons.)

#### 4. Confirm physical neighbor identities with LLDP
```text
show lldp neighbors
```
- **What it does:** Shows the advertised Device ID and remote Port ID of every connected neighbor.
- **What to check:** `bmc-J7K2QX3` (`gpu01`'s Service Tag from `assets.csv`) appears directly on `Eth1/1` with Port ID `d094.66a1.1001`, and the other five BMCs (`Eth1/4`, `1/7`, `1/10`, `1/13`, `1/16`), `ws-research01` (`Eth1/40`), and uplink firewall `fw01` (`Eth1/48`) all match the physical plan.

### Observed Key Outputs (`sw-core01`)

```text
sw-core01# show mac address-table
   VLAN     MAC Address      Type      age     Secure NTFY Ports
---------+-----------------+--------+---------+------+----+------------------
* 10       d094.66a1.1001    dynamic   0          F    F  Eth1/1
* 30       00e0.4c68.1a77    dynamic   0          F    F  Eth1/40

sw-core01# show lldp neighbors
Device ID            Local Intf      Hold-time  Capability  Port ID
bmc-J7K2QX3          Eth1/1          120        S           d094.66a1.1001
bmc-J7K2QX4          Eth1/4          120        S           d094.66a1.1002
bmc-J7K3RB1          Eth1/7          120        S           d094.66a1.1003
bmc-J7K3RB2          Eth1/10         120        S           d094.66a1.1004
bmc-F4M9TZ2          Eth1/13         120        S           d094.66a1.1005
bmc-F4M9TZ7          Eth1/16         120        S           d094.66a1.1006
ws-research01        Eth1/40         120        S           eno1
fw01                 Eth1/48         120        BR          Ethernet3
```

### Quick Takeaways
- **Fix cables, never bend the design:** if a server's BMC MAC shows up on the wrong switch port, move the physical cable to the right port instead of editing the switch config to match a miswired cable.
- **`notconnec` vs `xcvrAbsen`:** `notconnec` means a transceiver is inserted (`25Gbase-SR`) but the far-end host is powered off or unplugged; `xcvrAbsen` means the switch SFP cage is empty.
- **MAC + LLDP together** give 100% proof that `gpu01` (`J7K2QX3`, `d0:94:66:a1:10:01`) is physically patched into `Eth1/1` (`VLAN 10`).

---

## Step 1.4: Give the BMC an IP from the rack console

### What this step is about (and why it helps)
Out of the box, a BMC asks for an IP via DHCP, but `VLAN 10 (BMC_OOB)` intentionally has **no DHCP server** so out-of-band management addresses stay static and predictable. Before we can open the BMC web interface or talk to Redfish from the admin laptop, we connect a crash cart (monitor + keyboard) directly to `gpu01` and set its static IP in BIOS/UEFI System Setup (`F2`).

### Settings Configured (`gpu01` · `RS-4200 G2` · Service Tag `J7K2QX3`)
Path on Server Console: **`F2 (System Setup)` -> `BMC Settings` -> `Network` -> `Back` -> `Finish` -> `Yes`**

| Setting | Value |
| --- | --- |
| Enable NIC | `Enabled` |
| NIC Selection | `Dedicated` (`d0:94:66:a1:10:01`) |
| Enable DHCP | `Disabled` |
| Static IP Address | `10.10.0.11` |
| Static Subnet Mask | `255.255.255.0` |
| Static Gateway | `10.10.0.1` |

### Fault Caught & Resolved During Verification
- Initial check showed `BMC IP: 10.10.0.111` (extra digit typo), which caused `ping 10.10.0.11` from `sre-laptop` (`10.10.0.100/24`) to fail with `Destination Host Unreachable` and `ip neigh` showing `10.10.0.11 dev enp2s0 FAILED`.
- Corrected the static IP in `BMC Settings -> Network` to `10.10.0.11` and saved.

### Quick Takeaways
- **Use the `Dedicated` BMC NIC:** keeps out-of-band traffic physically separated from host NICs (`NIC1`/`NIC2`) on `VLAN 10`.
- **No DHCP on OOB VLANs is deliberate:** static IPs (`10.10.0.11`..`10.10.0.41`) guarantee you can still reach a server's BMC even if every DHCP server in the cluster is down.
- **ARP `FAILED` on a known-good VLAN** is an immediate clue to check for an IP typo or disabled NIC on the far end.

---

## Step 1.5: Put the admin laptop on the BMC network

### What this step is about (and why it helps)
Because `VLAN 10 (BMC_OOB)` has no DHCP server, the admin laptop (`sre-laptop`, plugged into `sw-core01 Eth1/47`) needs a temporary static IP on `10.10.0.0/24` to talk to `gpu01`'s BMC (`10.10.0.11`). Once the laptop interface is up on `10.10.0.100/24`, we verify both Layer 3 reachability (`ping`) and Layer 4/TLS reachability (`curl -I https://10.10.0.11`) before opening the BMC web console in Step `1.6`.

### How to solve it (every command explained on `sre-laptop`)

#### 1. Check the laptop's interfaces
```bash
ip -br link
```
- **What it does:** Lists all interfaces in brief format. `enp2s0` (wired Ethernet into `Eth1/47`) is `UP`, and `wlp3s0` (Wi-Fi) is `DOWN`.

#### 2. Assign temporary static IP `10.10.0.100/24` and bring the link up
```bash
sudo ip addr add 10.10.0.100/24 dev enp2s0
sudo ip link set enp2s0 up
ip -br addr
```
- **What each command does:**
  - `ip addr add 10.10.0.100/24 dev enp2s0`: assigns a non-persistent IP on `VLAN 10` (clears cleanly on reboot/unplug).
  - `ip link set enp2s0 up`: ensures the wired NIC is administratively up.
  - `ip -br addr`: confirms `enp2s0 UP 10.10.0.100/24`.

#### 3. Test ICMP reachability and HTTPS (`443/tcp`) to `gpu01`'s BMC
```bash
ping -c 3 10.10.0.11
curl --connect-timeout 5 -I https://10.10.0.11
```
- **What each command proves:**
  - `ping -c 3 10.10.0.11`: `0% packet loss` (`~0.39 ms` RTT) proves `sre-laptop`, `sw-core01` (`Eth1/47` & `Eth1/1` in `VLAN 10`), and `gpu01`'s BMC (`10.10.0.11`) are all talking cleanly at Layer 2 and Layer 3.
  - `curl --connect-timeout 5 -I https://10.10.0.11`: fails with `curl: (60) SSL certificate problem: unable to get local issuer certificate`. This is expected right now: TCP `443` connected and the BMC answered over TLS, but `curl` rightly refused the untrusted factory self-signed certificate (replaced with a lab-CA-signed cert in Step `1.8`).

### Observed Key Outputs (`sre-laptop`)

```text
$ ip -br addr
lo              UNKNOWN       127.0.0.1/8 ::1/128
enp2s0          UP            10.10.0.100/24
wlp3s0          DOWN

$ ping -c 3 10.10.0.11
3 packets transmitted, 3 received, 0% packet loss, rtt avg 0.394 ms

$ curl --connect-timeout 5 -I https://10.10.0.11
curl: (60) SSL certificate problem: unable to get local issuer certificate
```

### Quick Takeaways
- **`curl: (60)` proves the network path and HTTPS port work:** you got past DNS, routing, ARP, and TCP `443` handshake; only certificate trust failed because the BMC still uses its factory self-signed cert.
- **Never normalize `-k` / `--insecure` in scripts:** treat `curl (60)` as a temporary state until Step `1.8` installs a CA-signed certificate with `SAN IP:10.10.0.11`.
- **Keep Wi-Fi (`wlp3s0`) off while plugged into OOB `VLAN 10`:** avoids accidentally bridging or routing between an office/Internet network and the management plane.

---

## Step 1.6: First BMC login, change credentials

### What this step is about (and why it helps)
Whoever controls a server's BMC controls the entire physical machine: power cycling, BIOS/firmware flashing, virtual console screen, and mounting remote ISO boot media. Because every new server ships with a factory password printed on a physical pull-out tag, leaving it unchanged is a major security hole.

In this step we:
1. **Verify the bootstrap TLS fingerprint** before typing any credentials.
2. **Rotate the factory `root` password** to a unique random secret stored in the vault (`vault:bmc/gpu01/root`).
3. **Create a dedicated automation account (`svc-maas`)** with the **`Operator`** role so MAAS can power-cycle and PXE-boot servers via Redfish without getting full `Administrator` rights.

### Config saved in this step
- [`configs/bmc-accounts.yaml`](configs/bmc-accounts.yaml) (sanitized BMC host metadata, bootstrap cert fingerprint, user roles, and Vault paths; plaintext passwords are never committed to Git)

### Step-by-Step Walkthrough (`https://10.10.0.11/`)

#### 1. Verify the bootstrap TLS certificate warning before continuing
- Opening `https://10.10.0.11/` shows `NET::ERR_CERT_COMMON_NAME_INVALID`:
  - `Subject`: `CN=gpu01-bmc.oob.lab.internal`
  - `Issuer`: `CN=lab-internal-ca`
  - `Subject Alt Name`: `DNS:gpu01-bmc.oob.lab.internal`
  - `SHA-256`: `A4:1C:7E:D9:52:08:B6:3F:E1:95:4A:C7:20:6D:F8:13:9B:54:E2:0A:71:CD:36:88:5F:B3:17:EA:4C:90:D5:62`
- **Why it warned us:** We connected by IP address (`10.10.0.11`), and the certificate's Subject Alternative Name (`SAN`) only lists the DNS name (`DNS:gpu01-bmc.oob.lab.internal`), not `IP:10.10.0.11` (fixed in Step `1.8`).
- **Why we compare the SHA-256 fingerprint first:** Checking the fingerprint against the physical server console (`System Setup -> BMC Settings -> System Summary`) confirms we are really talking to `gpu01`'s BMC and not a rogue device on VLAN 10.

#### 2. Log in as `root` and replace the factory password immediately
- Logged in with `root` + factory label password.
- BMC forced an immediate password rotation (`USR0034: Password changed for user root. Stored at vault:bmc/gpu01/root.`).
- **Why each BMC gets its own vault password:** If one password ever leaks, it does not compromise the other five servers. Real passwords stay in a vault (or gitignored `.env`), never inside Git repositories.

#### 3. Create the least-privilege MAAS service account (`svc-maas`)
- Navigated to **`BMC Settings -> Users -> Local Users`**.
- Created user **`svc-maas`** with role **`Operator`** and state **`Enabled`** (secret stored at `vault:bmc/gpu01/svc-maas`).

### Local BMC Users (`gpu01`)

| ID | User name | Role | State | Vault Path | Why It Exists |
| :---: | --- | --- | :---: | --- | --- |
| `2` | `root` | `Administrator` | `Enabled` | `vault:bmc/gpu01/root` | Emergency human OOB admin, firmware updates, user & certificate management |
| `3` | `svc-maas` | `Operator` | `Enabled` | `vault:bmc/gpu01/svc-maas` | Automated Redfish power & boot-order control for MAAS (cannot edit users or certs) |

### Initial Hardware & Firmware Baseline Observed on Dashboard

<p align="center">
  <img src="assets/step-1.6-bmc-dashboard.jpg" alt="gpu01 BMC dashboard showing healthy hardware sensors, RS-4200 G2, IP 10.10.0.11, firmware 7.00.00.172 (not the approved version), and root password rotated into vault" width="820" />
  <br />
  <sub><em>Step 1.6 BMC dashboard: hardware health checks green, root password stored at vault:bmc/gpu01/root, and firmware 7.00.00.172 flagged for update in Step 1.7.</em></sub>
</p>
- **Model / Service Tag:** `RS-4200 G2` / `J7K2QX3`
- **Health:** System, Storage, Power, Accelerators, Memory, Cooling all `Healthy`
- **Operating System:** Not installed (blank disks)
- **BIOS Version:** `2.4.4`
- **BMC Firmware Version:** `7.00.00.172` (**flagged as not the approved version**, addressed in Step `1.7`)

### Quick Takeaways
- **Separate humans from automation:** never hand `root` credentials to MAAS or scripts. Use `svc-maas` (`Operator`) so automation only has the permissions it needs and BMC logs show exactly who triggered every power event.
- **Never commit real passwords to Git:** commit only the account schema and vault paths (`configs/bmc-accounts.yaml`) so your repo stays safe to share or make public later.
- **Learn the task, not the vendor menu name:** real BMCs (Dell iDRAC, HPE iLO, Supermicro, Lenovo XCC) place Users, Services, and Certificates under different menu layouts, but the security steps are always identical.

---

## Step 1.7: Close unused services, NTP, logs, firmware

### What this step is about (and why it helps)
Every unnecessary protocol left open on a BMC expands the attack surface on `VLAN 10`. Out of the box, BMCs often ship with legacy protocols enabled (like IPMI over LAN and default SNMP `public`), no time sync, local-only logs, and older factory firmware. Hardening `gpu01` establishes the exact baseline we will apply to every other server in Step `1.9`.

### Config saved in this step
- [`configs/bmc-hardening.yaml`](configs/bmc-hardening.yaml) (approved services, NTP/DNS/syslog endpoints, firmware baseline, and KVM rescue check)

### Hardening Actions Completed (`https://10.10.0.11/`)

| Setting | Before (Factory) | After (Approved Baseline) | Why It Matters |
| --- | --- | --- | --- |
| IPMI over LAN | `Enabled` | `Disabled` | Legacy UDP protocol with weak auth; replaced by Redfish over HTTPS |
| SNMP community | `public` | Empty (v1/v2c off) | Default cleartext community string leaks hardware/system info |
| Web server | `HTTPS 443, TLS 1.2+` | `HTTPS 443, TLS 1.2+` | Encrypted management plane only |
| NTP server | Not set | `10.20.0.123` | Keeps BMC logs and TLS certificate validity windows accurate |
| DNS server | Not set | `10.20.0.53` | Allows BMC to resolve internal infrastructure names |
| Remote syslog | Not set | `10.20.0.60` | Ships hardware/audit logs off-box so alerts survive a failed node |
| BMC firmware | `7.00.00.172` | `7.10.50.00` | Matches approved, tested cluster firmware baseline (BMC reboots cleanly) |
| Virtual Console | Untested | Opened & verified | Confirms remote KVM rescue path works when SSH or the OS is broken |

### Observed Verification on Virtual Console (`Configuration -> Virtual Console`)
- Server POST screen loaded live over the BMC network: `RS-4200 G2` (`J7K2QX3`), `2 x 32-core CPU`, `512 GB DDR5`, `4 x 48 GB GPU (PCIe slot 2, 4, 5, 7)`, `2 x 960 GB M.2 (mirror)`, `8 x 3.84 TB NVMe`.
- Bottom banner confirmed updated firmware: `BMC IP: 10.10.0.11   BMC firmware 7.10.50.00`.

### Quick Takeaways
- **Disable IPMI over LAN & SNMP v1/v2c on every server:** use Redfish (`HTTPS 443`) for automation and telemetry.
- **Standardize firmware across the fleet:** running the same tested BMC firmware (`7.10.50.00`) prevents subtle Redfish/driver bugs across nodes.
- **Test Virtual Console before leaving the datacenter:** if an OS kernel panics or SSH breaks later, Virtual Console over `VLAN 10` is your lifeline.

---

## Step 1.8: HTTPS certificate and Redfish check

### What this step is about (and why it helps)
Every script, MAAS controller, and human admin talks to the BMC over HTTPS (`TCP 443`). A self-signed or mismatched certificate forces people to pass `curl -k` (skip TLS verification), which silently opens the door to man-in-the-middle attacks on the management plane.

In this step we replace `gpu01`'s BMC certificate with a properly issued certificate signed by our internal CA (`lab-internal-ca`) whose **SAN (Subject Alternative Name)** includes both the DNS name and the BMC IP address, then verify the **Redfish API** cleanly using `--cacert` without `-k`.

### Config saved in this step
- [`configs/bmc-tls.yaml`](configs/bmc-tls.yaml) (sanitized certificate subject/SAN metadata, CA bundle path, and Redfish endpoint checks; private keys never leave the BMC and are never committed to Git)

### Practice Fault Diagnosed and Fixed (`Certificate has no SAN for the IP`)

Before replacing the certificate, testing Redfish against `10.10.0.11` failed with two clear errors:

| Command | Error Observed | Root Cause |
| --- | --- | --- |
| `curl --fail --show-error --cacert /etc/pki/bmc-ca.pem https://10.10.0.11/redfish/v1/` | `curl: (60) SSL: no alternative certificate subject name matches target host name '10.10.0.11'` | The CA (`lab-internal-ca`) is trusted, but the cert SAN only lists `DNS:gpu01-bmc.oob.lab.internal`, not `IP:10.10.0.11` |
| `curl --fail --show-error --cacert /etc/pki/bmc-ca.pem https://gpu01-bmc.oob.lab.internal/redfish/v1/` | `curl: (6) Could not resolve host: gpu01-bmc.oob.lab.internal` | Internal DNS (`10.20.0.53`) is not built yet until Phase 2, so the laptop cannot resolve the DNS name either |

**Fix applied on `https://10.10.0.11/` (`BMC Settings -> SSL/TLS Certificate`):**
1. Generated a new **CSR (Certificate Signing Request)** directly on the BMC with:
   - **Common Name (`CN`):** `gpu01-bmc.oob.lab.internal`
   - **Subject Alt Names (`SAN`):** `DNS:gpu01-bmc.oob.lab.internal, IP:10.10.0.11`
   - CSR exported to `~/pki/gpu01-bmc.csr` on `sre-laptop` (the private key stays inside the BMC hardware and never touches the laptop).
2. Sent the CSR to the internal PKI (`CN=lab-internal-ca`) to be signed, then uploaded the signed certificate back to the BMC.
3. Confirmed the browser bar changed from `Not secure` to **`Secure`** (`Status: Trusted through the internal CA`).

### Redfish Verification Commands Explained (`sre-laptop`)

| Command | What It Does | Why We Run It |
| --- | --- | --- |
| `curl --fail --show-error --cacert /etc/pki/bmc-ca.pem https://10.10.0.11/redfish/v1/` | Queries the Redfish service root over HTTPS, verifying the BMC certificate against the internal lab CA (`--fail` exits non-zero on HTTP errors; `--show-error` prints exact TLS/HTTP errors). | Proves full TLS trust (CA chain + `IP:10.10.0.11` SAN match) works cleanly with zero `-k` bypass. |
| `curl -s --cacert /etc/pki/bmc-ca.pem https://10.10.0.11/redfish/v1/ \| jq .` | Silently fetches the Redfish root (`-s`) and formats the JSON payload through `jq .`. | Confirms the BMC exposes valid Redfish JSON (`RedfishVersion`, `ServiceTag`, `ManagerMACAddress`, and sub-service links). |
| `curl --fail --show-error --cacert /etc/pki/bmc-ca.pem https://10.10.0.11/redfish/v1/Systems` | Requests the protected `/Systems` hardware endpoint without sending credentials. | Negative security test: confirms TLS succeeds, while the BMC rejects unauthenticated access with HTTP `401 Unauthorized`. |

### Observed Verification Output (`sre-laptop`)

```text
$ curl -s --cacert /etc/pki/bmc-ca.pem https://10.10.0.11/redfish/v1/ | jq .
{
  "@odata.id": "/redfish/v1",
  "Id": "RootService",
  "Name": "Root Service",
  "Product": "Baseboard Management Controller",
  "RedfishVersion": "1.20.1",
  "Vendor": "Reference Systems",
  "Oem": {
    "RefSys": {
      "ManagerMACAddress": "d0:94:66:a1:10:01",
      "ServiceTag": "J7K2QX3"
    }
  },
  "AccountService": { "@odata.id": "/redfish/v1/AccountService" },
  "Chassis": { "@odata.id": "/redfish/v1/Chassis" },
  "Managers": { "@odata.id": "/redfish/v1/Managers" },
  "SessionService": { "@odata.id": "/redfish/v1/SessionService" },
  "Systems": { "@odata.id": "/redfish/v1/Systems" },
  "UpdateService": { "@odata.id": "/redfish/v1/UpdateService" }
}

$ curl --fail --show-error --cacert /etc/pki/bmc-ca.pem https://10.10.0.11/redfish/v1/Systems
curl: (22) The requested URL returned error: 401
```

### Quick Takeaways
- **Always include both DNS and IP in BMC SANs:** during bare-metal bring-up (or DNS outages), SREs and provisioning tools often connect to BMCs by IP address (`10.10.0.11`), so `IP:<bmc_ip>` in the SAN prevents TLS breakage.
- **Generate the CSR on the BMC:** exporting only the CSR guarantees the private key never leaves the BMC.
- **`curl (22) ... 401` on `/redfish/v1/Systems` is a pass:** getting an HTTP `401` proves TLS verification passed first (no `curl (60)`) and Redfish properly enforces authentication before exposing hardware or power controls.

---

## Step 1.9: The other five servers, as a batch

### What this step is about (and why it helps)
In Steps `1.1` through `1.8`, we brought up `gpu01` by hand as a **canary** to prove every cable, switch port, BMC account, service setting, TLS certificate, and firmware version. Repeating those clicks manually across five more servers (or 500 in a real cluster) is slow and error-prone.

In this step we scale out cleanly in one batch:
1. **Rack & cable** the remaining five servers (`gpu02`, `gpu03`, `gpu04`, `storage01`, `mgmt01`) following `assets.csv`.
2. **Batch-configure switch ports** on `sw-core01` using multi-interface selection (one command per VLAN group instead of repeating the same VLAN command 15 times) plus per-port descriptions.
3. **Automate the full BMC baseline via Redfish** (`scripts/bmc-baseline.sh`), reading IPs and service tags from `assets.csv` and pulling all credentials and PKI signatures from Vault.

### Configs and script saved in this step
- [`configs/sw-core01-batch-ports.cfg`](configs/sw-core01-batch-ports.cfg) (multi-interface VLAN assignments and port descriptions for `Eth1/4` through `Eth1/18`)
- [`scripts/bmc-baseline.sh`](scripts/bmc-baseline.sh) (canary-gated Redfish baseline automation script, validated with `bash -n`)

### Switch Batch Configuration Explained (`sw-core01`)

| Command Group | Ports Configured | VLAN / Purpose | Why We Group Them |
| --- | --- | --- | --- |
| `interface ethernet 1/4, ethernet 1/7, ethernet 1/10, ethernet 1/13, ethernet 1/16` | All 5 remaining BMC ports | `VLAN 10` (`BMC_OOB`), access mode | Puts every BMC into the isolated management VLAN in one step |
| `interface ethernet 1/5, ethernet 1/8, ethernet 1/11, ethernet 1/14, ethernet 1/17` | All 5 remaining PXE ports | `VLAN 40` (`PROVISIONING`), access mode | Readies NIC1 on every server for Phase 2 MAAS PXE boot |
| `interface ethernet 1/6, ethernet 1/9, ethernet 1/12, ethernet 1/15, ethernet 1/18` | All 5 remaining data ports | `VLAN 30` (`DATA_NETWORK`), access mode | Assigns NIC2 ports to the data/application network |
| `interface Ethernet1/4` .. `Ethernet1/18` -> `description <host>-<role>` | All 15 server ports | Self-documenting port labels (`gpu02-bmc` .. `mgmt01-data`) | Makes `show interface status` and troubleshooting instant later |
| `show mac address-table` | Switch forwarding table | Verifies all 6 BMC MAC addresses learned on `VLAN 10` | Confirms Layer 2 reachability for every newly racked server |

### How `bmc-baseline.sh` Works Safely (Command & Design Breakdown)

| Step in `bmc-baseline.sh` | What It Does | Why It Is Designed This Way |
| --- | --- | --- |
| Canary guard (`passed gpu01`) | Refuses to run unless `gpu01` already passes every baseline check (and refuses if `gpu01` is passed in `--nodes`). | Never roll a script out to the fleet before the canary proves the exact target state. |
| Reachability check (`nc -z -w 5 "$ip" 443`) | Checks TCP `443` with a 5-second timeout before making Redfish calls. | Fails fast and records the node cleanly instead of hanging the whole batch. |
| Bootstrap pinning (`--insecure --pinnedpubkey "sha256//..."`) | Uses the factory cert's SHA-256 public key pin from `vault:bmc/<node>/label` during first contact. | Skips only CA verification on the self-signed factory cert while still rejecting any unknown/rogue key. |
| Accounts & hardening (`PATCH`/`POST` Redfish) | Rotates `root` password to `vault:bmc/<node>/root`, creates `svc-maas` (`Operator`), turns off IPMI-over-LAN & SNMP `public`, and sets NTP/DNS/syslog (`10.20.0.123`, `10.20.0.53`, `10.20.0.60`). | Applies the exact Step 1.6 and Step 1.7 security baseline consistently with zero passwords in code or argv. |
| On-BMC CSR + Vault PKI signing | Generates a fresh key pair and CSR on the BMC with `AlternativeNames: [<cn>, <ip>]`, signs it with `lab-internal-ca`, and installs it via `ReplaceCertificate`. | Private keys never leave each BMC, and every cert carries `SAN IP:<bmc_ip>` so `--cacert` works cleanly. |
| Verified firmware update & post-check | Drops `--insecure`, calls `UpdateService.SimpleUpdate` with `--cacert /etc/pki/bmc-ca.pem` (`7.00.00.172 -> 7.10.50.00`), waits for BMC reboot (`~3m48s`), then re-runs `passed "$node"`. | Proves every node came back healthy on approved firmware and trusted HTTPS before counting `ok`. |

### Completed Fleet Baseline (All 6 Servers)

| Server | Rack Slot | Service Tag | BMC IP (`VLAN 10`) | Switch Ports (`BMC / PXE / Data`) | Firmware | TLS SAN | Result |
| --- | --- | --- | --- | --- | --- | --- | :---: |
| `gpu01` (canary) | `R01-U10` | `J7K2QX3` | `10.10.0.11` | `Eth1/1 / Eth1/2 / Eth1/3` | `7.10.50.00` | `DNS + IP:10.10.0.11` | OK |
| `gpu02` | `R01-U12` | `J7K2QX4` | `10.10.0.12` | `Eth1/4 / Eth1/5 / Eth1/6` | `7.10.50.00` | `DNS + IP:10.10.0.12` | OK |
| `gpu03` | `R01-U14` | `J7K3RB1` | `10.10.0.13` | `Eth1/7 / Eth1/8 / Eth1/9` | `7.10.50.00` | `DNS + IP:10.10.0.13` | OK |
| `gpu04` | `R01-U16` | `J7K3RB2` | `10.10.0.14` | `Eth1/10 / Eth1/11 / Eth1/12` | `7.10.50.00` | `DNS + IP:10.10.0.14` | OK |
| `storage01` | `R02-U04` | `F4M9TZ2` | `10.10.0.31` | `Eth1/13 / Eth1/14 / Eth1/15` | `7.10.50.00` | `DNS + IP:10.10.0.31` | OK |
| `mgmt01` | `R02-U06` | `F4M9TZ7` | `10.10.0.41` | `Eth1/16 / Eth1/17 / Eth1/18` | `7.10.50.00` | `DNS + IP:10.10.0.41` | OK |

### Observed Batch Run Output (`sre-laptop`)

```text
$ cd ~/cluster-design && ./bin/bmc-baseline.sh --nodes gpu02,gpu03,gpu04,storage01,mgmt01
[gpu02] 10.10.0.12  redfish reachable, bootstrap fingerprint matches label sheet (J7K2QX4)
[gpu02] root password rotated -> vault:bmc/gpu02/root
[gpu02] account svc-maas (Operator) created
[gpu02] IPMI-over-LAN disabled, SNMP community 'public' removed
[gpu02] NTP 10.20.0.123  DNS 10.20.0.53  syslog 10.20.0.60
[gpu02] CSR signed by lab-internal-ca, certificate installed (SAN IP:10.10.0.12)
[gpu02] firmware 7.00.00.172 -> 7.10.50.00 staged, BMC rebooting ... back after 3m48s
[gpu02] OK
... (same clean progression for gpu03, gpu04, storage01, mgmt01) ...

summary: 5 ok, 0 failed
```

### Quick Takeaways
- **Canary first, automate second:** proving every setting by hand on `gpu01` catches subtle issues (like missing IP SANs) once instead of failing across the entire rack.
- **Pin factory keys instead of blind `-k`:** `--insecure --pinnedpubkey` keeps bootstrap connections cryptographically verified until the internal CA cert is installed.
- **Keep secrets out of scripts and Git:** `bmc-baseline.sh` pulls tokens, public key pins, passwords, and CA signatures straight from Vault and reads hardware mapping from `assets.csv`.

---

## Step 1.10: ACLs between VLANs and a negative test

### What this step is about (and why it helps)
Putting hosts into separate VLANs isolates Layer 2 broadcast traffic, not Layer 3 routing. Because `sw-core01` is a Layer 3 switch with SVIs for every VLAN, it routes freely between `VLAN 30 (DATA_NETWORK)` and `VLAN 10 (BMC_OOB)` by default. Before adding any ACL, a researcher workstation (`ws-research01`, `10.30.0.50`) could open `gpu01`'s BMC web console over HTTPS (`HTTP/1.1 200 OK`).

In this step we:
1. **Prove the exposure first** from `ws-research01` before touching the switch.
2. **Apply ingress ACL `RESEARCH_IN` on `interface Vlan30`** to block researcher access to `10.10.0.0/24` (all BMCs) and direct SSH (`TCP 22`) to `10.20.0.0/24` (OS management), with per-entry hit counters enabled.
3. **Enable DHCP snooping on `VLAN 40 (PROVISIONING)`** and mark only `Eth1/17` (`mgmt01-pxe`) as trusted so no rogue host can serve DHCP replies during PXE boot.
4. **Save the config to `startup-config`** and run negative tests from `ws-research01` plus `show access-lists` to prove the forbidden path is blocked and counted.

### Config saved in this step
- [`configs/sw-core01-acls.cfg`](configs/sw-core01-acls.cfg) (NX-OS-style ACL `RESEARCH_IN`, `Vlan30` ingress attachment, VLAN 40 DHCP snooping with trusted port `Eth1/17`, and `copy running-config startup-config`)

### Switch Commands Explained (`sw-core01`)

| Command | What It Does | Why We Run It |
| --- | --- | --- |
| `ip access-list RESEARCH_IN` + `statistics per-entry` | Creates named IPv4 ACL `RESEARCH_IN` and turns on per-rule packet match counters. | Lets `show access-lists` prove blocked traffic actually hit rule `10` or `20` instead of failing for an unrelated reason. |
| `deny ip 10.30.0.0/24 10.10.0.0/24` | Drops all IP traffic from `VLAN 30` (researchers) to `VLAN 10` (`BMC_OOB`). | Enforces `firewall-matrix.csv`: researchers must never reach BMC HTTPS, Redfish, or ping. |
| `deny tcp 10.30.0.0/24 10.20.0.0/24 eq 22` | Drops direct SSH (`TCP 22`) from `VLAN 30` to `VLAN 20` (`OS_MANAGEMENT`). | Prevents researchers from bypassing login/bastion rules to SSH straight into cluster nodes. |
| `permit ip any any` | Allows all remaining legitimate traffic (such as application/data traffic) at the bottom of the ACL. | ACLs are evaluated top to bottom and end with an implicit deny; placing `permit ip any any` last keeps normal traffic working, while placing it first would silently disable every `deny` rule below it. |
| `interface Vlan30` -> `ip access-group RESEARCH_IN in` | Attaches `RESEARCH_IN` inbound on the `VLAN 30` SVI. | Filters forbidden packets as soon as they enter the Layer 3 router from the researcher subnet. |
| `feature dhcp` + `ip dhcp snooping` + `ip dhcp snooping vlan 40` | Turns on Layer 2 DHCP snooping across the PXE provisioning VLAN. | Blocks DHCP server replies (`DHCPOFFER` / `DHCPACK`) on every untrusted port in `VLAN 40`. |
| `interface Ethernet1/17` -> `ip dhcp snooping trust` | Marks `mgmt01-pxe` (`Eth1/17`) as the only trusted DHCP server port on `VLAN 40`. | Guarantees only MAAS on `mgmt01` can hand out PXE leases when servers boot in Phase 2. |
| `copy running-config startup-config` | Writes the active switch config to non-volatile storage. | Prevents a power outage or switch reload from wiping the ACL and reopening the BMC network. |

### Before vs. After Negative Test (`ws-research01` -> `gpu01` BMC `10.10.0.11`)

| Test (from `mei@ws-research01`, `10.30.0.50`) | Before ACL | After `RESEARCH_IN` on `Vlan30 in` | Expected |
| --- | --- | --- | --- |
| `curl --connect-timeout 5 --cacert /etc/pki/bmc-ca.pem -I https://10.10.0.11` | `HTTP/1.1 200 OK` (BMC reachable) | `curl: (28) Failed to connect to 10.10.0.11 port 443 after 5002 ms: Timeout was reached` | Blocked (PASS) |
| `ping -c 3 10.10.0.11` | Reachable | `From 10.30.0.1 icmp_seq=1..3 Packet filtered` (`100% packet loss`) | Filtered by gateway `10.30.0.1` (PASS) |
| `sw-core01`: `show access-lists` | Not configured | `10 deny ip 10.30.0.0/24 10.10.0.0/24 [match=15]` | Hit counter increments (PASS) |
| `sre-laptop` (`10.10.0.100`, `VLAN 10`) -> BMC `443` | Reachable | Still reachable (same VLAN, unaffected by `Vlan30 in`) | Allowed (PASS) |

### Observed Verification Outputs

#### 1. Switch MAC Table Baseline (`sw-core01`)
```text
sw-core01# show mac address-table
   VLAN     MAC Address      Type      age     Secure NTFY Ports
---------+-----------------+--------+---------+------+----+------------------
* 10       d094.66a1.1001    dynamic   0          F    F  Eth1/1
* 10       d094.66a1.1002    dynamic   0          F    F  Eth1/4
* 10       d094.66a1.1003    dynamic   0          F    F  Eth1/7
* 10       d094.66a1.1004    dynamic   0          F    F  Eth1/10
* 10       d094.66a1.1005    dynamic   0          F    F  Eth1/13
* 10       d094.66a1.1006    dynamic   0          F    F  Eth1/16
* 10       3ce9.f721.6b0e    dynamic   0          F    F  Eth1/47
* 30       b8ce.f65d.0110    dynamic   0          F    F  Eth1/3
* 30       00e0.4c68.1a77    dynamic   0          F    F  Eth1/40
* 40       b496.91c2.01a0    dynamic   0          F    F  Eth1/2
```

#### 2. Researcher Exposure Before ACL vs. Blocked After ACL (`ws-research01`)
```text
# Before ACL: researcher workstation reached gpu01 BMC over HTTPS
mei@ws-research01:~$ curl --connect-timeout 5 --cacert /etc/pki/bmc-ca.pem -I https://10.10.0.11
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=63072000
X-Frame-Options: SAMEORIGIN
X-Content-Type-Options: nosniff
OData-Version: 4.0

# After ACL RESEARCH_IN applied to Vlan30 in:
mei@ws-research01:~$ ping -c 3 10.10.0.11
PING 10.10.0.11 (10.10.0.11) 56(84) bytes of data.
From 10.30.0.1 icmp_seq=1 Packet filtered
From 10.30.0.1 icmp_seq=2 Packet filtered
From 10.30.0.1 icmp_seq=3 Packet filtered
--- 10.10.0.11 ping statistics ---
3 packets transmitted, 0 received, +3 errors, 100% packet loss, time 2045ms

mei@ws-research01:~$ curl --connect-timeout 5 --cacert /etc/pki/bmc-ca.pem -I https://10.10.0.11
curl: (28) Failed to connect to 10.10.0.11 port 443 after 5002 ms: Timeout was reached
```

#### 3. ACL Hit Counter Confirmation (`sw-core01`)
```text
sw-core01# show access-lists
IP access list RESEARCH_IN
        statistics per-entry
        10 deny ip 10.30.0.0/24 10.10.0.0/24 [match=15]
        20 deny tcp 10.30.0.0/24 10.20.0.0/24 eq 22 [match=0]
        30 permit ip any any [match=0]
```

### Quick Takeaways
- **VLANs without ACLs do not enforce security on an L3 switch:** always verify isolation with a negative test from the untrusted subnet itself (`ws-research01`), not just by reading the config.
- **ACL order is critical:** rules match top-down, so a stray `permit ip any any` placed at sequence `5` silently shadows every `deny` rule below it; `statistics per-entry` catches shadowed rules right away (`match=0` on the deny line).
- **Save switch state and lock down PXE DHCP early:** `copy running-config startup-config` persists the policy across reboots, and `ip dhcp snooping` on `VLAN 40` ensures only `mgmt01` (`Eth1/17`) can serve PXE boot leases in Phase 2.

---

## Gate 1: Network / BMC acceptance

### What this gate is about (and why it helps)
A gate is a hard checkpoint before moving into OS installation. Rather than ticking boxes on paper, every condition is evaluated directly against the live state of `sw-core01`, the six BMCs, and the negative tests. Only when all six criteria pass do Network and Security sign off to proceed to Phase 2.

### Acceptance record saved in this step
- [`configs/gate-1-acceptance.yaml`](configs/gate-1-acceptance.yaml) (structured sign-off record mapping all six criteria to owning steps and verified evidence)

### Gate 1 Acceptance Checklist (`6 / 6` Passed)

| # | Criterion | Status | Owning Steps | Verified Live Evidence |
| :---: | --- | :---: | --- | --- |
| `1` | Serial, MAC, rack position and switch port confirmed | PASS | `1.1`, `1.2`, `1.3`, `1.9` | All 6 servers racked per `assets.csv`; `show mac address-table` and `show lldp neighbors` match `Eth1/1` through `Eth1/18`. |
| `2` | BMC has its own credentials, trusted HTTPS/TLS and approved firmware | PASS | `1.6`, `1.7`, `1.8`, `1.9` | Unique `root` + `svc-maas` (`Operator`) in Vault, `lab-internal-ca` certs with `DNS + IP` SANs, approved firmware `7.10.50.00` across all 6 nodes. |
| `3` | BMC reachable only from the approved management network | PASS | `1.5`, `1.10` | `sre-laptop` (`VLAN 10`) passes Redfish over HTTPS `443`; `ws-research01` (`VLAN 30`) blocked by `RESEARCH_IN` (`Packet filtered` + `curl (28)`, `[match=15]`). |
| `4` | PXE VLAN has one valid DHCP source and no conflict | PASS | `1.10` | `ip dhcp snooping vlan 40` active on `sw-core01`, with only `Eth1/17` (`mgmt01-pxe`) marked `ip dhcp snooping trust`. |
| `5` | DNS, NTP, routes and ACLs checked | PASS | `1.2`, `1.7`, `1.9`, `1.10` | Every BMC set to NTP `10.20.0.123`, DNS `10.20.0.53`, syslog `10.20.0.60`; switch ACLs and snooping saved via `copy running-config startup-config`. |
| `6` | Rescue console access works when the OS or network fails | PASS | `1.7` | Virtual Console opened over `VLAN 10` displaying live POST inventory (`2x32-core`, `512 GB DDR5`, `4x48 GB GPU`, `BMC firmware 7.10.50.00`). |

### Sign-Off Result
```text
Gate 1 passed. Signed by the Network Engineer and the Security Officer at 2026-11-10 03:53 UTC.
The servers are still not production.
```

### Quick Takeaways
- **Gates test live state, not memory:** if a check fails, fix it in the owning step and re-verify rather than bypassing the gate.
- **Passing Gate 1 unlocks OS provisioning, not production access:** the hardware and out-of-band management plane are ready for Phase 2 (MAAS/PXE/Ubuntu), while full cluster handover still requires Phases 2 through 6.

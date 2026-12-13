# Phase 0: Foundations & Design

Bench network setup, network-boot fundamentals (PXE/DHCP/TFTP/autoinstall), packet flow tracing, cluster IP/VLAN plan, and asset inventory.

## Step B.1: One cable, one network: addresses first

**Goal:** Put the PXE bench interface (`enp1s0`) on a static `/24` subnet (`192.168.50.10/24`), verify link and routing, and observe how ARP behaves when the peer (`node01`) is powered off.

### Bench Topology
- `pxe.bench.internal` (`enp1s0`): `192.168.50.10/24` (bench DHCP/DNS/TFTP/HTTP/apt proxy)
- `pxe` uplink (`enp2s0`): DHCP via `50-cloud-init.yaml` (`172.16.8.57/24`)
- `node01.bench.internal`: `192.168.50.101` (MAC `02:7b:25:d4:1c:e8`, blank server, powered off)
- `node02.bench.internal`: `192.168.50.102` (reserved, not powered)
- Subnet: `192.168.50.0/24` (usable `192.168.50.1` - `192.168.50.254`, broadcast `192.168.50.255`)

### Config Applied
- [`configs/60-bench.yaml`](configs/60-bench.yaml) installed to `/etc/netplan/60-bench.yaml` with `0600` permissions (Netplan warns if files are world/group-readable).

### Commands (`pxe` bench)

```bash
# 1. Inspect bench kit notes, links, and existing IP addresses
cat bench/README.md
ip -br link
ip -br addr

# 2. Verify subnet math
ipcalc 192.168.50.10/24

# 3. Install and apply static Netplan config on enp1s0
cat bench/netplan/60-bench.yaml
sudo install -m 600 bench/netplan/60-bench.yaml /etc/netplan/60-bench.yaml
sudo netplan apply

# 4. Verify interface state and routing table
ip -br addr show enp1s0
ip route

# 5. Negative test against powered-off node01 and inspect ARP neighbour state
ping -c 2 192.168.50.101
ip neigh show dev enp1s0
```

### Expected Verification
- `ip -br addr show enp1s0` reports `UP` with `192.168.50.10/24`.
- `ip route` shows a direct link-scoped route `192.168.50.0/24 dev enp1s0 proto kernel scope link src 192.168.50.10` (so traffic to `192.168.50.101` goes straight out `enp1s0` without hitting the default gateway).
- `ping -c 2 192.168.50.101` fails with `Destination Host Unreachable` because `node01` is powered off and never replies to ARP Who-Has.
- `ip neigh show dev enp1s0` shows `192.168.50.101 FAILED` (L2 ARP resolution failed before any ICMP echo could even be sent).

### Key Takeaways & Gotchas
- Never plug a bench DHCP network into an office/production LAN: two DHCP servers on the same broadcast domain will break both.
- `Destination Host Unreachable` from your own IP (`From 192.168.50.10`) means ARP failed on the local subnet, whereas silent timeout means the packet left L2 (or was dropped downstream by a firewall/ACL).
- Always set `/etc/netplan/*.yaml` to mode `600` (`sudo install -m 600 ...`).

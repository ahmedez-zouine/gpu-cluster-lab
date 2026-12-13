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

### Observed Output (`pxe` bench)

```text
$ ip -br addr show enp1s0
enp1s0           UP             192.168.50.10/24 fe80::5a47:caff:fe71:2e10/64

$ ip route
default via 172.16.8.1 dev enp2s0 proto dhcp src 172.16.8.57 metric 100
172.16.8.0/24 dev enp2s0 proto kernel scope link src 172.16.8.57 metric 100
172.16.8.1 dev enp2s0 proto dhcp scope link src 172.16.8.57 metric 100
192.168.50.0/24 dev enp1s0 proto kernel scope link src 192.168.50.10

$ ping -c 2 192.168.50.101
From 192.168.50.10 icmp_seq=1 Destination Host Unreachable
From 192.168.50.10 icmp_seq=2 Destination Host Unreachable
2 packets transmitted, 0 received, +2 errors, 100% packet loss
```

- `ip route` confirms `192.168.50.0/24` is directly reachable on `enp1s0` (`scope link`), while default internet/office traffic stays on `enp2s0` (`172.16.8.1`).
- `ping` fails from `192.168.50.10` (`Destination Host Unreachable`): negative test passed because `node01` is powered off and cannot answer ARP.
- Next check (`ip neigh show dev enp1s0`): confirms `192.168.50.101 FAILED` in the local ARP cache.

### Key Takeaways & Gotchas
- Never plug a bench DHCP network into an office/production LAN: two DHCP servers on the same broadcast domain will break both.
- `Destination Host Unreachable` from your own IP (`From 192.168.50.10`) means ARP failed on the local subnet, whereas silent timeout means the packet left L2 (or was dropped downstream by a firewall/ACL).
- Always set `/etc/netplan/*.yaml` to mode `600` (`sudo install -m 600 ...`).

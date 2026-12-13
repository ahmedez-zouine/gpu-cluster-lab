# Phase 0: Foundations & Design

This phase covers the basics of how a bare-metal server talks on a network and boots with no operating system installed yet. Before building the full GPU cluster, we practice on a small isolated bench with one PXE box, one switch, and one blank server.

---

## Step B.1: One cable, one network: addresses first

### What this step is about (and why it helps)
Before a blank server (`node01`) can boot from the network, two machines plugged into the same switch need to be able to talk. For that to work, three things must be true:
1. A physical link (cable plugged into the switch).
2. Both sides use IP addresses in the same subnet.
3. Nothing in between blocks the traffic.

In this step, we give the bench interface (`enp1s0`) on `pxe` its static IP address (`192.168.50.10/24`) and check what "no answer" looks like when `node01` is powered off. Knowing what a clean failure looks like makes debugging real cluster faults much easier later.

### Machines on the bench

| Machine | Interface / MAC | Planned IP | Role |
| --- | --- | --- | --- |
| `pxe.bench.internal` | `enp1s0` (bench switch) | `192.168.50.10/24` | Serves DHCP, DNS, TFTP, HTTP, apt proxy |
| `pxe` uplink | `enp2s0` (office LAN) | `172.16.8.57/24` (DHCP) | Normal uplink, left untouched |
| `node01.bench.internal` | `NIC1` (`02:7b:25:d4:1c:e8`) | `192.168.50.101` | Blank server under test (powered off for now) |
| `node02.bench.internal` | Reserved | `192.168.50.102` | Reserved for later, not powered |

### How to solve it (every command explained)

#### 1. Read the bench notes
```bash
cat bench/README.md
```
- **What it does:** Prints the README file from the bench folder.
- **Why we run it:** Always read the IP plan and warnings before touching network settings. Here it tells us the planned IPs and warns never to plug this bench switch into the office network (two DHCP servers on one network break both).

#### 2. Check the physical network cards (Layer 2 / links)
```bash
ip -br link
```
- **What it does:** Lists every network interface in brief (`-br`) format, showing whether each cable/interface is `UP` or `DOWN` and its MAC address.
- **Why we run it:** Shows that `enp2s0` (office uplink) is `UP`, while `enp1s0` (bench port) is `DOWN` because it has no config yet.

#### 3. Check current IP addresses (Layer 3)
```bash
ip -br addr
```
- **What it does:** Shows which IP addresses are currently assigned to each interface.
- **Why we run it:** Confirms `enp2s0` has `172.16.8.57/24` via DHCP and `enp1s0` has no IP address yet.

#### 4. Check the subnet math
```bash
ipcalc 192.168.50.10/24
```
- **What it does:** Breaks down the CIDR address `192.168.50.10/24` into network, netmask, usable host range, and broadcast address.
- **Why we run it:** Confirms the usable IP range is `192.168.50.1` to `192.168.50.254` (254 hosts), network is `192.168.50.0/24`, and broadcast is `192.168.50.255`. Both `pxe` (`.10`) and `node01` (`.101`) sit inside this same subnet.

#### 5. Read the Netplan config file before installing it
```bash
cat bench/netplan/60-bench.yaml
```
- **What it does:** Displays the static IP config we are about to apply (saved in [`configs/60-bench.yaml`](configs/60-bench.yaml)).
- **Why we run it:** Always inspect a config file before copying it into `/etc/`. It only touches `enp1s0` (`192.168.50.10/24`, DNS `192.168.50.10`, search domain `bench.internal`), leaving `enp2s0` alone so we do not lose our SSH/office connection.

#### 6. Copy the Netplan file into `/etc/netplan/` with safe permissions
```bash
sudo install -m 600 bench/netplan/60-bench.yaml /etc/netplan/60-bench.yaml
```
- **What it does:** Copies `60-bench.yaml` into `/etc/netplan/` and sets its permissions to `600` (readable and writable only by `root`).
- **Why we run it:** Ubuntu Netplan expects files in `/etc/netplan/` to be private (`600`) and prints permission warnings if other users can read them. Using `install -m 600` copies the file and sets permissions in one step.

#### 7. Apply the new network configuration
```bash
sudo netplan apply
```
- **What it does:** Reads all files in `/etc/netplan/` and applies the settings to the live Linux network stack.
- **Why we run it:** Brings `enp1s0` up with static IP `192.168.50.10/24` without needing a reboot.

#### 8. Verify `enp1s0` came up with the right IP
```bash
ip -br addr show enp1s0
```
- **What it does:** Shows the status and IP address of `enp1s0` only.
- **Why we run it:** Proves Netplan worked: `enp1s0` now changes from `DOWN` to `UP` with `192.168.50.10/24`.

#### 9. Check the routing table
```bash
ip route
```
- **What it does:** Prints the Linux kernel routing table, showing where packets are sent for every destination network.
- **Why we run it:** Confirms two key things:
  - `192.168.50.0/24 dev enp1s0 proto kernel scope link src 192.168.50.10` -> packets for `node01` (`192.168.50.101`) go directly out `enp1s0` on the local cable.
  - `default via 172.16.8.1 dev enp2s0` -> everything else still goes out the office uplink.

#### 10. Test pinging `node01` while it is powered off (negative test)
```bash
ping -c 2 192.168.50.101
```
- **What it does:** Sends 2 (`-c 2`) ICMP echo packets to `192.168.50.101`.
- **Why we run it:** Before sending an IP packet on a local LAN, Linux sends an ARP broadcast asking "who has `192.168.50.101`?". Because `node01` is powered off, nobody replies, so `pxe` itself reports `From 192.168.50.10 ... Destination Host Unreachable`. That proves our side is trying on the right interface and teaches us what an unanswered host looks like.

#### 11. Check the ARP / neighbour table on `enp1s0`
```bash
ip neigh show dev enp1s0
```
- **What it does:** Shows the IP-to-MAC address lookup table (ARP cache) learned on `enp1s0`.
- **Why we run it:** Confirms `192.168.50.101 FAILED`. Linux tried ARP resolution on `enp1s0` and got no MAC address back. Later, once `node01` boots and gets an IP, this entry will change from `FAILED` to `REACHABLE` with `node01`'s MAC address (`02:7b:25:d4:1c:e8`).

---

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

$ ip neigh show dev enp1s0
192.168.50.101  FAILED
```

### Quick Takeaways
- Always check **link -> IP -> route -> neighbour (ARP)** in that exact order when debugging network issues on a real cluster.
- `Destination Host Unreachable` coming from **your own IP** means ARP failed (the other host is off, unplugged, or on the wrong VLAN).
- Keep `/etc/netplan/*.yaml` files at mode `600` (`install -m 600`).
- Never connect a lab/bench DHCP interface to a live office or datacenter network.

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

---

## Step B.2: First power-on: a server with nothing to boot

### What this step is about (and why it helps)
A brand-new bare-metal server arrives with empty disks. When you power it on:
1. The firmware runs **POST** (Power-On Self-Test) to check CPU, RAM, and devices.
2. It walks down the boot order: disks first (nothing bootable), then the network card (**PXE**, Preboot Execution Environment).
3. The network card broadcasts a **DHCP Discover** packet asking the whole bench network for an IP address and a boot file.

Because we have not installed a DHCP server on `pxe` yet, nobody replies and `node01` stops with **`PXE-E16: No valid offer received`**. Learning how to prove the request is actually reaching our `pxe` box (with `tcpdump`) and checking whether a server is listening (with `ss`) separates physical/cable problems from service problems in seconds.

### How to solve it (every command explained)

#### 1. Power on `node01` and watch the monitor
- On the Boot bench screen, power on `node01` and watch POST -> `Checking Media Presence` -> `Media Present` -> `Start PXE over IPv4` -> `PXE-E16: No valid offer received`.
- **Why this matters:** `Media Present` proves the cable and switch port have a physical link. If you unplug the cable and power-cycle, the firmware stops earlier with no media detected instead of sending DHCP packets.

#### 2. Capture the DHCP requests arriving on `enp1s0`
```bash
sudo tcpdump -ni enp1s0 -c 4 port 67 or port 68
```
- **What each flag means:**
  - `sudo`: capturing raw packets from a network card requires root privileges.
  - `-n`: show raw IP addresses and port numbers instead of trying slow DNS lookups.
  - `-i enp1s0`: listen only on the bench network interface (`enp1s0`).
  - `-c 4`: stop automatically after capturing 4 packets.
  - `port 67 or port 68`: filter to DHCP traffic only (DHCP servers listen on UDP `67`, DHCP clients send from UDP `68`).
- **Why we run it:** Proves `node01`'s packets are physically reaching `pxe` across the cable and switch. You see `0.0.0.0.68 > 255.255.255.255.67` from `node01`'s exact MAC address (`02:7b:25:d4:1c:e8`) every ~4 seconds. It sends from `0.0.0.0` (no IP yet) to `255.255.255.255` (broadcast to everyone on the subnet).

#### 3. Check which UDP services are actually listening on `pxe`
```bash
sudo ss -ulnp
```
- **What each flag means:**
  - `ss`: Socket Statistics (modern replacement for `netstat`).
  - `-u`: show UDP sockets (DHCP and TFTP both use UDP).
  - `-l`: show only listening sockets.
  - `-n`: show numeric ports (`53`, `68`) instead of service names.
  - `-p`: show the process name and PID owning each socket (needs `sudo`).
- **Why we run it:** Confirms why nobody answered `node01`. Nothing is listening on UDP port `67` (DHCP server). We only see `systemd-resolve` on loopback port `53` (local DNS stub) and `systemd-network` on `enp2s0:68` (the DHCP client for the office uplink).

### Observed Output (`pxe` bench)

```text
$ sudo tcpdump -ni enp1s0 -c 4 port 67 or port 68
listening on enp1s0, link-type EN10MB (Ethernet), snapshot length 262144 bytes
02:03:15.118204 IP 0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 02:7b:25:d4:1c:e8, length 347
02:03:19.222933 IP 0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 02:7b:25:d4:1c:e8, length 347
02:03:23.327662 IP 0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 02:7b:25:d4:1c:e8, length 347
02:03:27.432391 IP 0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 02:7b:25:d4:1c:e8, length 347
4 packets captured

$ sudo ss -ulnp
State  Recv-Q Send-Q Local Address:Port    Peer Address:Port Process
UNCONN 0      0      127.0.0.54:53         0.0.0.0:*         users:(("systemd-resolve",pid=612,fd=16))
UNCONN 0      0      127.0.0.53%lo:53      0.0.0.0:*         users:(("systemd-resolve",pid=612,fd=14))
UNCONN 0      0      172.16.8.57%enp2s0:68 0.0.0.0:*         users:(("systemd-network",pid=588,fd=22))
```

### Quick Takeaways
- **`PXE-E16: No valid offer received`** means the cable and NIC work (`Media Present`), the server sent DHCP Discover packets, and no DHCP server answered.
- **`tcpdump` proves the wire works** (packets are arriving from MAC `02:7b:25:d4:1c:e8`); **`ss -ulnp` proves the service is missing** (nothing bound to UDP `:67`).
- Notice `systemd-resolve` is bound to `127.0.0.53:53` and `127.0.0.54:53`, NOT `192.168.50.10:53`, so `dnsmasq` will be able to bind cleanly to `enp1s0` (`192.168.50.10`) in Step B.3 without a port conflict.

---

## Step B.3: Answer the server: DHCP, TFTP, a boot loader

### What this step is about (and why it helps)
In Step B.2, `node01` shouted `DHCP Discover` on the wire and nobody answered. Now we install **`dnsmasq`** on `pxe` to answer three things at once:
1. **DHCP (`67/udp`):** gives `node01` its fixed IP (`192.168.50.101`) and tells it which boot file to fetch (`bootx64.efi`).
2. **DNS (`53/udp`):** resolves local names like `pxe.bench.internal` and `node01.bench.internal`.
3. **TFTP (`69/udp`):** serves the small early boot files (`bootx64.efi` -> `grubx64.efi` -> `grub/grub.cfg` -> Linux kernel `/linux` + `/initrd`).

By the end of this step, `node01` gets an IP, passes UEFI Secure Boot, downloads GRUB and the Linux kernel, boots into `initramfs`, and stops at **`HTTP GET /ubuntu-24.04.3-live-server-amd64.iso: Connection refused`** (stage 9 of 12) because we have not started the web server yet (that is Step B.4).

### Configs saved in this step
- [`configs/10-dhcp.conf`](configs/10-dhcp.conf) -> `/etc/dnsmasq.d/10-dhcp.conf` (bench-only DHCP + DNS)
- [`configs/20-pxe.conf`](configs/20-pxe.conf) -> `/etc/dnsmasq.d/20-pxe.conf` (PXE boot filename + TFTP server)
- [`configs/grub.cfg`](configs/grub.cfg) -> `/srv/tftp/grub/grub.cfg` (GRUB boot menu pointing to HTTP ISO + autoinstall)

### How to solve it (every command explained)

#### 1. Install `dnsmasq` and see why it fails right away
```bash
sudo apt install -y dnsmasq
systemctl status dnsmasq --no-pager
```
- **What it does:** Installs `dnsmasq` (`-y` answers yes automatically), then checks why its automatic start failed (`--no-pager` prints output directly without opening `less`).
- **Why it failed at first:** By default, `dnsmasq` tries to bind DNS port `53` on all interfaces (`0.0.0.0:53`), which collides with Ubuntu's built-in `systemd-resolved` (`127.0.0.53:53`):
  `failed to create listening socket for port 53: Address already in use`.

#### 2. Configure DHCP + DNS for `enp1s0` only (fixes the port 53 conflict)
```bash
cat bench/dnsmasq/10-dhcp.conf
sudo install -m 644 bench/dnsmasq/10-dhcp.conf /etc/dnsmasq.d/10-dhcp.conf
dnsmasq --test
sudo systemctl restart dnsmasq
```
- **What each line in `10-dhcp.conf` does:**
  - `interface=enp1s0`: only answer on the bench switch, never on the office LAN (`enp2s0`).
  - `bind-interfaces`: forces `dnsmasq` to bind specifically to `192.168.50.10:53` and `127.0.0.1:53` instead of wildcard `0.0.0.0:53`, so it no longer clashes with `systemd-resolved` (`127.0.0.53:53`).
  - `dhcp-range=192.168.50.150,192.168.50.199,12h`: dynamic pool for unknown machines.
  - `dhcp-host=02:7b:25:d4:1c:e8,node01,192.168.50.101`: pins `node01`'s MAC to fixed IP `.101` and registers `node01.bench.internal` in DNS once leased.
  - `dhcp-option=option:router`: empty on purpose, because the bench has no router/gateway.
- **Why `dnsmasq --test` matters:** Always test config syntax before restarting a network service (`dnsmasq: syntax check OK.`).

#### 3. Verify `dnsmasq` sockets and watch the first DHCP offers
```bash
sudo ss -ulnp
journalctl -u dnsmasq -n 8 --no-pager
```
- **What it does:** `ss -ulnp` confirms `dnsmasq` is now bound to `192.168.50.10:53`, `127.0.0.1:53`, and `0.0.0.0%enp1s0:67`. `journalctl -u dnsmasq -n 8` shows the last 8 log lines of `dnsmasq`.
- **What you see at this moment:** `DHCPDISCOVER` followed by `DHCPOFFER 192.168.50.101`, repeating! Why does `node01` NOT accept the offer yet? Because `10-dhcp.conf` gave it an IP, but no PXE boot filename yet (`option 67`), so PXE firmware keeps asking!

#### 4. Enable PXE boot file + TFTP server and check the log again
```bash
cat bench/dnsmasq/20-pxe.conf
sudo install -m 644 bench/dnsmasq/20-pxe.conf /etc/dnsmasq.d/20-pxe.conf
sudo mkdir -p /srv/tftp
sudo systemctl restart dnsmasq
journalctl -u dnsmasq -n 5 --no-pager
```
- **What it does:** Adds `dhcp-boot=bootx64.efi`, enables `dnsmasq`'s built-in TFTP server pointing to `/srv/tftp`, creates `/srv/tftp`, and restarts `dnsmasq`.
- **Why `bootx64.efi`?** On UEFI servers with Secure Boot enabled, `bootx64.efi` is Ubuntu's signed **shim** loader (signed by Microsoft UEFI CA), which then verifies and chains to `grubx64.efi` (signed by Canonical).
- **What you see in the log:** Now `node01` completes the full 4-step DHCP handshake (**DORA**: `DISCOVER -> OFFER -> REQUEST -> ACK`), takes `192.168.50.101`, and immediately asks TFTP for `bootx64.efi` -> `file /srv/tftp/bootx64.efi not found` (because `/srv/tftp` is still empty).

#### 5. Inspect and unpack the Ubuntu netboot files into `/srv/tftp`
```bash
tar -tzf iso/ubuntu-24.04.3-netboot-amd64.tar.gz
sudo tar -xzf iso/ubuntu-24.04.3-netboot-amd64.tar.gz -C /srv/tftp --strip-components=2
ls -l /srv/tftp
```
- **What each `tar` flag means:**
  - `-t`: list archive contents first without extracting (safe habit).
  - `-x`: extract archive contents.
  - `-z`: decompress gzip (`.tar.gz`).
  - `-f`: archive filename.
  - `-C /srv/tftp`: change into `/srv/tftp` before extracting.
  - `--strip-components=2`: removes the leading `./amd64/` prefix from every path inside the archive so `./amd64/bootx64.efi` lands directly at `/srv/tftp/bootx64.efi`.
- **What lands in `/srv/tftp`:** `bootx64.efi` (UEFI shim), `grubx64.efi` (GRUB), `grub/grub.cfg`, `linux` (14.9 MB kernel), and `initrd` (75 MB initial RAM disk).

#### 6. Install our bench GRUB menu (`grub.cfg`)
```bash
cat bench/grub.cfg
sudo install -m 644 bench/grub.cfg /srv/tftp/grub/grub.cfg
```
- **What it does:** Replaces the default GRUB config with our unattended install menu entry.
- **What the kernel boot line inside `grub.cfg` tells Ubuntu:**
  - `linux /linux`: load the Linux kernel over TFTP.
  - `ip=dhcp`: once Linux starts inside `initramfs`, ask DHCP for an IP again.
  - `iso-url=http://192.168.50.10/ubuntu-24.04.3-live-server-amd64.iso`: download the full ~2 GB installer ISO over fast HTTP (not slow TFTP!).
  - `autoinstall "ds=nocloud-net;s=http://192.168.50.10/autoinstall/"`: run unattended installation using answers fetched from HTTP `/autoinstall/`.
  - `initrd /initrd`: load the initial RAM disk.

### Observed Boot Chain (`node01` monitor & `pxe` logs)
When `node01` power-cycles now, every step up to HTTP succeeds:
1. **Firmware DHCP (DORA):** `node01` gets `192.168.50.101`, DNS `192.168.50.10`, domain `bench.internal`, boot file `bootx64.efi`.
2. **TFTP transfers (`69/udp`):** `bootx64.efi` (966 KB) -> `grubx64.efi` (2.3 MB) -> `grub/grub.cfg` -> `/linux` (14.9 MB) -> `/initrd` (75 MB).
   - Notice in the log GRUB first checks host-specific configs (`grub.cfg-01-02-7b-25-d4-1c-e8` by MAC, then `grub.cfg-C0A83265` by hex IP of `192.168.50.101`) before falling back to generic `grub/grub.cfg`.
3. **Linux kernel boots with Secure Boot enabled:** loads Microsoft + Canonical UEFI certificates, brings up 24 Xeon CPUs, sees NIC `eno8303` (`1000 Mbps full duplex`) and two 480 GB SATA SSDs (`sda`, `sdb`).
4. **Second DHCP handshake inside `initramfs`:** firmware is gone now, so Linux asks DHCP again and gets `192.168.50.101`.
5. **Stops at HTTP (`stage 9 of 12`):**
   ```text
   Connecting to 192.168.50.10 (192.168.50.10:80)
   wget: can't connect to remote host (192.168.50.10): Connection refused
   (initramfs) Unable to find a live file system on the network
   ```
   DNS now resolves both `pxe.bench.internal` (`192.168.50.10`) and `node01.bench.internal` (`192.168.50.101`).

### Quick Takeaways
- **`bind-interfaces` + `interface=enp1s0`** is the standard Ubuntu fix so `dnsmasq` does not clash with `systemd-resolved` on port `53` and never leaks DHCP onto the wrong LAN.
- **Why PXE uses two protocols:** TFTP (`69/udp`) is tiny and simple enough for motherboard firmware to fetch the small loader/kernel; HTTP (`80/tcp`) is fast and reliable for the multi-gigabyte OS ISO.
- **Two DHCP leases per PXE boot are normal:** one for the motherboard PXE firmware, and a second one after the Linux kernel takes over the NIC inside `initramfs`.
- **`Connection refused` on port 80** means networking, routing, DHCP, TFTP, and kernel boot all worked cleanly. We just need an HTTP server (`nginx`) next in Step B.4.

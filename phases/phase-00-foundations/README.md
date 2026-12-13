# Phase 0: Foundations & Design

This phase covers the basics of how a bare-metal server talks on a network and boots with no operating system installed yet. Before building the full GPU cluster, we practice on a small isolated bench with one PXE box, one switch, and one blank server.

<p align="center">
  <img src="assets/step-b5-bench-running.jpg" alt="Boot bench running: pxe with DHCP, DNS, TFTP, HTTP, and APT proxy serving node01 running Ubuntu 24.04.3 logged in on tty1" width="820" />
  <br />
  <sub><em>Completed PXE bench: pxe (192.168.50.10) running DHCP, DNS, TFTP, HTTP, and APT proxy, with node01 (192.168.50.101) installed and logged in on tty1.</em></sub>
</p>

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

---

## Step B.4: Install with no hands, then give it a name

### What this step is about (and why it helps)
In Step B.3, `node01` booted the Linux installer kernel and stopped because nothing was serving HTTP on `192.168.50.10:80`. In this step we finish the whole unattended installation:
1. Install **`nginx`** (web server on port `80`) to serve the 3.2 GB Ubuntu Server ISO quickly over HTTP, plus **`apt-cacher-ng`** (APT package proxy on port `3142`) so servers do not re-download the same packages over and over.
2. Publish the **`autoinstall`** answer files (`user-data` and `meta-data`) so Ubuntu installs itself with zero keyboard input (locale, disk layout, SSH server, authorized SSH key, auto-reboot).
3. Watch `node01` finish installing, reboot from its own local disk (`sda`), take its fixed DHCP lease (`192.168.50.101`), appear in DNS as `node01.bench.internal`, and accept SSH login.

### Configs saved in this step
- [`configs/autoinstall/user-data`](configs/autoinstall/user-data) -> `/var/www/html/autoinstall/user-data` (unattended Ubuntu installer answers)
- [`configs/autoinstall/meta-data`](configs/autoinstall/meta-data) -> `/var/www/html/autoinstall/meta-data` (empty file, required by `nocloud-net`)

### How to solve it (every command explained)

#### 1. Install `nginx` and `apt-cacher-ng`, and publish the Ubuntu ISO
```bash
sudo apt install -y nginx apt-cacher-ng
sudo install -m 644 iso/ubuntu-24.04.3-live-server-amd64.iso /var/www/html/
```
- **What it does:** Installs the HTTP server (`nginx`, listens on TCP `80`) and APT caching proxy (`apt-cacher-ng`, listens on TCP `3142`), then copies the 3.2 GB ISO into `/var/www/html/` (nginx's default web root) with readable permissions (`644`).
- **Why we run it:** TFTP is far too slow for a 3.2 GB ISO, so Ubuntu's netboot kernel pulls the ISO over HTTP instead. If you power-cycle right now without `autoinstall` files, the installer downloads the ISO and stops waiting for a human to click through prompts.

#### 2. Read and publish the `autoinstall` answer files
```bash
cat bench/autoinstall/user-data
sudo install -D -m 644 bench/autoinstall/user-data /var/www/html/autoinstall/user-data
sudo install -D -m 644 bench/autoinstall/meta-data /var/www/html/autoinstall/meta-data
```
- **What `-D` does in `install -D`:** Automatically creates any missing parent folders (`/var/www/html/autoinstall/`) before copying the file.
- **What `user-data` configures automatically:**
  - `hostname: node01` and local user `ubuntu` (with SHA-512 hashed password for emergency console login only).
  - `ssh.install-server: true` and `allow-pw: false`: installs OpenSSH server, disables SSH password login, and trusts `sre@pxe`'s ED25519 public key.
  - `storage.layout.name: direct`: formats and installs directly onto the local disk (`sda`).
  - `apt.fallback: offline-install`: allows installation to succeed without Internet access on the bench network.
  - `shutdown: reboot`: reboots automatically when installation finishes.
- **Why `meta-data` must exist (even though it is empty):** Cloud-init's `nocloud-net` datasource checks for `/autoinstall/meta-data` first. If nginx returns `404` for `meta-data`, cloud-init skips unattended mode and falls back to the manual interactive installer.

#### 3. Test both HTTP URLs before rebooting `node01`
```bash
curl -I http://192.168.50.10/ubuntu-24.04.3-live-server-amd64.iso
curl -s http://192.168.50.10/autoinstall/user-data | head -4
```
- **What each flag does:**
  - `curl -I`: sends an HTTP `HEAD` request (headers only, does not download all 3.2 GB!). Confirms `HTTP/1.1 200 OK` and `Content-Length: 3213064192`.
  - `curl -s ... | head -4`: silently (`-s`) fetches `user-data` and prints just the first 4 lines to prove it starts with `#cloud-config` and `autoinstall:`.
- **Why we run it:** Always verify HTTP endpoints with `curl` before rebooting bare-metal hardware so you catch typos or permission errors immediately.

#### 4. Power-cycle `node01` and check the nginx web log
```bash
sudo tail -n 5 /var/log/nginx/access.log
```
- **What it does:** Shows the last 5 HTTP requests served by `nginx`.
- **What the log proves:**
  - `GET /ubuntu-24.04.3-live-server-amd64.iso` -> `200` (`3213064192` bytes, fetched by `Wget` inside initramfs).
  - `GET /autoinstall/meta-data` -> `200` (`0` bytes, fetched by `Cloud-Init`).
  - `GET /autoinstall/user-data` -> `200` (`739` bytes, fetched by `Cloud-Init`).
  - `GET /autoinstall/vendor-data` -> `404` (normal, `vendor-data` is optional).
  - Once installed, `node01` reboots from its local disk (`sda2`, `Booted from disk`, stage 12 of 12) instead of PXE!

#### 5. Inspect the active DHCP lease
```bash
cat /var/lib/misc/dnsmasq.leases
```
- **What it does:** Prints the active leases currently handed out by `dnsmasq`.
- **What each column means:** `<expiry_unix_time> <MAC> <IP> <hostname> <client-id>`:
  `1794320299 02:7b:25:d4:1c:e8 192.168.50.101 node01 01:02:7b:25:d4:1c:e8`.

#### 6. Test forward DNS, reverse DNS, and an unleased host
```bash
dig +short node01.bench.internal @192.168.50.10
dig -x 192.168.50.101 @192.168.50.10 +short
dig +short node02.bench.internal @192.168.50.10
```
- **What each command checks:**
  - `dig +short node01.bench.internal @192.168.50.10`: asks `dnsmasq` directly (`@192.168.50.10`) for the IP of `node01` -> returns `192.168.50.101` (forward `A` record).
  - `dig -x 192.168.50.101 @192.168.50.10 +short`: reverse lookup (`-x`) from IP back to name -> returns `node01.bench.internal.` (`PTR` record).
  - `dig +short node02.bench.internal @192.168.50.10`: returns empty! Even though `node02` is in `10-dhcp.conf`, `dnsmasq` only publishes DNS records for `dhcp-host` entries once that machine actually takes a lease.

#### 7. Verify system-wide DNS resolution, ping by name, and SSH in
```bash
resolvectl query node01.bench.internal
ping -c 2 node01.bench.internal
ssh ubuntu@node01.bench.internal hostname -f
```
- **What each command proves:**
  - `resolvectl query node01.bench.internal`: tests the OS resolver (`systemd-resolved`) using the DNS server we set in Netplan (`60-bench.yaml`), confirming it routes `bench.internal` queries over `enp1s0` and resolves `192.168.50.101` in `1.2ms`.
  - `ping -c 2 node01.bench.internal`: proves L2 ARP, L3 IP, and DNS all work end to end (`0% packet loss`, `~0.38ms` RTT).
  - `ssh ubuntu@node01.bench.internal hostname -f`: logs in over SSH with the ED25519 key injected by `autoinstall` (no password needed!) and prints `node01.bench.internal` (`-f` shows the Fully Qualified Domain Name).

---

### Observed Output (`pxe` bench)

```text
$ curl -I http://192.168.50.10/ubuntu-24.04.3-live-server-amd64.iso
HTTP/1.1 200 OK
Server: nginx/1.24.0 (Ubuntu)
Content-Length: 3213064192

$ sudo tail -n 5 /var/log/nginx/access.log
192.168.50.101 ... "GET /ubuntu-24.04.3-live-server-amd64.iso HTTP/1.1" 200 3213064192 "-" "Wget"
192.168.50.101 ... "GET /autoinstall/meta-data HTTP/1.1" 200 0 "-" "Cloud-Init/24.4.1-0ubuntu0~24.04.3"
192.168.50.101 ... "GET /autoinstall/user-data HTTP/1.1" 200 739 "-" "Cloud-Init/24.4.1-0ubuntu0~24.04.3"
192.168.50.101 ... "GET /autoinstall/vendor-data HTTP/1.1" 404 162 "-" "Cloud-Init/24.4.1-0ubuntu0~24.04.3"

$ cat /var/lib/misc/dnsmasq.leases
1794320299 02:7b:25:d4:1c:e8 192.168.50.101 node01 01:02:7b:25:d4:1c:e8

$ dig +short node01.bench.internal @192.168.50.10
192.168.50.101

$ dig -x 192.168.50.101 @192.168.50.10 +short
node01.bench.internal.

$ ping -c 2 node01.bench.internal
2 packets transmitted, 2 received, 0% packet loss, rtt avg 0.385 ms

$ ssh ubuntu@node01.bench.internal hostname -f
node01.bench.internal
```

### Quick Takeaways
- **Why `node01` did not reinstall in a loop on reboot:** After installation, Ubuntu writes a UEFI boot entry (`ubuntu`) on the local disk (`sda`) ahead of PXE. On the next boot, firmware boots straight from disk (`root=UUID=...`) and never hits TFTP/HTTP again (you only network-boot again if you press `F12` or wipe the disk).
- **Empty `meta-data` is mandatory** for `nocloud-net` autoinstall; missing `meta-data` (`404`) silently drops you into the manual installer, while `404` on `vendor-data` is harmless.
- **`dnsmasq` dynamic DNS:** `dhcp-host` entries only resolve in DNS while the machine holds an active lease (that is why `node01` resolved and powered-off `node02` returned nothing).
- **Security habit:** `allow-pw: false` + `authorized-keys` in `user-data` ensures freshly provisioned servers only accept SSH keys from day one.

---

## Step B.5: Inside the running system: boot record, names, packages, drivers

### What this step is about (and why it helps)
Now that Ubuntu 24.04.3 is installed and running on `node01`, we inspect the live server from the inside. Every freshly provisioned GPU or compute node needs the same four checks:
1. **Boot record & disks:** confirm how the kernel booted, how long each stage took, what UEFI boot order was saved, and how disks were partitioned.
2. **Network & DNS:** verify IP, routes (no default gateway on purpose!), and name lookup (`bench.internal`).
3. **Packages without Internet:** see `apt update` fail with `Network is unreachable`, then point `apt` to our `apt-cacher-ng` proxy (`192.168.50.10:3142`) and install `chrony` (NTP time sync).
4. **Drivers & Secure Boot:** trace a physical PCIe card (`04:00.0`) to its kernel driver (`tg3`) and signature, and confirm UEFI Secure Boot is enabled. This directly prepares you for Phase 4 (NVIDIA drivers are out-of-tree modules, so Secure Boot requires signing them!) and Track D (`D.9`/`D.10`).

### Config saved in this step
- [`configs/01proxy`](configs/01proxy) -> `/etc/apt/apt.conf.d/01proxy` (routes `apt` traffic through `pxe:3142`)

### How to solve it (every command explained)

#### A. Console login & Boot Record (`node01`)

1. **Log in on the local console (`tty1`):** on the Boot bench monitor, log in with `ubuntu` / `bench-Install-01` (from `~/bench/README.md`).

2. **Check server identity, OS, kernel, and hardware model**
   ```bash
   hostnamectl
   ```
   - **What it does:** Shows hostname (`node01`), OS (`Ubuntu 24.04.3 LTS`), kernel (`6.8.0-71-generic`), hardware model (`RS-1000 G2`), and BIOS version (`1.14.1`).

3. **Read the exact boot parameters passed to the kernel**
   ```bash
   cat /proc/cmdline
   ```
   - **What it does:** Prints the command line GRUB passed to Linux at boot: `BOOT_IMAGE=/boot/vmlinuz-6.8.0-71-generic root=UUID=5f1e7a0c-... ro`. Notice there is no `iso-url` or `autoinstall` anymore, proving it booted from the local disk.

4. **Measure boot time per stage and find the slowest services**
   ```bash
   systemd-analyze
   systemd-analyze blame | head -5
   ```
   - **What it does:** `systemd-analyze` splits boot time into firmware (`11.2s`) + loader (`3.9s`) + kernel (`4.1s`) + userspace (`14.6s`) = `33.8s`. `blame` lists services from slowest to fastest (`systemd-networkd-wait-online.service` took `6.4s` waiting for links).

5. **Inspect UEFI boot entries saved in motherboard NVRAM**
   ```bash
   sudo efibootmgr
   ```
   - **What it does:** Lists UEFI firmware boot targets. `BootOrder: 0005,0001` puts `Boot0005* ubuntu` (`\EFI\ubuntu\shimx64.efi` on disk) first and `Boot0001* PXE Device 1` second. That is why the server boots from disk now instead of reinstalling over PXE.

6. **Inspect disks and partitions**
   ```bash
   lsblk
   ```
   - **What it does:** Lists all block devices (`lsblk` = list block devices). Shows `sda` (`447.1G`) split into `sda1` (`1G`, `/boot/efi`) and `sda2` (`446.1G`, `/`), while the second 480 GB SSD (`sdb`) is untouched and empty.

7. **Read kernel hardware logs and systemd boot logs**
   ```bash
   sudo dmesg | grep -i -E 'secure|tg3|sda'
   journalctl -b --no-pager | tail -4
   ```
   - **What each command does:**
     - `dmesg` prints kernel ring-buffer messages from boot; `grep -i -E` filters case-insensitively (`-i`) with extended regex (`-E`) for Secure Boot, the `tg3` NIC driver (`eth0` renamed to `eno8303`, link up `1000 Mbps`), and `sda` disk mount.
     - `journalctl -b` shows logs from the current boot (`-b`), and `tail -4` shows the last 4 lines confirming `sshd` started on port `22`.

#### B. Network & Name Resolution (`node01`)

8. **Check interfaces, routes, and DNS resolver**
   ```bash
   ip -br addr
   ip route
   resolvectl status
   getent hosts pxe
   ```
   - **What each proves:**
     - `ip -br addr`: `eno8303` is `UP` with `192.168.50.101/24` (from DHCP); `eno8403` is `DOWN` (unplugged).
     - `ip route`: only local routes on `192.168.50.0/24` exist, with **no `default` route** on purpose (compute nodes should not have direct Internet access).
     - `resolvectl status`: `eno8303` learned DNS server `192.168.50.10` and search domain `bench.internal` from DHCP.
     - `getent hosts pxe`: resolves short name `pxe` -> `192.168.50.10 pxe.bench.internal` using the search domain `bench.internal`.

#### C. Installing Packages via APT Proxy (No Direct Internet)

9. **Prove direct `apt update` fails without Internet**
   ```bash
   sudo apt update
   ```
   - **What happens:** Fails immediately with `connect (101: Network is unreachable)` because `node01` has no default route out to `archive.ubuntu.com`.

10. **Point `apt` to the `apt-cacher-ng` proxy on `pxe:3142` and update again**
    ```bash
    echo 'Acquire::http::Proxy "http://192.168.50.10:3142";' | sudo tee /etc/apt/apt.conf.d/01proxy
    sudo apt update
    ```
    - **What `| sudo tee` does:** Writes the proxy line into `/etc/apt/apt.conf.d/01proxy` as `root` (`sudo echo ... > /etc/...` would fail because shell redirection runs as your normal user, whereas `tee` runs under `sudo`).
    - **Result:** `apt update` now succeeds at `2,313 kB/s` through `pxe:3142` without giving `node01` any direct Internet routing!

11. **Install `chrony` (NTP time sync) and verify it**
    ```bash
    sudo apt install -y chrony
    systemctl status chrony --no-pager
    dpkg -l chrony
    ```
    - **What it does:** Installs `chrony` (automatically removing basic `systemd-timesyncd`), confirms `chrony.service` is `active (running)` via `systemctl status`, and verifies the exact installed package version (`ii chrony 4.5-1ubuntu4.2`) via `dpkg -l` (`ii` = desired Install, status Installed).
    - **Why NTP matters in clusters:** Kerberos/FreeIPA, MUNGE (Slurm auth), TLS certificates, and log correlation all break if clocks drift across cluster nodes.

#### D. Hardware Drivers & Secure Boot (`node01`)

12. **Inspect the PCIe NIC, its kernel module, firmware, and Secure Boot state**
    ```bash
    lspci -nnk -s 04:00.0
    modinfo tg3 | grep -E 'filename|description|signer|intree'
    sudo ethtool -i eno8303
    mokutil --sb-state
    ```
    - **What each command shows:**
      - `lspci -nnk -s 04:00.0`: shows the exact PCI device at slot `04:00.0` (Broadcom NetXtreme BCM5720, vendor:device `[14e4:165f]`, `-nn` = names + numeric IDs, `-k` = kernel driver in use: `tg3`).
      - `modinfo tg3`: shows module file (`tg3.ko.zst`), `intree: Y` (built directly into the Ubuntu kernel tree), and `signer: Build time autogenerated kernel key`.
      - `sudo ethtool -i eno8303`: shows the NIC driver (`tg3`), firmware version (`FFV22.71.3 bc 5720-v1.39`), and PCI bus address (`0000:04:00.0`) linking the Linux interface name (`eno8303`) back to the hardware slot.
      - `mokutil --sb-state`: prints `SecureBoot enabled`. Because `tg3` is `intree: Y` and signed by Ubuntu's kernel key, Secure Boot loads it automatically. Out-of-tree drivers (like NVIDIA GPU drivers in Phase 4) must be signed with an enrolled MOK (Machine Owner Key) or Secure Boot will block them.

### Observed Key Outputs (`node01`)

```text
$ sudo efibootmgr
BootCurrent: 0005
BootOrder: 0005,0001
Boot0001* PXE Device 1: Embedded NIC 1 Port 1 Partition 1
Boot0005* ubuntu  HD(1,GPT,...)/File(\EFI\ubuntu\shimx64.efi)

$ lsblk
sda      447.1G disk
├─sda1       1G part /boot/efi
└─sda2   446.1G part /
sdb      447.1G disk

$ ip route
192.168.50.0/24 dev eno8303 proto kernel scope link src 192.168.50.101 metric 100
192.168.50.10 dev eno8303 proto dhcp scope link src 192.168.50.101 metric 100

$ modinfo tg3 | grep -E 'filename|description|signer|intree'
filename:       /lib/modules/6.8.0-71-generic/kernel/drivers/net/ethernet/broadcom/tg3.ko.zst
description:    Broadcom Tigon3 ethernet driver
intree:         Y
signer:         Build time autogenerated kernel key

$ mokutil --sb-state
SecureBoot enabled
```

### Quick Takeaways
- **No default route on compute nodes is intentional:** servers stay off the Internet and reach packages only through controlled proxies or offline mirrors (`01proxy` -> `pxe:3142`).
- **`ethtool -i <iface>` -> `lspci -nnk -s <bus>` -> `modinfo <driver>`** is the fastest way to trace any Linux network/GPU device down to its physical PCI slot, firmware, and driver signature.
- **`SecureBoot enabled` + `Kernel is locked down`** means every kernel module must be signed (in-tree drivers like `tg3` work out of the box; third-party drivers like NVIDIA need a signed module + MOK key enrolled).

---

## Step B.6: Follow one packet: route, ARP, frame, TCP, DNS

### What this step is about (and why it helps)
Almost every network failure in a cluster (`Network is unreachable`, `Destination Host Unreachable`, `Connection refused`, `Connection timed out`, `Name or service not known`) comes down to one of **five steps** going wrong:
1. **DNS (`UDP 53`):** turn a hostname (`node01.bench.internal`) into an IP (`192.168.50.101`).
2. **Routing table:** decide whether the target IP is on our local wire (send directly) or somewhere else (send to the default gateway).
3. **ARP (`0x0806`):** if it is on the local wire, broadcast to ask which MAC address owns that IP.
4. **Ethernet + IP frame (`0x0800`):** wrap the IP packet (Layer 3) inside an Ethernet frame addressed to the destination MAC (Layer 2).
5. **TCP handshake (`SYN`, `SYN-ACK`, `ACK`):** open a connection to a port, or see immediately whether the port is closed (`RST` -> `Connection refused`) vs silently dropped by a firewall (repeated `SYN` -> `timed out`).

### Script saved in this step
- [`scripts/trace.sh`](scripts/trace.sh) -> wraps any command with `tcpdump` so you see only the exact packets that command generated (`-n` skips DNS reverse lookups; `-e` adds Ethernet MAC headers when tracing ARP; `IFACE=lo` captures local loopback traffic).

<p align="center">
  <img src="assets/step-b6-packet-flow.png" alt="Packet flow from pxe to node01: five sender decisions (DNS, routing, ARP, Ethernet/IP frame, TCP handshake) and Layer 2/3/4 encapsulation" width="820" />
  <br />
  <sub><em>Step B.6 packet path: five sender decisions in order and Layer 2 (Ethernet) -> Layer 3 (IPv4) -> Layer 4 (ICMP/TCP/UDP) frame encapsulation.</em></sub>
</p>

### How to solve it (every command explained)

#### 1. Read the capture helper and test routing decisions
```bash
cat bench/trace.sh
ip route get 192.168.50.101
ip route get 8.8.8.8
```
- **What `ip route get <IP>` does:** Asks the Linux kernel how it would route a single destination IP without sending any packet.
- **What you see:**
  - `192.168.50.101 dev enp1s0 src 192.168.50.10`: no `via <gateway>`, because `.101` is inside `192.168.50.0/24` on `enp1s0`.
  - `8.8.8.8 via 172.16.8.1 dev enp2s0 src 172.16.8.57`: outside our local subnets, so the kernel sends it to the default gateway on `enp2s0`.

#### 2. Clear the ARP cache and capture ARP + ICMP during a single ping
```bash
sudo ip neigh flush dev enp1s0
ip neigh show dev enp1s0
bench/trace.sh 'arp or icmp' -- ping -c 1 192.168.50.101
ip neigh show dev enp1s0
```
- **What each command does:**
  - `sudo ip neigh flush dev enp1s0`: wipes the cached IP-to-MAC entries on `enp1s0` so Linux is forced to do a fresh ARP lookup.
  - `bench/trace.sh 'arp or icmp' -- ping -c 1 192.168.50.101`: captures all 4 packets on the wire:
    1. **ARP Request (`0x0806`):** `58:47:ca:71:2e:10 > ff:ff:ff:ff:ff:ff` (broadcast): `who-has 192.168.50.101 tell 192.168.50.10`.
    2. **ARP Reply (`0x0806`):** `02:7b:25:d4:1c:e8 > 58:47:ca:71:2e:10`: `192.168.50.101 is-at 02:7b:25:d4:1c:e8`.
    3. **ICMP Echo Request (`0x0800`):** wrapped in unicast Ethernet MACs (`58:47:ca:71:2e:10 > 02:7b:25:d4:1c:e8`), IP `192.168.50.10 > 192.168.50.101`.
    4. **ICMP Echo Reply (`0x0800`):** `02:7b:25:d4:1c:e8 > 58:47:ca:71:2e:10`, IP `192.168.50.101 > 192.168.50.10`.
  - `ip neigh show dev enp1s0`: now shows `192.168.50.101 lladdr 02:7b:25:d4:1c:e8 REACHABLE` (unlike `FAILED` in Step B.1!).

#### 3. Capture TCP on an open port (`22`) vs a closed port (`8080`)
```bash
bench/trace.sh 'tcp port 22' -- nc -zv 192.168.50.101 22
bench/trace.sh 'tcp port 8080' -- nc -zv 192.168.50.101 8080
```
- **What `nc -zv` does:** Netcat zero-I/O (`-z`) verbose (`-v`) port probe: opens a TCP connection to test reachability and immediately closes it.
- **Open port (`22/tcp`, `sshd`):**
  1. `Flags [S]` (`SYN`): `pxe:53176 -> node01:22`
  2. `Flags [S.]` (`SYN-ACK`): `node01:22 -> pxe:53176`
  3. `Flags [.]` (`ACK`): `pxe:53176 -> node01:22` (3-way handshake complete!)
  4. `Flags [F.]` (`FIN-ACK`) to close, `node01` briefly pushes its banner (`SSH-2.0-OpenSSH_9.6p1`), and `pxe` resets (`[R]`).
- **Closed port (`8080/tcp`, nothing listening):**
  1. `Flags [S]` (`SYN`): `pxe:53225 -> node01:8080`
  2. `Flags [R.]` (`RST-ACK`): `node01:8080 -> pxe:53225` -> instant `Connection refused`!

#### 4. Compare `Connection refused` vs a firewall `timed out`
```bash
cat bench/examples/syn-timeout.txt
```
- **What it shows:** When a firewall drops packets silently instead of rejecting them, you see the exact same `Flags [S]` (`SYN`) retransmitted after `1s`, `2s`, `4s`, `8s` with **zero replies** until `nc` gives up (`timed out`).

#### 5. Capture a DNS lookup on loopback (`lo`)
```bash
IFACE=lo bench/trace.sh 'udp port 53' -- dig +short node01.bench.internal @192.168.50.10
```
- **Why `IFACE=lo`?** Because `pxe` is querying itself (`192.168.50.10 -> 192.168.50.10:53`), so the Linux kernel routes self-addressed packets over loopback (`lo`), not out onto the Ethernet wire (`enp1s0`).
- **What you see (2 UDP packets):**
  - Query: `192.168.50.10.53323 > 192.168.50.10.53: 32297+ A? node01.bench.internal.`
  - Answer: `192.168.50.10.53 > 192.168.50.10.53323: 32297* 1/0/1 A 192.168.50.101`

#### 6. Bonus check: why a wrong subnet mask (`/26`) breaks local routing
```bash
ipcalc 192.168.50.10/26
```
- **Why this matters:** A `/26` mask (`255.255.255.192`) only covers `192.168.50.0` to `192.168.50.63` (62 usable hosts). If `enp1s0` were configured as `/26` instead of `/24`, `pxe` would think `node01` (`192.168.50.101`) is on a different network and forward its packets to the default gateway (`172.16.8.1`) instead of ARP-ing on `enp1s0`!

### Observed Packet Captures (`pxe` bench)

```text
$ ip route get 192.168.50.101
192.168.50.101 dev enp1s0 src 192.168.50.10

$ ip route get 8.8.8.8
8.8.8.8 via 172.16.8.1 dev enp2s0 src 172.16.8.57

$ bench/trace.sh 'arp or icmp' -- ping -c 1 192.168.50.101
58:47:ca:71:2e:10 > ff:ff:ff:ff:ff:ff, ARP: Request who-has 192.168.50.101 tell 192.168.50.10
02:7b:25:d4:1c:e8 > 58:47:ca:71:2e:10, ARP: Reply 192.168.50.101 is-at 02:7b:25:d4:1c:e8
58:47:ca:71:2e:10 > 02:7b:25:d4:1c:e8, IPv4: 192.168.50.10 > 192.168.50.101: ICMP echo request
02:7b:25:d4:1c:e8 > 58:47:ca:71:2e:10, IPv4: 192.168.50.101 > 192.168.50.10: ICMP echo reply

$ ip neigh show dev enp1s0
192.168.50.101 lladdr 02:7b:25:d4:1c:e8 REACHABLE

$ bench/trace.sh 'tcp port 8080' -- nc -zv 192.168.50.101 8080
192.168.50.10.53225 > 192.168.50.101.8080: Flags [S]
192.168.50.101.8080 > 192.168.50.10.53225: Flags [R.]  -> Connection refused
```

### Troubleshooting Cheat Sheet (from B.6)

| Symptom | What Happened on the Wire | Usual Root Cause |
| --- | --- | --- |
| `Destination Host Unreachable` (from your IP) | ARP `who-has` broadcast gets no reply | Peer powered off, cable unplugged, or wrong VLAN |
| `Connection refused` (instant) | `SYN` -> `RST-ACK` (`[R.]`) | Host is alive and reachable, but no service listens on that port |
| `Connection timed out` (hangs 1, 2, 4, 8s) | Repeated `SYN` (`[S]`), zero replies | Firewall/ACL silently dropping packets, or broken return route |
| Wrong IP / `Name not known` | DNS `UDP 53` fails or returns stale `A` record | Wrong DNS server, stale record, or missing lease/hosts entry |

---

## Step 0.1: IP and VLAN plan

### What this step is about (and why it helps)
We now move from the practice bench (`192.168.50.0/24`) to the actual GPU cluster design. Before plugging in a single cable, operators lock down the IP Address Management (**IPAM**) table, VLAN IDs, and firewall zone policy in version-controlled files. Having a single approved plan prevents IP collisions, keeps management traffic separated from researcher traffic, and gives every later phase a source of truth to verify against.

### Config saved in this step
- [`configs/ipam.csv`](configs/ipam.csv) (6 cluster VLANs, subnets, gateways, and roles)

### How to solve it (commands on `sre-laptop`)

#### 1. Open the approved cluster design directory
```bash
cd ~/cluster-design
ls -l
```
- **What it does:** Moves into the design kit folder and lists the approved source-of-truth files (`ipam.csv`, `assets.csv`, `firewall-matrix.csv`, `README.md`, and helper scripts in `bin/`).

#### 2. Read the IPAM / VLAN table cleanly in the terminal
```bash
column -t -s , ipam.csv
```
- **What each flag does:**
  - `column -t`: aligns text into neat columns (`-t` = create a table).
  - `-s ,`: tells `column` that commas (`,`) separate the fields in the CSV file.
- **Why we run it:** Makes raw CSV files instantly readable in SSH/terminal sessions without needing a spreadsheet.

### Cluster VLAN & Subnet Plan (`ipam.csv`)

| VLAN | Name | Subnet | Gateway | Purpose |
| :---: | --- | --- | --- | --- |
| `10` | `BMC_OOB` | `10.10.0.0/24` | `10.10.0.1` | Out-of-band BMC / Redfish management |
| `20` | `OS_MANAGEMENT` | `10.20.0.0/24` | `10.20.0.1` | OS management, SSH, Ansible, Slurm control |
| `30` | `DATA_NETWORK` | `10.30.0.0/24` | `10.30.0.1` | Researcher access, data & application traffic |
| `40` | `PROVISIONING` | `10.40.0.0/24` | `10.40.0.1` | PXE network boot & MAAS DHCP |
| `50` | `STORAGE` | `10.50.0.0/24` | `10.50.0.1` | Dedicated storage backend |
| `60` | `GPU_FABRIC` | `10.60.0.0/24` | `10.60.0.1` | Dedicated multi-node GPU interconnect (RoCE) |

### Approved Zone Flows (Default Deny)

| Source | Destination | Port / Protocol | Decision |
| --- | --- | --- | :---: |
| Bastion / admin laptop | BMC (`VLAN 10`) | `TCP 443` (HTTPS / Redfish) | Allow |
| MAAS Controller | BMC (`VLAN 10`) | `TCP 443` | Allow |
| Ansible Controller | OS Management (`VLAN 20`) | `TCP 22` (SSH) | Allow |
| PXE nodes | MAAS Rack Controller (`VLAN 40`) | DHCP, TFTP / HTTP | Allow |
| Compute nodes | Internal DNS / NTP | `UDP/TCP 53`, `UDP 123` | Allow |
| Researcher network (`VLAN 30`) | BMC (`VLAN 10`) | Any | Deny |
| Researcher network (`VLAN 30`) | OS SSH (direct) | Any | Deny |
| Compute nodes | Internet (direct) | Any | Deny |
| Any other VLAN pair | Any | Default | Deny |

### Quick Takeaways
- **Clean numbering pattern:** VLAN `10` uses `10.10.0.0/24`, VLAN `20` uses `10.20.0.0/24`, ..., VLAN `60` uses `10.60.0.0/24` (second octet = VLAN ID, easy to spot in logs and packet captures).
- **A VLAN is NOT a firewall:** VLANs separate Layer 2 broadcast domains, but once a Layer 3 switch routes between VLANs, traffic can cross freely unless you enforce ACLs or firewall rules (tested in Step `1.10`).
- **Default-deny mindset:** only explicitly required management, provisioning, and DNS/NTP flows are opened; researchers never reach BMCs or direct SSH on compute nodes, and compute nodes never reach the Internet directly.

---

## Step 0.2: Asset inventory

### What this step is about (and why it helps)
Every physical server in the datacenter needs one authoritative inventory record before racking and cabling begin. Recording the rack slot, hardware Service Tag, MAC addresses (BMC, PXE, Data), switch port assignments, and planned IPs (`BMC`, `OS`, `Storage`) ensures we can:
1. Verify every cable against the right switch port in Phase 1 (Step `1.3` using the switch MAC address table).
2. Configure BMCs and MAAS enlistments accurately without guessing which physical server matches which MAC address.
3. Keep the last octet consistent across every network (for example, `gpu01` is `.11` everywhere: `10.10.0.11`, `10.20.0.11`, `10.50.0.11`).

### Config saved in this step
- [`configs/assets.csv`](configs/assets.csv) (6 physical cluster servers with rack U locations, service tags, MACs, switch ports, and planned IPs)

### Command (`sre-laptop`)

```bash
column -t -s , ~/cluster-design/assets.csv
```
- **What it does:** Displays the full CSV inventory as a formatted table.

### Cluster Asset Inventory (`assets.csv`)

| Server | Rack | Service Tag | Role | BMC IP | OS IP | Storage IP | Switch Ports (BMC / PXE / Data) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `gpu01` | `R01-U10` | `J7K2QX3` | GPU Compute | `10.10.0.11` | `10.20.0.11` | `10.50.0.11` | `Eth1/1` / `Eth1/2` / `Eth1/3` |
| `gpu02` | `R01-U12` | `J7K2QX4` | GPU Compute | `10.10.0.12` | `10.20.0.12` | `10.50.0.12` | `Eth1/4` / `Eth1/5` / `Eth1/6` |
| `gpu03` | `R01-U14` | `J7K3RB1` | GPU Compute | `10.10.0.13` | `10.20.0.13` | `10.50.0.13` | `Eth1/7` / `Eth1/8` / `Eth1/9` |
| `gpu04` | `R01-U16` | `J7K3RB2` | GPU Compute | `10.10.0.14` | `10.20.0.14` | `10.50.0.14` | `Eth1/10` / `Eth1/11` / `Eth1/12` |
| `storage01` | `R02-U04` | `F4M9TZ2` | Storage | `10.10.0.31` | `10.20.0.31` | `10.50.0.31` | `Eth1/13` / `Eth1/14` / `Eth1/15` |
| `mgmt01` | `R02-U06` | `F4M9TZ7` | MAAS / Management | `10.10.0.41` | `10.20.0.41` | `10.50.0.41` | `Eth1/16` / `Eth1/17` / `Eth1/18` |

#### Recorded Hardware MAC Addresses

| Server | BMC MAC | PXE MAC | Data MAC |
| --- | --- | --- | --- |
| `gpu01` | `d0:94:66:a1:10:01` | `b4:96:91:c2:01:a0` | `b8:ce:f6:5d:01:10` |
| `gpu02` | `d0:94:66:a1:10:02` | `b4:96:91:c2:02:a0` | `b8:ce:f6:5d:02:10` |
| `gpu03` | `d0:94:66:a1:10:03` | `b4:96:91:c2:03:a0` | `b8:ce:f6:5d:03:10` |
| `gpu04` | `d0:94:66:a1:10:04` | `b4:96:91:c2:04:a0` | `b8:ce:f6:5d:04:10` |
| `storage01` | `d0:94:66:a1:10:05` | `b4:96:91:c2:05:a0` | `b8:ce:f6:5d:05:10` |
| `mgmt01` | `d0:94:66:a1:10:06` | `b4:96:91:c2:06:a0` | `b8:ce:f6:5d:06:10` |

### Quick Takeaways
- **Consistent host octets:** compute nodes use `.11`–`.14`, storage uses `.31`, and management uses `.41` across VLANs `10`, `20`, and `50`.
- **Predictable port mapping:** each server occupies 3 consecutive ports on `sw-core01` (`BMC`, `PXE`, `Data`), making physical cabling checks fast and repeatable.
- **Phase 0 complete (`8 / 8`):** we now have both the fundamentals (PXE boot chain, Linux boot/drivers, packet flow) and the full cluster IPAM + asset inventory ready for Phase 1 (`Network & BMC`).

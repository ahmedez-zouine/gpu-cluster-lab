# Track M: Software Without Internet

Air-gapped software supply chain for the GPU cluster: fetching an approved manifest on an outside machine (`download01`), resolving the full Ubuntu `.deb` dependency closure and hash-pinned Python wheels, verifying publisher GPG signatures, sealing a physical transfer disk, inspecting and scanning on `import01`, and publishing to `mirror.lab.internal` (`VLAN 20`) so Phases 2+ can install without Internet access.

```mermaid
flowchart LR
  net["Internet Archives<br/>Ubuntu · PyPI · Releases"] -->|HTTPS| dl["download01<br/>Outside · Has Internet"]
  dl -->|Sealed USB Disk<br/>MANIFEST.sha256.sig| disk["Transfer Disk<br/>apt/ · pip/ · files/"]
  disk -->|ro,noexec mount<br/>GPG + SHA256 + ClamAV| imp["import01 (10.20.0.45)<br/>Inside · No Default Route"]
  imp -->|rsync over VLAN 20| mir["mirror.lab.internal<br/>mgmt01 · Internal HTTP"]
  mir -->|Signed apt + --require-hashes| nodes["Cluster Servers<br/>gpu01..04 · storage01 · mgmt01"]
```

---

## Step M.1: One path in: the rule and the list

### What this step is about (and why it helps)
Because the cluster holds sensitive data, its internal networks have **no Internet connection**. Yet bare-metal servers still need the Ubuntu `24.04.3` installer ISO, system packages (`munge`, `slurmd`, `slurmctld`, `slurm-client`, `chrony`), and Python wheels.

Instead of ever bridging a machine across both networks (which would immediately destroy the air gap), software crosses the boundary through **one controlled physical path**:
1. **`download01` (outside, Internet-connected):** holds no customer data and has no network route into the cluster. It fetches only what is approved in `manifest.yaml`, verifies upstream publisher signatures/checksums, and seals the transfer disk with a GPG-signed `MANIFEST.sha256`.
2. **Transfer disk (`apt/`, `pip/`, `files/`):** travels one way per delivery and is wiped on `download01` before the next delivery.
3. **`import01` (`10.20.0.45`, inside `VLAN 20`):** has no default route and no external DNS. It mounts the transfer disk read-only with `noexec`, verifies `download01`'s GPG seal (using a public key installed from paper at build time, never read off the disk), checks every SHA-256 digest, and scans all files before anything is copied to `mirror.lab.internal`.

*(Later in Phases 7 and 9, large model weights and container images use a second dedicated path via `staging01` at `10.20.0.71` behind an allowlisted proxy, scanner, and approvals.)*

### Config saved in this step
- [`configs/manifest.yaml`](configs/manifest.yaml) (reviewed delivery manifest `2026-11-10` listing approved Ubuntu `noble` packages, Python `3.12` `manylinux_2_28_x86_64` wheel lockfile, and `ubuntu-24.04.3-live-server-amd64.iso`)

### The Six Offline Supply Rules (`download01:~/supply/README.md`)

| # | Rule | Why It Matters |
| :---: | --- | --- |
| `1` | **Nothing fetched outside `manifest.yaml`** | Every new package or ISO is reviewed and approved (`approved_by: [lena, kofi]`) like code before crossing the air gap. |
| `2` | **Verify upstream publishers on `download01`** | Catches tampered downloads or MITM corruption before files ever touch the transfer disk. |
| `3` | **Seal the transfer disk** | One GPG-signed list of SHA-256 checksums covers every file on the media. |
| `4` | **Verify seal + scan on `import01` first** | Disk is mounted `ro,noexec`; one bad hash, bad signature, or malware hit stops the whole delivery. |
| `5` | **Clients trust only `mirror.lab.internal`** | Cluster nodes never talk to external repos and hold only the internal mirror signing key. |
| `6` | **One-way travel, wiped between runs** | Prevents data exfiltration back out and avoids stale artifacts carrying over across deliveries. |

### Commands Explained & Boundary Verification (`download01` vs. `import01`)

| Host | Command | Result Observed | What It Proves |
| --- | --- | --- | --- |
| `download01` (outside) | `cat supply/README.md` | Prints the 6 supply rules and `apt/`, `pip/`, `files/` layout | Documents the air-gap contract and directory structure |
| `download01` (outside) | `cat supply/manifest.yaml` | Delivery `2026-11-10` (`munge`, `slurmd`, `slurmctld`, `slurm-client`, `chrony`, Python `3.12` lock, Ubuntu `24.04.3` ISO) | Shows exact reviewable scope approved by `[lena, kofi]` |
| `download01` (outside) | `curl -sI https://archive.ubuntu.com/ubuntu/dists/noble/InRelease \| head -1` | `HTTP/1.1 200 OK` | **Positive test (PASS):** `download01` can reach upstream Ubuntu HTTPS archives |
| `import01` (inside) | `cat README.md` | Confirms `ro,noexec` disk mount and out-of-band paper GPG key | Proves trust anchor (`download01` pubkey) never comes from untrusted USB media |
| `import01` (inside) | `ip route` | `10.20.0.0/24 dev eno1 proto kernel scope link src 10.20.0.45` | Only a local `VLAN 20` link route exists; **no `default` gateway** |
| `import01` (inside) | `curl -sI --connect-timeout 5 https://archive.ubuntu.com/ubuntu/dists/noble/InRelease` | `curl: (6) Could not resolve host: archive.ubuntu.com` | **Negative test (PASS):** `import01` has neither external DNS resolution nor a route to the Internet |

### Observed Terminal Outputs

#### 1. Outside Fetching Station (`sre@download01`)
```text
sre@download01:~$ curl -sI https://archive.ubuntu.com/ubuntu/dists/noble/InRelease | head -1
HTTP/1.1 200 OK
```

#### 2. Inside Inspection Station (`sre@import01`)
```text
sre@import01:~$ ip route
10.20.0.0/24 dev eno1 proto kernel scope link src 10.20.0.45

sre@import01:~$ curl -sI --connect-timeout 5 https://archive.ubuntu.com/ubuntu/dists/noble/InRelease
curl: (6) Could not resolve host: archive.ubuntu.com
# PASS (negative test): refused as required. import01 has no route and no name resolution for the outside.
```

### Quick Takeaways
- **Never dual-home an import box:** plugging one NIC into the Internet and a second NIC into `VLAN 20` turns the machine into a bridge and eliminates the air gap.
- **Bootstrap signing keys out-of-band (from paper):** if `import01` read `download01`'s public key from the USB disk itself, an attacker who replaced the disk could replace both the files and the key.
- **Mount transfer media `ro,noexec`:** prevents accidental writes to the sealed media and blocks direct execution of binaries sitting on the USB filesystem during inspection.

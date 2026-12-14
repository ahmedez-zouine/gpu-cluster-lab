# Lab Steps Checklist (150 Steps)

Full roadmap of all 10 phases and 4 tracks for tracking progress across the GPU cluster lab.

## Phase 0 · Foundations & design (8 / 8)
- [x] **B.1** One cable, one network: addresses first
- [x] **B.2** First power-on: a server with nothing to boot
- [x] **B.3** Answer the server: DHCP, TFTP, a boot loader
- [x] **B.4** Install with no hands, then give it a name
- [x] **B.5** Inside the running system: boot record, names, packages, drivers
- [x] **B.6** Follow one packet: route, ARP, frame, TCP, DNS
- [x] **0.1** IP and VLAN plan
- [x] **0.2** Asset inventory

## Phase 1 · Network & BMC (11 / 11)
- [x] **1.1** Rack, power and cable gpu01
- [x] **1.2** Configure VLANs and switch ports
- [x] **1.3** Verify cable against port
- [x] **1.4** Give the BMC an IP from the rack console
- [x] **1.5** Put the admin laptop on the BMC network
- [x] **1.6** First BMC login, change credentials
- [x] **1.7** Close unused services, NTP, logs, firmware
- [x] **1.8** HTTPS certificate and Redfish check
- [x] **1.9** The other five servers, as a batch
- [x] **1.10** ACLs between VLANs and a negative test
- [x] **Gate 1** Network / BMC acceptance

## Track M · Software without Internet (0 / 8)
- [ ] **M.1** One path in: the rule and the list
- [ ] **M.2** Ubuntu packages: download the whole dependency closure
- [ ] **M.3** Turn the files into a repository apt will trust
- [ ] **M.4** Python packages: a wheelhouse with pinned hashes
- [ ] **M.5** Large files: check the publisher's signature, then the checksum
- [ ] **M.6** Write the transfer disk and seal it
- [ ] **M.7** Inspect on import01 before anything enters
- [ ] **M.8** Publish to the mirror and install from it

## Phase 2 · PXE / MAAS / Ubuntu (0 / 13)
- [ ] **2.1** Bootstrap mgmt01 from a verified ISO
- [ ] **2.2** Carry provisioning and OS management on NIC1
- [ ] **2.3** Install and initialise MAAS
- [ ] **2.4** Images, SSH key and DHCP on VLAN 40
- [ ] **2.5** Enlist gpu01 by network boot
- [ ] **2.6** Commission: test and inventory the hardware
- [ ] **2.7** Choose the disks before installing
- [ ] **2.8** Deploy Ubuntu 24.04 with minimal cloud-init
- [ ] **2.9** First SSH login and post-install checks
- [ ] **2.10** The other four servers through MAAS
- [ ] **2.11** Names: one table, one resolver
- [ ] **2.12** Three service VMs on mgmt01
- [ ] **Gate 2** Provisioning acceptance

## Phase 3 · Ansible baseline (0 / 14)
- [ ] **3.1** Prepare the Ansible controller
- [ ] **3.2** Get the configuration from Git
- [ ] **3.3** Trusted host keys and the automation account
- [ ] **3.4** Test the connection before changing anything
- [ ] **3.5** Read the baseline and check its syntax
- [ ] **3.6** Canary: dry run, real run, verify
- [ ] **3.7** Rolling run on all servers, then run it again
- [ ] **3.8** Logs, audit rules, patch policy, metrics
- [ ] **3.9** Recovery path and negative tests
- [ ] **3.10** Identity: install the FreeIPA server
- [ ] **3.11** Join every server to the domain
- [ ] **3.12** Who may log in where: HBAC and sudo rules
- [ ] **3.13** Metrics: Prometheus and Grafana on portal01
- [ ] **Gate 3** Baseline acceptance

## Phase 4 · GPU, Slurm, storage (0 / 11)
- [ ] **4.1** Look at the hardware before installing a driver
- [ ] **4.2** Install the approved driver on the canary
- [ ] **4.3** Roll the driver out to the other GPU nodes
- [ ] **4.4** Container runtime with GPU access
- [ ] **4.5** Slurm controller and compute daemons
- [ ] **4.6** Run a job as a researcher
- [ ] **4.7** Data disks: a ZFS pool for shared data, RAID0 for local scratch
- [ ] **4.8** Inside the data server: pool, datasets, quota, snapshots, scrub
- [ ] **4.9** Shared storage for datasets and models
- [ ] **4.10** Prove the whole stack, layer by layer
- [ ] **Gate 4** Workload acceptance

## Phase 5 · Infrastructure verification (0 / 8)
- [ ] **5.1** Install the test tools and read the BMC health
- [ ] **5.2** CPU and memory burn-in on the canary
- [ ] **5.3** Disk health and read performance
- [ ] **5.4** GPU diagnostics under load
- [ ] **5.5** Network speed and a multi-GPU test
- [ ] **5.6** Run the whole suite on every server
- [ ] **5.7** Acceptance report
- [ ] **Gate 5** Infrastructure verification

## Phase 6 · Security acceptance & handover (0 / 10)
- [ ] **6.1** Test identities, accounts and a quota
- [ ] **6.2** Negative tests: network and login
- [ ] **6.3** Positive tests: what must keep working
- [ ] **6.4** Data isolation and quota
- [ ] **6.5** Catch a change made outside Git
- [ ] **6.6** A change, the proper way
- [ ] **6.7** Restore from backup
- [ ] **6.8** Evidence and handover documents
- [ ] **6.9** Remote access: the WireGuard gateway
- [ ] **Gate 6** Production acceptance

## Phase 7 · Onboarding & access (0 / 13)
- [ ] **7.1** Four roles, four sets of rights
- [ ] **7.2** A new project: registered by the custodian, built by the admin
- [ ] **7.3** A researcher asks for access
- [ ] **7.4** Approval, provisioning, first read
- [ ] **7.5** Bring models and containers in from outside
- [ ] **7.6** Take access away, and review the trail
- [ ] **7.7** Issue remote access: token, key, peer
- [ ] **7.8** Take remote access away
- [ ] **7.9** A web portal for researchers: Open OnDemand
- [ ] **7.10** Notebooks as Slurm jobs: install JupyterHub
- [ ] **7.11** Share one folder with one collaborator: POSIX ACLs on the project share
- [ ] **7.12** A certificate the directory issues and renews: certmonger
- [ ] **Gate 7** Access control acceptance

## Phase 8 · Research workloads (0 / 12)
- [ ] **8.1** The researcher workspace
- [ ] **8.2** First contact: a container, a GPU, an interactive shell
- [ ] **8.3** Batch inference: embed the product manuals as a job array
- [ ] **8.4** Training: LoRA fine-tune on two GPUs
- [ ] **8.5** Training hands-on: a defect spotter on one GPU
- [ ] **8.6** Two GPUs, a time limit, and resume
- [ ] **8.7** Multi-GPU demo, watched from every side
- [ ] **8.8** Serving: a model behind the internal gateway
- [ ] **8.9** Interactive work: a notebook through the scheduler
- [ ] **8.10** What did I use?
- [ ] **8.11** The same work from a browser
- [ ] **Gate 8** Workload acceptance

## Phase 9 · Audit (0 / 8)
- [ ] **9.1** Usage against allocation
- [ ] **9.2** Logins and privileged sessions
- [ ] **9.3** Who tried to read what
- [ ] **9.4** What tried to leave, and the proper way out
- [ ] **9.5** What changed outside Git, and who did it
- [ ] **9.6** Review the grants, test the restore
- [ ] **9.7** The audit report
- [ ] **Gate 9** Audit sign-off

## Track F · GPU fabric and multi-node training (0 / 10)
- [ ] **F.1** A second network for the GPUs: cables and host settings
- [ ] **F.2** Switch ports: VLAN 60 and jumbo frames, then measure
- [ ] **F.3** Lossless: priority flow control and congestion marking
- [ ] **F.4** Slurm across nodes: a partition, an account, a first job on 16 GPUs
- [ ] **F.5** ViT on one, two and four nodes: what scaling really gives
- [ ] **F.6** One port without flow control: find it from the numbers
- [ ] **F.7** Profile first, then LoRA on four nodes
- [ ] **F.8** A job longer than its time limit: checkpoint, requeue, resume
- [ ] **F.9** When the big job arrives: preemption between partitions
- [ ] **F.10** Keep the record: MLflow and TensorBoard as services

## Track S · One machine, for real (0 / 11)
- [ ] **S.1** Know the machine, choose the versions
- [ ] **S.2** The kit: one playbook, run locally
- [ ] **S.3** GPU driver: signed modules, one reboot
- [ ] **S.4** Docker, and GPUs inside containers
- [ ] **S.5** Monitoring as a Compose project
- [ ] **S.6** Several people, one machine, nobody root
- [ ] **S.7** A shared project folder: groups, modes, ACLs
- [ ] **S.8** sudo for one command, not for everything
- [ ] **S.9** HTTPS for Grafana: your own CA, one certificate, three checks
- [ ] **S.10** Benchmarks: is it healthy, and how to use it well
- [ ] **S.11** Run it again: repeatable, self-repairing, survives a reboot

## Track D · Day two: incidents, worked through (0 / 13)
- [ ] **D.1** Diagnose: a GPU falls off the bus (gpu03)
- [ ] **D.2** Fix: drain gpu03, replace the GPU, verify, resume
- [ ] **D.3** Diagnose: a memory module corrects errors (gpu02)
- [ ] **D.4** Diagnose: a worn NVMe drive (gpu04)
- [ ] **D.5** Fix: drain gpu02, replace the memory module, verify, resume
- [ ] **D.6** Fix: drain gpu04, replace the NVMe drive, verify, resume
- [ ] **D.7** Diagnose: one node has a different MUNGE key (gpu03)
- [ ] **D.8** Fix: copy the MUNGE key again, resume gpu03
- [ ] **D.9** Diagnose: Secure Boot refuses the driver module (gpu01)
- [ ] **D.10** Fix: enrol the site key, reboot, run the play again
- [ ] **D.11** Diagnose: a certificate without the BMC's address
- [ ] **D.12** Fix: a new certificate with the address in its SAN
- [ ] **D.13** Ticket 8, worked through: the baseline will not start

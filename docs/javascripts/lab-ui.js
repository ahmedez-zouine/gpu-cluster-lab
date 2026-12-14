/* GPU Cluster Lab - lightweight progressive enhancements
   Works with Zensical instant navigation (document$) and standard page loads. */
(() => {
  "use strict";

  const VLANS = {
    "10": {
      id: "10",
      name: "BMC_OOB",
      subnet: "10.10.0.0/24",
      gateway: "10.10.0.1",
      role: "Out-of-band BMC web console and Redfish API (HTTPS 443). No DHCP.",
      ports: "Eth1/1, 1/4, 1/7, 1/10, 1/13, 1/16, 1/47",
      allow: "sre-laptop & MAAS controller -> TCP 443",
      deny: "VLAN 30 researchers -> Any (blocked by RESEARCH_IN ACL)",
      nodes: ["laptop", "mgmt01", "storage01", "gpu01", "gpu02", "gpu03", "gpu04"],
    },
    "20": {
      id: "20",
      name: "OS_MANAGEMENT",
      subnet: "10.20.0.0/24",
      gateway: "10.20.0.1",
      role: "OS SSH, Ansible automation, FreeIPA identity, Slurm RPC, DNS (.53), NTP (.123), syslog (.60).",
      ports: "NIC1 tagged trunk across all 6 servers (Phase 2)",
      allow: "Ansible controller -> TCP 22; Compute -> DNS 53, NTP 123",
      deny: "VLAN 30 direct SSH -> Any; Compute -> direct Internet",
      nodes: ["mgmt01", "storage01", "gpu01", "gpu02", "gpu03", "gpu04"],
    },
    "30": {
      id: "30",
      name: "DATA_NETWORK",
      subnet: "10.30.0.0/24",
      gateway: "10.30.0.1",
      role: "Researcher workstations, Open OnDemand, JupyterHub, serving endpoints and project access.",
      ports: "Eth1/3, 1/6, 1/9, 1/12, 1/15, 1/18, 1/40",
      allow: "Researchers -> portal01, JupyterHub, approved inference APIs",
      deny: "Researchers -> VLAN 10 BMC & VLAN 20 OS SSH",
      nodes: ["ws", "mgmt01", "storage01", "gpu01", "gpu02", "gpu03", "gpu04"],
    },
    "40": {
      id: "40",
      name: "PROVISIONING",
      subnet: "10.40.0.0/24",
      gateway: "10.40.0.1",
      role: "Bare-metal PXE boot, DHCP, TFTP and Ubuntu 24.04 deployment managed exclusively by MAAS.",
      ports: "Eth1/2, 1/5, 1/8, 1/11, 1/14, 1/17 (native VLAN on NIC1)",
      allow: "PXE nodes -> mgmt01 MAAS (DHCP snooping trust on Eth1/17)",
      deny: "All other VLANs -> Any (default deny)",
      nodes: ["mgmt01", "storage01", "gpu01", "gpu02", "gpu03", "gpu04"],
    },
    "50": {
      id: "50",
      name: "STORAGE",
      subnet: "10.50.0.0/24",
      gateway: "10.50.0.1",
      role: "Dedicated backend network for ZFS shared datasets, model checkpoints and NFS mounts.",
      ports: "storage01 (.31) <-> gpu01-04 (.11-.14) & mgmt01 (.41)",
      allow: "Compute & mgmt -> storage01 backend shares",
      deny: "External / researcher direct storage backend access",
      nodes: ["mgmt01", "storage01", "gpu01", "gpu02", "gpu03", "gpu04"],
    },
    "60": {
      id: "60",
      name: "GPU_FABRIC",
      subnet: "10.60.0.0/24",
      gateway: "10.60.0.1",
      role: "Dedicated lossless RoCE multi-node training interconnect with MTU 9000, PFC and ECN.",
      ports: "Dedicated fabric NICs on gpu01-gpu04 (Track F)",
      allow: "gpu01-gpu04 East-West collective traffic (NCCL / all-reduce)",
      deny: "Non-GPU hosts and external routing",
      nodes: ["gpu01", "gpu02", "gpu03", "gpu04"],
    },
  };

  function initRoadmap() {
    const root = document.querySelector("[data-roadmap-root]");
    if (!root || root.dataset.bound === "1") return;
    root.dataset.bound = "1";

    const rows = Array.from(root.querySelectorAll(".g-row"));
    const filterBtns = Array.from(root.querySelectorAll("[data-roadmap-filter]"));
    const readout = root.querySelector("[data-port-readout]");
    const defaultReadout = readout ? readout.textContent : "";

    function applyFilter(kind) {
      filterBtns.forEach((btn) => {
        const active = btn.dataset.roadmapFilter === kind;
        btn.setAttribute("aria-pressed", String(active));
        btn.classList.toggle("is-active", active);
      });
      rows.forEach((row) => {
        const group = row.dataset.group || "";
        const state = row.dataset.state || "";
        let show = true;
        if (kind === "phase") show = group === "phase";
        else if (kind === "track") show = group === "track";
        else if (kind === "done") show = state === "done";
        else if (kind === "active") show = state === "active";
        row.hidden = !show;
      });
    }

    filterBtns.forEach((btn) => {
      btn.addEventListener("click", () => applyFilter(btn.dataset.roadmapFilter || "all"));
    });

    if (readout) {
      root.addEventListener("mouseover", (e) => {
        const port = e.target.closest(".g-port");
        if (!port) return;
        const step = port.dataset.step || port.getAttribute("title") || "";
        const isDone = port.classList.contains("on");
        const isNext = port.classList.contains("next");
        const status = isDone ? "Done" : isNext ? "Next" : "To do";
        readout.textContent = `${step} · ${status}`;
        readout.dataset.state = isDone ? "done" : isNext ? "next" : "todo";
      });
      root.addEventListener("mouseleave", () => {
        readout.textContent = defaultReadout;
        delete readout.dataset.state;
      });
    }
  }

  function initVlanInspector() {
    const box = document.querySelector("[data-vlan-inspector]");
    if (!box || box.dataset.bound === "1") return;
    box.dataset.bound = "1";

    const tabs = Array.from(box.querySelectorAll("[data-vlan-btn]"));
    const nodes = Array.from(box.querySelectorAll("[data-node]"));
    const elId = box.querySelector("[data-v-id]");
    const elName = box.querySelector("[data-v-name]");
    const elSubnet = box.querySelector("[data-v-subnet]");
    const elGw = box.querySelector("[data-v-gw]");
    const elRole = box.querySelector("[data-v-role]");
    const elPorts = box.querySelector("[data-v-ports]");
    const elAllow = box.querySelector("[data-v-allow]");
    const elDeny = box.querySelector("[data-v-deny]");

    function select(vlanId) {
      const v = VLANS[vlanId];
      if (!v) return;
      tabs.forEach((btn) => {
        const on = btn.dataset.vlanBtn === vlanId;
        btn.setAttribute("aria-selected", String(on));
        btn.classList.toggle("is-active", on);
      });
      if (elId) elId.textContent = `VLAN ${v.id}`;
      if (elName) elName.textContent = v.name;
      if (elSubnet) elSubnet.textContent = v.subnet;
      if (elGw) elGw.textContent = `gw ${v.gateway}`;
      if (elRole) elRole.textContent = v.role;
      if (elPorts) elPorts.textContent = v.ports;
      if (elAllow) elAllow.textContent = v.allow;
      if (elDeny) elDeny.textContent = v.deny;

      const activeSet = new Set(v.nodes);
      nodes.forEach((el) => {
        const hit = activeSet.has(el.dataset.node);
        el.classList.toggle("is-lit", hit);
        el.setAttribute("data-lit", hit ? "true" : "false");
      });
    }

    tabs.forEach((btn, idx) => {
      btn.addEventListener("click", () => select(btn.dataset.vlanBtn));
      btn.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault();
        const next = (idx + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
        tabs[next].focus();
        select(tabs[next].dataset.vlanBtn);
      });
    });

    select("10");
  }

  function initProgressFilter() {
    const marker = document.querySelector("[data-progress-page]");
    const root = marker ? marker.closest(".md-content") || document : null;
    if (!root || marker.dataset.bound === "1") return;
    marker.dataset.bound = "1";

    const statusBtns = Array.from(root.querySelectorAll("[data-progress-filter]"));
    const emptyEl = root.querySelector("[data-progress-empty]");
    const blocks = Array.from(root.querySelectorAll("[data-sec-block]"));
    const groupHeads = {
      phase: root.querySelector("#core-phases"),
      track: root.querySelector("#side-tracks"),
    };

    let currentStatus = "all";

    function update() {
      let visible = 0;
      const groupVisible = { phase: 0, track: 0 };

      blocks.forEach((block) => {
        const group = block.dataset.group || "phase";
        const steps = Array.from(block.querySelectorAll("[data-step-item]"));
        let secVisible = 0;

        steps.forEach((el) => {
          const isDone = el.dataset.done === "1";
          const show =
            currentStatus === "all" ||
            (currentStatus === "done" && isDone) ||
            (currentStatus === "todo" && !isDone);
          el.hidden = !show;
          if (show) {
            secVisible += 1;
            visible += 1;
            groupVisible[group] = (groupVisible[group] || 0) + 1;
          }
        });

        const hideSec = secVisible === 0;
        block.hidden = hideSec;
        const heading = block.previousElementSibling;
        if (heading && heading.tagName === "H3") {
          heading.hidden = hideSec;
        }
      });

      Object.keys(groupHeads).forEach((group) => {
        const h2 = groupHeads[group];
        if (h2) h2.hidden = (groupVisible[group] || 0) === 0;
      });

      if (emptyEl) {
        emptyEl.hidden = visible > 0;
      }
    }

    statusBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        currentStatus = btn.dataset.progressFilter || "all";
        statusBtns.forEach((b) => {
          const active = b === btn;
          b.setAttribute("aria-pressed", String(active));
          b.classList.toggle("is-active", active);
        });
        update();
      });
    });

    update();
  }

  function initReadingBar() {
    const existing = document.getElementById("gcl-reading-bar");
    const isContentPage = /\/(phases|tracks)\//.test(window.location.pathname);

    if (!isContentPage) {
      if (existing) existing.remove();
      return;
    }
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      if (existing) existing.remove();
      return;
    }

    let bar = existing;
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "gcl-reading-bar";
      bar.className = "g-readbar";
      bar.setAttribute("aria-hidden", "true");
      document.body.appendChild(bar);
    }

    let raf = 0;
    const render = () => {
      raf = 0;
      const doc = document.documentElement;
      const max = doc.scrollHeight - doc.clientHeight;
      const ratio = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
      bar.style.transform = `scaleX(${ratio.toFixed(4)})`;
    };

    const onScroll = () => {
      if (!raf) raf = window.requestAnimationFrame(render);
    };

    if (!window.__gclReadBarBound) {
      window.__gclReadBarBound = true;
      window.addEventListener("scroll", onScroll, { passive: true });
      window.addEventListener("resize", onScroll, { passive: true });
    }
    render();
  }

  function enforceLightPalette() {
    if (document.body) {
      document.body.setAttribute("data-md-color-scheme", "default");
    }
    try {
      for (let i = localStorage.length - 1; i >= 0; i -= 1) {
        const k = localStorage.key(i);
        if (k && k.endsWith(".__palette")) {
          localStorage.removeItem(k);
        }
      }
    } catch (_) {
      // Ignore storage access restrictions
    }
  }

  function initVisitorMapResize() {
    if (window.__gclMapResizeBound) return;
    window.__gclMapResizeBound = true;
    window.addEventListener("message", (e) => {
      if (e.origin !== window.location.origin) return;
      if (!e.data || e.data.type !== "gcl-visitor-map-height") return;
      const frame = document.querySelector(".g-visitors-frame");
      const h = Number(e.data.height);
      if (frame && Number.isFinite(h) && h >= 80 && h <= 800) {
        frame.style.height = `${h + 8}px`;
      }
    });
  }

  function initHeaderSponsor() {
    if (document.getElementById("gcl-nav-sponsor")) return;
    const header = document.querySelector(".md-header__inner");
    if (!header) return;
    const link = document.createElement("a");
    link.id = "gcl-nav-sponsor";
    link.className = "g-nav-sponsor";
    link.href = "https://www.buymeacoffee.com/ahmed.ezzouine";
    link.target = "_blank";
    link.rel = "noopener";
    link.title = "Buy me a coffee";
    const img = document.createElement("img");
    img.src =
      "https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=%F0%9F%8D%BE&slug=ahmed.ezzouine&button_colour=5F7FFF&font_colour=ffffff&font_family=Inter&outline_colour=000000&coffee_colour=FFDD00";
    img.alt = "Buy me a coffee";
    img.loading = "eager";
    link.appendChild(img);
    header.appendChild(link);
  }

  function refineBmcIcon() {
    const img = document.querySelector("#bmc-wbtn img");
    if (!img || img.dataset.customIcon === "1") return Boolean(img);
    img.dataset.customIcon = "1";
    img.src =
      "data:image/svg+xml;utf8," +
      encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="#ffffff">' +
          '<path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/>' +
          "</svg>"
      );
    img.alt = "Sponsor";
    return true;
  }

  function initBmcWidget() {
    if (window.__gclBmcLoaded || document.getElementById("bmc-wbtn")) {
      refineBmcIcon();
      return;
    }
    window.__gclBmcLoaded = true;
    const obs = new MutationObserver(() => {
      if (refineBmcIcon()) obs.disconnect();
    });
    obs.observe(document.body, { childList: true, subtree: true });
    setTimeout(() => obs.disconnect(), 10000);
    const s = document.createElement("script");
    s.dataset.name = "BMC-Widget";
    s.dataset.cfasync = "false";
    s.src = "https://cdnjs.buymeacoffee.com/1.0.0/widget.prod.min.js";
    s.dataset.id = "ahmed.ezzouine";
    s.dataset.description = "Support me on Buy me a coffee!";
    s.dataset.message = "";
    s.dataset.color = "#5F7FFF";
    s.dataset.position = "Right";
    s.dataset.x_margin = "18";
    s.dataset.y_margin = "18";
    s.async = true;
    s.onload = () => {
      if (!document.getElementById("bmc-wbtn")) {
        window.dispatchEvent(new Event("DOMContentLoaded"));
      }
      refineBmcIcon();
    };
    document.body.appendChild(s);
  }

  function boot() {
    enforceLightPalette();
    initHeaderSponsor();
    initBmcWidget();
    initRoadmap();
    initVlanInspector();
    initProgressFilter();
    initReadingBar();
    initVisitorMapResize();
  }

  if (window.document$ && typeof window.document$.subscribe === "function") {
    window.document$.subscribe(boot);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

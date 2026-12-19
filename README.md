# Dingwall Homelab — Infrastructure as Code

![Proxmox](https://img.shields.io/badge/Proxmox_VE-3--node_cluster-E57000?logo=proxmox&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-20%2B_services-2496ED?logo=docker&logoColor=white)
![ZFS](https://img.shields.io/badge/ZFS-mirrored_pools-2CA5E0)
![Cloudflare](https://img.shields.io/badge/Cloudflare-Zero_Trust-F38020?logo=cloudflare&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)
[![ci](https://github.com/nrd81/homelab-infra/actions/workflows/ci.yml/badge.svg)](https://github.com/nrd81/homelab-infra/actions/workflows/ci.yml)

Self-hosted infrastructure on a multi-node Proxmox cluster, managed as code. Every external service sits behind Cloudflare Tunnel with zero-trust access — **no open firewall ports, anywhere**. This repo is the IaC layer: the compose stack, config templates, and the design decisions behind them.

> **Why this repo exists:** I'm an operations manager transitioning into data analytics. This homelab is where I practice production discipline — version control, idempotent automation, incident post-mortems, and documentation — on infrastructure I actually depend on. It's not meant to be cloned and run as-is, but the patterns may be useful if you're building something similar.

## Highlights

- **Zero-trust ingress** — Cloudflare Tunnel + Access policies per service; email OTP for sensitive apps; split-DNS via Pi-hole for LAN-fast internal routing
- **VPN-isolated download pipeline** — Gluetun network namespace wraps the entire torrent stack; if the VPN drops, downloads stop (kill-switch by architecture, not by rule)
- **Data integrity as a practice** — mirrored ZFS pools, scheduled scrubs, snapshot-before-change protocol, and a tested recovery runbook (survived a real corruption event: 15 permanent errors traced, quarantined, and re-acquired with zero library impact)
- **Power-failure resilience** — UPS with NUT-driven clean shutdown, BIOS restore-on-AC, and a drill-proven unattended self-boot after outage
- **Self-healing services** — health checks + a resurrector pattern, with hard-won rules about healthcheck design (always `127.0.0.1`, never trust a failing check before checking the check)

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                  Cloudflare Tunnel                   │
│             *.thedingwalls.com (Access)              │
└──────────────────────┬──────────────────────────────┘
                       │  (no inbound ports)
┌──────────────────────▼──────────────────────────────┐
│                Proxmox VE Cluster                    │
│                                                      │
│  ┌──────────┐   ┌───────────┐   ┌──────────┐        │
│  │pve-ugreen│   │pve-beelink│   │pve-lenovo│        │
│  │ ZFS vault│   │ HAOS VM   │   │ util LXCs│        │
│  └────┬─────┘   └───────────┘   └──────────┘        │
│       │ VirtIO-FS                                    │
│  ┌────▼──────────────────┐                           │
│  │   srv-media-stack VM  │                           │
│  │  Docker Compose stack │                           │
│  │  (20+ services, one   │                           │
│  │   file, one command)  │                           │
│  └───────────────────────┘                           │
└──────────────────────────────────────────────────────┘
```

## Services

| Category | Services | Purpose |
|----------|----------|---------|
| **Media** | Jellyfin, Jellyseerr | Media server & request management |
| **Automation** | Radarr, Sonarr, Lidarr | Library automation |
| **Downloads** | qBittorrent, Gluetun (VPN), Jackett, FlareSolverr | Isolated download pipeline |
| **Photos** | Immich | Self-hosted photo backup & ML search |
| **Smart Home** | Home Assistant, Ecobee, Hue, Sonos | Automation & family dashboard |
| **Network** | Pi-hole, Cloudflare Tunnel, Tinyproxy | DNS, zero-trust ingress, proxying |
| **Infrastructure** | Proxmox VE, ZFS, VirtIO-FS, NUT | Hypervisor, storage, file sharing, UPS |

## Tech Stack

- **Hypervisor:** Proxmox VE, 3-node cluster
- **Storage:** Mirrored ZFS pools, scheduled scrubs, snapshot-gated changes
- **Containers:** Docker Compose v2, single stack, UID/GID-standardized
- **Networking:** Cloudflare Tunnel + Access (zero-trust), Pi-hole split-DNS
- **Host↔VM sharing:** VirtIO-FS
- **Resilience:** NUT (UPS), systemd `Restart=always` units, ntfy push alerting

## Key Design Decisions

**One compose file.** A single `docker compose up -d` brings up the entire stack. Service dependencies (VPN → download clients → indexers) are expressed with `depends_on`, `network_mode`, and health checks — the dependency graph lives in code, not in my head.

**Cloudflare Tunnel over a reverse proxy.** Zero open ports. Per-service access policies. OTP auth for admin surfaces. No certificate management. The tradeoff — a cloud dependency for ingress — is acceptable for a homelab; LAN access survives an internet outage via split-DNS.

**ZFS everywhere it matters.** Checksumming caught real silent corruption; snapshots have rolled back real mistakes. The pool layout is deliberately boring: mirrors, not RAIDZ, for simple expansion and fast resilver.

**Hardlink-compatible storage layout.** Torrent and media directories share one ZFS dataset, so completed downloads hardlink into the library instantly — no copy, no double disk usage, seeding continues.

**Secrets never touch git.** All credentials flow through `.env` (gitignored) and Docker secrets. The `.gitignore` here blocks entire classes of leak (`*token*`, `*secret*`, `*.json` except manifests). Docs use a `[REDACTED-*]` convention.

## Operational Discipline

The practices that keep this maintainable by one person:

1. **Diagnose before fixing** — every incident starts with a single diagnostic block that gathers all state; no guess-and-chain fixes
2. **Idempotent changes only** — every command safe to run twice; check-before-create
3. **Verify every change** — a change without a verification command is incomplete
4. **Snapshot before risk** — ZFS/Proxmox snapshot before anything stateful, with a declared rollback tier
5. **Write it down** — incidents become runbooks; sessions end with handoff docs (kept in a private companion repo)

## Repo Structure

```
homelab-infra/
├── README.md
├── LICENSE
├── .gitignore
├── .env.example              # Template: placeholder values only, checked against the compose file
├── docker-compose.yml        # Full service stack (snapshot of the live file, May 2026)
├── docs/
│   ├── architecture.md
│   └── runbooks/
│       ├── container-recovery.md
│       └── vpn-troubleshoot.md
├── configs/
│   └── cloudflare/
│       └── config.yml.example
├── tools/
│   └── check_env.py          # Fails if the template and the compose file disagree
└── .github/workflows/ci.yml  # Runs the check and `docker compose config` on every push
```

## Checks

Every push runs two things in CI:

1. `python tools/check_env.py`: every `${VARIABLE}` the compose file reads is documented in `.env.example`, and the template carries nothing the stack does not read.
2. `docker compose --env-file .env.example config`: the whole stack parses and resolves using only the template's placeholder values, which proves no secret is needed to validate it.

## Related Repos

- **[fantasy-warehouse](https://github.com/nrd81/fantasy-warehouse)** — Postgres data warehouse + API ingest pipeline that runs on this stack's `postgres-central` (data-analytics portfolio)
- **homelab-operator** *(private)* — GitOps human-in-the-loop pattern: AI proposes via PR, I approve from my phone, a deterministic script applies

## License

MIT — see [LICENSE](LICENSE). Shared for educational and portfolio purposes.

# T-Zero Enterprise & Commercial Dual-Licensing

T-Zero is 100% free and open source under **[GNU AGPL-3.0-only](LICENSE)** for individual developers, researchers, and AGPL-compatible open-source projects.

For companies, AI IDE vendors, SaaS platforms, and engineering organizations that want to embed T-Zero in proprietary products, distribute closed-source modifications, or deploy centrally across teams without AGPL-3.0 Section 13 network copyleft obligations, **Siber Akademi offers Commercial Dual-Licenses & Enterprise Plans**.

---

## Licensing & Sponsorship Tiers

| Plan | Best For | Annual Pricing | Includes |
| :--- | :--- | :--- | :--- |
| **Community (AGPL-3.0)** | Individual devs & open-source | **Free** | Full CLI, MCP Server, EnvCloak, AST Pruner, Swarm Hypervisor, VS Code Extension |
| **Team Commercial License** | Engineering teams (up to 25 seats) using proprietary SaaS/internal forks | **$1,000 / year** | Commercial AGPL-3.0 exemption, EnvCloak policy templates (`tzero env policy`), silent Intune/GPO MSI & MSIX deployment guide, priority issue SLA |
| **Enterprise / OEM SDK License** | Proprietary AI IDEs, enterprise platforms & 25+ seats | **$5,000+ / year** *(custom quote)* | Full proprietary OEM embedding rights, Rust + Python AST engine & EnvCloak brokerage integration, custom EV code-signed `.exe`/`.msix` builds (via Caphyon Advanced Installer), dedicated architecture onboarding |
| **Featured B2B Sponsor** | DevTools & AI infra brands | **$250 – $1,000 / month** | Featured banner on `README.md`, [Benchmark Hub](https://tzero-indol.vercel.app), and release notes (30,000+ downloads) |

---

## Enterprise Deployment (Windows IT / Intune / GPO)

Official Windows packages compiled with **[Advanced Installer](https://www.advancedinstaller.com/)** support unattended rollout:

```powershell
# Unattended Windows Setup EXE rollout (writes PATH & Start Menu shortcuts)
.\TZero-v12.4.2-Setup.exe /exenoui /qn

# Verify SHA-256 before rollout
(Get-FileHash .\TZero-v12.4.2-Setup.exe -Algorithm SHA256).Hash

# Lock AI agent .env access to strict block or prompt-only across workspaces
tzero env policy --mode deny   # or --mode ask
```

---

## Request a Commercial License or Sponsor Slot

- **GitHub Sponsors:** [github.com/sponsors/toprakahmetaydogmus](https://github.com/toprakahmetaydogmus)
- **Direct Commercial Inquiries:** `toprakahmetileq@gmail.com` *(Subject: `T-Zero Commercial License Inquiry`)*
- **LinkedIn:** [Toprak Ahmet Aydoğmuş](https://linkedin.com/in/toprak-ahmet-aydo%C4%9Fmu%C5%9F-60462534b/)
- **Direct Web3 / Crypto Settlement (USDT TRC-20 / ETH / BTC):** See the verified treasury addresses on [tzero-indol.vercel.app/#enterprise](https://tzero-indol.vercel.app/#enterprise)

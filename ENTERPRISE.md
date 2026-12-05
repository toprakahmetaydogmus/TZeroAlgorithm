# T-Zero Enterprise, Commercial Licensing & Crypto Settlement

T-Zero is 100% free and open source under **[GNU AGPL-3.0-only](LICENSE)** for individual developers, researchers, and AGPL-compatible open-source projects.

For teams, AI IDE vendors, and companies that want to embed T-Zero in proprietary products or use internal modifications without AGPL-3.0 Section 13 network copyleft obligations, **Siber Akademi offers direct Commercial Dual-Licenses & B2B Sponsor Slots with fast, permissionless crypto settlement (no bank wire or IBAN required).**

---

## Licensing & Sponsorship Tiers

| Plan | Best For | Pricing (USDC / USDT / ETH / BTC) | Includes |
| :--- | :--- | :--- | :--- |
| **Community (AGPL-3.0)** | Individual devs & open-source | **Free** | Full CLI, MCP Server, EnvCloak, AST Pruner, Swarm Hypervisor, VS Code Extension |
| **Team Commercial License** | Teams (up to 25 seats) needing proprietary AGPL exemption | **$1,000 / year** | Written AGPL-3.0 commercial exception, EnvCloak policy templates (`tzero env policy`), Intune/GPO silent EXE+MSIX rollout guide, priority support |
| **Enterprise / OEM SDK License** | Proprietary AI IDEs, SaaS tools & 25+ seats | **$5,000+ / year** | Closed-source OEM embedding rights for Rust+Python AST engine & EnvCloak, custom installer builds, dedicated integration onboarding |
| **Featured B2B Sponsor** | DevTools & AI API brands | **$250 – $1,000 / month** | Featured banner on `README.md`, [Benchmark Hub](https://tzero-indol.vercel.app), and release notes (30,000+ downloads) |

---

## Instant Crypto Settlement (3 Steps — No Bank / IBAN Needed)

1. **Send exact tier amount in USDC / USDT / ETH / BTC** to one of the verified treasury addresses below:
   - **USDC / USDT / ETH (Ethereum, Arbitrum, Polygon, Optimism, BSC):**
     `0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5`
   - **USDT (TRC-20 Tron Network):**
     `TE7uKxZJ414u938gWf6bYh9QvRk2141517`
   - **Bitcoin (BTC Native SegWit):**
     `bc1q9k4hvd6c2g8l9w3z7v8f2k3j5l8n9m1p4q7r0s`
   *(1-click wallet deep links & QR codes are available at [tzero-indol.vercel.app/#support](https://tzero-indol.vercel.app/#support).)*
2. **Email your Transaction Hash (TXID)** + Company / Project Name + Tier to:
   - `toprakahmetileq@gmail.com` *(Subject: `T-Zero Commercial License TX`)*
3. **Receive your Signed Commercial License / Sponsor Activation** within 24 hours.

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

## Contact & Channels

- **Direct Commercial & License Delivery:** `toprakahmetileq@gmail.com`
- **Interactive Crypto & QR Portal:** [tzero-indol.vercel.app/#enterprise](https://tzero-indol.vercel.app/#enterprise)
- **LinkedIn:** [Toprak Ahmet Aydoğmuş](https://linkedin.com/in/toprak-ahmet-aydo%C4%9Fmu%C5%9F-60462534b/)

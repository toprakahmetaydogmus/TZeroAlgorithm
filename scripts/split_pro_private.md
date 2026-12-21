# Splitting Pro Modules into a Private Repository (`TZeroAlgorithm-Pro`)

Keep `toprakahmetaydogmus/TZeroAlgorithm` **public** with only the free AGPL-3.0 core (`tzero-mcp`), while moving all Pro source code, the Rust guard crate, and the Ethereum verifier into a **private** repository so neither humans nor AI scrapers can inspect Pro IP or commit history.

## 1. Create the Private Repo

Create a new **Private** GitHub repository: `toprakahmetaydogmus/TZeroAlgorithm-Pro`.

## 2. Move Pro Sources into `TZeroAlgorithm-Pro`

```powershell
# Clone a fresh copy for the private Pro repo
git clone https://github.com/toprakahmetaydogmus/TZeroAlgorithm.git TZeroAlgorithm-Pro
cd TZeroAlgorithm-Pro

# Point origin to your private repo
git remote set-url origin https://github.com/toprakahmetaydogmus/TZeroAlgorithm-Pro.git

# Keep: api/verify-eth.ts, crates/tzero-guard/, scripts/issue_license.py,
# and all gated Pro modules:
#   tzero/tzero_proxy.py
#   tzero/tzero_hypervisor.py
#   tzero/tzero_federation.py
#   tzero/tzero_turbo.py
#   tzero/tzero_neural_cortex.py
#   tzero/tzero_agency.py
#   tzero/tzero_ci.py
#   tzero/tzero_mutation.py
#   tzero/tzero_contracts.py
#   tzero/tzero_golden.py
#   tzero/tzero_semantic_merge.py
#   tzero/tzero_bridge.py
#   tzero/tzero_budget.py
#   tzero/tzero_packer.py
#   packages/anti_rea/

git push -u origin main
```

## 3. Remove Raw Pro Sources from the Public Repo (Keep Public Core Clean)

> **Warning:** Run this only AFTER verifying `TZeroAlgorithm-Pro` is pushed and backed up.

```powershell
cd ..\TZeroAlgorithm

# Remove raw Pro files from git tracking in the public repo
git rm --cached -r `
  tzero/tzero_proxy.py `
  tzero/tzero_hypervisor.py `
  tzero/tzero_federation.py `
  tzero/tzero_turbo.py `
  tzero/tzero_neural_cortex.py `
  tzero/tzero_agency.py `
  tzero/tzero_ci.py `
  tzero/tzero_mutation.py `
  tzero/tzero_contracts.py `
  tzero/tzero_golden.py `
  tzero/tzero_semantic_merge.py `
  tzero/tzero_bridge.py `
  tzero/tzero_budget.py `
  tzero/tzero_packer.py `
  packages/anti_rea

git commit -m "chore: separate Pro source modules into private TZeroAlgorithm-Pro repository"
git push origin main
```

## 4. Build & Publish Stripped Artifacts Only from `TZeroAlgorithm-Pro`

- **PyPI (`tzero-pro`):** `maturin build --release --features python --strip` (binary `.so`/`.pyd` wheels only).
- **npm (`@tzero/pro`):** `cargo build --release --target wasm32-unknown-unknown` (`"license": "UNLICENSED"`).
- **VS Code / Open VSX (`siber-akademi.tzero-vscode`):** `npx @vscode/vsce package --no-dependencies` (thin UI shell only).
- **Vercel (`api/verify-eth.ts`):** Deploy from the private repo with `ED25519_PRIVATE_KEY`, `KV_REST_API_URL`, `KV_REST_API_TOKEN`, `BASE_RPC_URL`, `ARBITRUM_RPC_URL`, `ETH_RPC_URL`.

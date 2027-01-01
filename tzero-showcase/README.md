# T-Zero Showcase (Remotion Launch & Architecture Video)

Programmatic 60fps launch and telemetry showcase for **TZeroAlgorithm** built with [Remotion](https://www.remotion.dev/).

## Scenes (`src/scenes/`)

1. **`IntroScene.tsx`** — T-Zero v12.5.x brand reveal & context reduction hook
2. **`NineStarsHookScene.tsx`** — Developer adoption & community traction hook
3. **`CausalHudScene.tsx`** — AST dependency graph & blast-radius visualization
4. **`McpGridScene.tsx`** — Local MCP tools & Zero-Leak security guard overview
5. **`MetricsScene.tsx`** — Token reduction & latency benchmark metrics
6. **`RoiOutroScene.tsx`** — Pro tiers (`$10/1m`, `$28/3m`, `$110/1y`) & call-to-action

## Quick Start

```bash
cd tzero-showcase
npm install
npm run dev
```

## Render Output Video

```bash
npx remotion render src/index.ts TZeroShowcase out/tzero-showcase.mp4
```

Or run the Python helper:

```bash
python generate_promo.py
```

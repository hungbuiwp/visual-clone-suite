---
name: clone-evidence-engine
description: Builds an immutable, machine-readable reference model before clone implementation. Use for live-site, Figma, screenshot, responsive and interactive cloning to capture reference provenance, section contracts, assets, fonts, states, breakpoints and baseline hashes before Flatsome construction and QA.
---

# Clone Evidence Engine V10

V10 separates **reference truth** from **implementation**.

The agent must not begin pixel-fixing from memory or from a single screenshot when stronger
evidence is available.

## Core pipeline

```text
SOURCE
→ acquire evidence
→ lock reference
→ section contracts
→ asset/state/breakpoint/font matrices
→ implementation plan
→ build
→ DEV evidence
→ contract diff
→ visual QA
→ repair
→ PASS certificate bound to evidence
```

## Source adapters

Use the strongest available source:

```text
live site  → DOM + computed CSS + matched CSS + ARIA + geometry + assets + state
Figma      → rendered frame + node geometry + styled text + assets + component/state metadata
screenshot → pixels + visible geometry + OCR-free text reading where possible + user annotations
```

Never invent evidence unavailable from the source.

## Reference immutability

Once the baseline is approved/captured:

```text
reference files
→ SHA-256 lock
→ immutable during repair
```

Never update reference screenshots/contracts merely because DEV fails.

## Required V10 contract domains

Every critical section should explicitly represent:

- source/provenance;
- viewport and environment;
- root geometry;
- semantic inventory;
- typography runs;
- assets and crops;
- repeated-item inventory/order;
- interaction state;
- responsive/breakpoint behavior;
- CSS evidence when source is live;
- known volatile regions;
- confidence / unknowns.

Unknown is valid. Guessing is not.

## Progressive references

- `references/01-section-contract-v10.md`
- `references/02-reference-lock-v10.md`
- `references/03-breakpoint-state-matrix-v10.md`
- `references/04-assets-contact-sheet-v10.md`
- `references/05-font-ground-truth-v10.md`
- `references/06-interaction-contract-v10.md`
- `references/07-route-template-matrix-v10.md`
- `references/08-source-adapters-v10.md`
- `references/09-repair-ownership-v10.md`
- `references/10-evidence-confidence-v10.md`
- `references/11-css-used-extraction-engine.md`

## Completion

Evidence collection itself does not authorize PASS.

Final completion still belongs to `visual-qa-autofix` and its deterministic gatekeeper.

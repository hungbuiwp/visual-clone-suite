# Visual Clone Suite — Antigravity Plugin

Version: **11.9.0**

QA goal: detect → fix → detect again → fix, until REF and DEV cannot be told apart by eye
(not 100% pixels — fonts and sources differ — but no visible difference). See `docs/OVERVIEW.md`.

## V11 — Section Parity Engine (read this first)

Parity between a REF section (live site / Figma / screenshot) and a DEV Flatsome section is
measured by ONE command and certified by ONE gatekeeper:

```powershell
$VQA="$env:USERPROFILE\.gemini\config\plugins\visual-clone-suite\skills\visual-qa-autofix\scripts"
python "$VQA\section_parity.py" --ref-url <ref> --ref-selector <sel> --dev-url <http://site.local/...> --dev-selector .clone-x --out .visual-clone\qa\x [--fix]
python "$VQA\gatekeeper.py" --reports .visual-clone\qa --out .visual-clone\qa
python "$VQA\page_parity.py" --ref-url <ref> --ref-root main --dev-url <dev> --out .visual-clone\qa\home [--fix]   # whole page, with memory
python "$VQA\run_selftest_v11.py"     # 33 checks: detection, hover, responsive sweep, quality gate, masking, UX hygiene auto-fix, verified fixing, anti-forgery
python "$VQA\run_selftest_page.py"    # 7 checks: section pairing, missing section, stall detection, page fix loop
python "$VQA\image_diff.py" --ref ref.png --dev dev.png --out .visual-clone\qa\triage   # any two screenshots
python "$VQA\css_used.py" --url <url> --selector <sel> --out section-used.css    # CSS used by a section (+ winning rules)
python "$VQA\run_mutation_sweep.py"   # QA of the QA: 72 visible defects x 2 capture conditions + multi-defect pages
python "$VQA\run_selftest_imagediff.py"   # 29 subtle diffs FAIL, 5 invisible PASS, 18 real corpus FAIL, image fix loop
```

- detects: missing/extra elements, text, wrong image/icon, geometry (±2px), typography
  (size/weight/family/line-height/letter-spacing/case/colour/wrap), paint (background,
  border, radius, shadow, opacity, object-fit, pseudo-element icons), ARIA state, raster
  regions (shift-tolerant) mapped to DOM nodes, overflow, broken images;
- fixes: per-node CSS from measured REF values, injection-verified on DEV, `!important`
  only when needed, harmful batches reverted, redundant rules pruned, repeated items
  collapsed, Flatsome breakpoints, Flatsome owner (`[section]`, `[col]`…) suggested;
- certifies: PASS recomputed from SHA-256-locked evidence; hand-written or preview results rejected.

Requirements: Python 3.10+, `pip install playwright opencv-python numpy pillow`, and either
`python -m playwright install chromium` or a system Chrome/Edge (auto-detected).

## V11.1 — REF → Flatsome UX Builder converter

```powershell
$FA="$env:USERPROFILE\.gemini\config\plugins\visual-clone-suite\skills\flatsome-architect\scripts"
python "$FA\ref_to_flatsome.py" analyze --ref-url <ref> --ref-selector main --split-sections --out .visual-clone\convert\home
python "$FA\lint_ux_builder.py" --file .visual-clone\convert\home\ux-builder.txt --blueprint .visual-clone\convert\home\blueprint.json
python "$FA\run_selftest_convert.py"   # 21 checks
```

Native structure is generated, not hand-typed: Section per band, Row/Col spans (+mobile),
Icon Box, Image Box, Button, Banner + Text Box, Stack, Accordion, Tabs, Slider, Follow,
blog_posts / ux_products. Screenshot/Figma: write `blueprint.json` and run `emit`.
The linter rejects raw DIV, nested sections, hand-built cards and missing native elements.


The plugin is intentionally split into compact Skills plus on-demand references. Project-specific
facts stay inside each project; only reusable cloning, Flatsome and QA knowledge belongs here.

## Core architecture

```text
clone-orchestrator
    ↓
flatsome-ux-builder
    ↓
build with native Flatsome architecture first
    ↓
visual-qa-autofix
    ↓
capture → detect → localize → diagnose → fix → recapture → re-test
    ↓
deterministic gatekeeper
    ↓
PASS certificate
```

## What changed in 8.2

QA was re-audited against Playwright visual/snapshot tooling, Pixelmatch, BackstopJS,
Storybook visual-testing guidance, browser DOM geometry APIs, Figma styled text ranges,
and the accumulated real false-PASS screenshot corpus.

Flatsome was re-audited against the official UX Themes documentation collection and the
provided Flatsome 3.20.9 archive metadata.

The important 8.2 changes are:

- capture determinism is a required gate, not an implementation detail;
- same-dimension and exact-section capture are mandatory;
- global metrics are supplemented with dense-window diff, foreground, local, topology,
  semantic, text-run, ARIA/state and micro-component checks;
- small but critical controls can independently fail a section;
- repeated item groups are checked item-by-item and in order;
- QA failures are mapped to repair classes and Flatsome-native repair targets;
- CSS patching escalates to markup/component rebuild when architecture is wrong;
- all real known false-PASS samples are retained as a regression corpus;
- the clone is not complete until the gatekeeper creates `qa-pass-certificate.json`.

## Skills

```text
skills/
├─ clone-orchestrator
├─ flatsome-ux-builder
├─ visual-qa-autofix
└─ qa-case-updater
```

## Install

Copy the folder to:

```text
C:\Users\<USER>\.gemini\config\plugins\visual-clone-suite
```

Restart/reload Antigravity after replacing an older version.

## Normal prompt

```text
Use Visual Clone Suite.
Clone REF to TARGET with Flatsome/UX Builder.
After implementation, run QA → detect → diagnose → fix → QA repeatedly.
Do not stop on FAIL. Stop only when deterministic PASS exists or the task is genuinely BLOCKED.
```

## Source boundaries

The package does **not** contain the proprietary Flatsome theme source. It only includes
distilled documentation, reusable rules, metadata extracted from the supplied 3.20.9 archive,
QA scripts and regression fixtures.


## Antigravity schema correction in 8.2.1

The 8.2 manifest incorrectly added `version` and `keywords`. Antigravity's official
`plugin.json` schema only accepts `name` and `description` (plus `$schema` for editor validation).
8.2.1 removes unsupported manifest fields and adds valid frontmatter to every plugin rule.


## V8.3 — CSS Evidence for live-site clones

For `a.com → a.local`, use the live reference itself as a CSS evidence source:
matched authored rules + resolved styles + inherited variables + pseudo-elements + geometry.
The plugin compares REF against DEV and produces a root-cause report plus a minimal scoped
CSS candidate where safe. Wrong Flatsome structure is repaired before CSS. Final PASS still
requires the normal deterministic QA certificate.


## V9.0 — Flatsome Architecture Doctrine

V9 promotes a source-verified `flatsome-architect` skill and corrects several field-note
assumptions before turning them into global rules.

Major additions:

- zero **raw** DIV UX Builder authoring;
- verified native shortcode catalog;
- corrected CPT/blog_posts strategy;
- source-verified Flatsome spacing/row/full-width facts;
- safe WordPress form/content update rules;
- accessibility-safe mobile ordering guidance;
- scoped CSS and mobile-overflow linters;
- calibrated 8 Hard Gates integrated with the existing deeper QA engine;
- 60 additional audit loops (181–240).

`flatsome-ux-builder` remains only as a compatibility alias.


## V10.0 — Evidence-Driven Clone Compiler

V10 adds an immutable reference plane before implementation:

```text
Reference Lock
+ Section Contracts
+ Assets
+ Fonts
+ States
+ Breakpoints
+ Route Matrix
→ Flatsome Architect
→ QA
```

It also adds current Antigravity PreToolUse safety guards for destructive commands,
WordPress core/parent-theme edits and accidental baseline modification.

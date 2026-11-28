# Audit Loops 241–320 — Visual Clone Suite V10

## Loop 241 — Reference plane
Separated reference truth from target implementation.

## Loop 242 — Reference lock
Added SHA-256 lock to prevent accidental baseline drift.

## Loop 243 — Snapshot update risk
Explicitly prohibited updating approved baselines merely to pass.

## Loop 244 — Section contract
Added machine-readable section truth model.

## Loop 245 — Evidence provenance
Every critical fact now carries source/provenance.

## Loop 246 — Unknown handling
Unknown is allowed; hidden guessing is not.

## Loop 247 — Contract coverage
Missing critical domains are a gate failure.

## Loop 248 — Live adapter
Live source uses DOM/CSS/ARIA/geometry/assets/state.

## Loop 249 — Figma adapter
Figma source uses rendered frame plus exact design metadata.

## Loop 250 — Screenshot adapter
Raster-only source cannot invent hidden semantics.

## Loop 251 — Rendered ground truth
Rendered output remains the visual oracle.

## Loop 252 — Font truth
Added CDP platform-font evidence, beyond computed font-family.

## Loop 253 — Font fallback
Fallback font is treated as rendered truth unless user requests correction.

## Loop 254 — ARIA structure
Retained semantic snapshot evidence.

## Loop 255 — ARIA JSON boxes
Documented newer Playwright JSON snapshot with boxes where available.

## Loop 256 — Interaction contract
Initial/action/expected-state model added.

## Loop 257 — State manifest
Capture state must be explicit and restorable.

## Loop 258 — Slider state
Active index is part of reference evidence.

## Loop 259 — FAQ state
Expanded/collapsed state is part of reference evidence.

## Loop 260 — Mobile menu state
Open/closed state is independently testable.

## Loop 261 — Breakpoint probe
Added multi-width topology probing.

## Loop 262 — Breakpoint behavior
Transitions matter, not just 1440 and 390 screenshots.

## Loop 263 — Flatsome breakpoints
Known theme breakpoints are probes, not assumptions.

## Loop 264 — Asset matrix
Added binary hash/dimension manifest.

## Loop 265 — Contact sheet
Added indexed visual asset sheet generator.

## Loop 266 — Duplicate asset
Repeated wrong image is a structural/data failure.

## Loop 267 — Baked primitive
Asset-contained icons/text remain a duplicate-primitive risk.

## Loop 268 — Route matrix
Added page/template/global-component ownership map.

## Loop 269 — Shared header
Header repair is owned globally, not copied page-by-page.

## Loop 270 — Shared footer
Footer repair is owned globally.

## Loop 271 — UX Block ownership
Reusable blocks become explicit dependencies.

## Loop 272 — Template family
Archive/single/shop/product/page are tracked distinctly.

## Loop 273 — Repair ownership
Every failure gets one highest causal owner.

## Loop 274 — Parent-first repair
Parent topology still wins over child margin patches.

## Loop 275 — Contract diff
Added structural contract comparator.

## Loop 276 — Visual diff
Raster QA remains independent of contract QA.

## Loop 277 — Dual oracle
PASS requires evidence-contract and visual gates.

## Loop 278 — Reference integrity gate
Every archetype now requires reference_integrity.

## Loop 279 — Evidence contract gate
Every archetype now requires evidence_contract.

## Loop 280 — Certificate binding
PASS certificate records results hash and evidence identifiers.

## Loop 281 — Result hash
Certificate is tied to exact gate-results bytes.

## Loop 282 — Environment fingerprint
Certificate can carry environment fingerprint.

## Loop 283 — Contract ID
Certificate can carry section contract ID.

## Loop 284 — Reference digest
Certificate can carry reference lock hash.

## Loop 285 — Volatile content
Use declared masking/style only, never arbitrary fail-hiding.

## Loop 286 — Playwright environment
Baseline and comparison should share rendering environment.

## Loop 287 — CSS pixel scale
Use CSS-pixel capture for geometry consistency.

## Loop 288 — Animation control
Freeze/disable movement for deterministic capture.

## Loop 289 — Caret control
Hide caret during screenshot capture.

## Loop 290 — Baseline review
Reference capture is a distinct phase before implementation.

## Loop 291 — Flatsome plan
Automatic architecture suggestions are advisory only.

## Loop 292 — Native DOM inspection
Suggested shortcode still requires generated-DOM review.

## Loop 293 — Evidence confidence
Low-confidence mapping cannot auto-write critical CSS.

## Loop 294 — CSS Evidence
Matched source rules remain provenance, not selector mandate.

## Loop 295 — Platform fonts
Browser-used fonts are recorded with glyph counts where available.

## Loop 296 — Typography line count
Critical wraps remain exact contract items.

## Loop 297 — Repeated inventory
Count/order remains explicit contract evidence.

## Loop 298 — Responsive order
Visual order transitions are recorded across widths.

## Loop 299 — Horizontal overflow
Overflow remains a hard mobile gate.

## Loop 300 — Subagent separation
Added read-only reference analyst.

## Loop 301 — Builder separation
Added dedicated Flatsome builder subagent.

## Loop 302 — QA independence
QA auditor remains non-writing.

## Loop 303 — Repair separation
Repair agent remains evidence-driven writer.

## Loop 304 — Destructive guard
Added PreToolUse force-confirm for destructive commands.

## Loop 305 — Parent theme guard
Added force-confirm before parent Flatsome edits.

## Loop 306 — WordPress core guard
Added force-confirm before wp-admin/wp-includes edits.

## Loop 307 — Reference write guard
Added force-confirm before baseline/reference edits.

## Loop 308 — Transaction safety
Repair clusters must be reversible where practical.

## Loop 309 — No global reset
Safety does not justify deleting/reinitializing projects.

## Loop 310 — Tool spelling
Custom subagent tool names aligned to current Antigravity docs.

## Loop 311 — Plugin schema
Manifest remains minimal official Antigravity schema.

## Loop 312 — Hook schema
PreToolUse uses matcher + nested hooks current schema.

## Loop 313 — Stop loop
Existing stop gate retained for FAIL→repair continuation.

## Loop 314 — Known-bad corpus
Historical false-PASS screenshots remain regression fixtures.

## Loop 315 — V9 Flatsome truth
Source-verified Flatsome corrections remain active.

## Loop 316 — CPT safety
Generic blog_posts misuse remains prohibited.

## Loop 317 — Scoped CSS
Residual CSS still requires local ownership/scope.

## Loop 318 — Evidence not code
Contracts describe truth; they do not force source code architecture.

## Loop 319 — No threshold escape
Evidence gaps cannot be solved by loosening visual thresholds.

## Loop 320 — V10 completion
PASS = immutable reference + complete evidence + deterministic QA certificate.

# Audit Loops 111–160 — QA + Flatsome 8.2

## Loop 111 — Capture environment
Locked same browser/viewport/device scale; environment changes cannot be silently treated as design.

## Loop 112 — Exact dimensions
Dimension mismatch remains a hard fail before pixel averaging.

## Loop 113 — Exact selector crop
Prefer selector screenshots over manual full-page crop.

## Loop 114 — Animation noise
Disable transitions/animations and hide carets for repeatability.

## Loop 115 — Font readiness
Wait for `document.fonts.ready`; font fallback is a root-cause failure.

## Loop 116 — Lazy media
Wait for image decode/lazy-load completion before capture.

## Loop 117 — Hover/focus
Neutralize accidental hover/focus state unless reference requires it.

## Loop 118 — Dynamic content
Only explicitly declared volatile regions may be neutralized.

## Loop 119 — No final auto-alignment
Diagnostic displacement is allowed; warped/scaled ACTUAL cannot be used to PASS.

## Loop 120 — Global dilution
Whole-image similarity cannot hide a compact failure.

## Loop 121 — Dense-window diff
Added compact-window density concept for local regressions.

## Loop 122 — Foreground union
Compare mismatches on union of both images' content masks.

## Loop 123 — Multi-resolution
Keep full/half/quarter-scale structure checks.

## Loop 124 — Projection profiles
Row/column foreground occupancy catches whitespace/position drift.

## Loop 125 — Edge displacement
Use edge mismatch plus displacement/chamfer evidence.

## Loop 126 — Connected regions
Rank contiguous diff regions by area and content density.

## Loop 127 — Micro component
Critical tiny controls are independent test units.

## Loop 128 — Hamburger
Container + three-stroke geometry is fingerprinted, not just icon existence.

## Loop 129 — Pseudo-elements
Generated `::before/::after/::marker` can be required primitives.

## Loop 130 — Text runs
Color/italic/bold/decorations are checked per styled range.

## Loop 131 — Text line geometry
Range rectangles catch wrong wrapping and span placement.

## Loop 132 — ARIA structure
Roles/names/order/state complement visual evidence.

## Loop 133 — FAQ/tab state
Expanded/selected state must match reference.

## Loop 134 — Repeated item count
Cards/logos/rows/steps must match in count.

## Loop 135 — Repeated item order
Correct inventory in wrong visual order still fails.

## Loop 136 — Repeated rhythm
Widths/heights/gaps are checked as a sequence.

## Loop 137 — Commerce content
Wrong product inventory is data/markup, not cosmetic CSS.

## Loop 138 — Asset identity
Correct media asset checked before crop tuning.

## Loop 139 — Image crop
Then object-fit/position/container are repaired.

## Loop 140 — Failure-to-repair mapping
Each detector class has an owner repair layer.

## Loop 141 — Parent-first repair
Section/Row/parent layout fixed before child cosmetic tweaks.

## Loop 142 — Rollback
A patch causing critical regression is reverted.

## Loop 143 — No-effect hypothesis
Changes below noise floor are abandoned.

## Loop 144 — Plateau recovery
Three weak loops trigger reference/font/asset/archetype/root-cause recheck.

## Loop 145 — CSS escalation
Two failed high-confidence structural CSS attempts trigger rebuild.

## Loop 146 — Known-good control
QA must still PASS identical/known-good pairs.

## Loop 147 — Known-bad corpus
All accumulated false-PASS screenshots stay regression fixtures.

## Loop 148 — Mutation mindset
QA should catch injected shifts, missing icons, wrong states and wrong order.

## Loop 149 — Evidence coverage
Unexecuted required gates cannot count as PASS.

## Loop 150 — Deterministic PASS
Only gatekeeper certificate authorizes completion.

## Loop 151 — Flatsome source priority
Target runtime/version outranks distilled documentation.

## Loop 152 — Section/Row/Col
Use as primary large-layout architecture, not as dogma.

## Loop 153 — Stack
Use for linear small groups rather than abusing nested rows.

## Loop 154 — Banner
Use when composition is genuinely background-led and positioned.

## Loop 155 — UX Blocks
Use for reusable/injected content including mega-menu/shop-header patterns.

## Loop 156 — WooCommerce
Keep product/shop functionality tied to WooCommerce-aware elements/hooks.

## Loop 157 — Custom product
Respect global/category/product custom-layout assignment and Product Hooks.

## Loop 158 — CPT
UX Builder-enabled CPT templates must render `the_content()`.

## Loop 159 — Safe customization
Persistent PHP/CSS belongs in child theme/plugin/theme custom CSS, never parent theme.

## Loop 160 — Final architecture
Plugin stays universal: compact skills + progressive references + project-local facts.

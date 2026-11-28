# Audit Loops 161–180 — CSS Evidence V8.3

## 161 — Core premise
Selected live section CSS is valuable evidence for clone diagnosis.

## 162 — Current DOM
Dynamic markup not present in the current state must be captured in separate state sweeps.

## 163 — Ancestor selector dependency
Selectors can rely on ancestors outside the extracted section.

## 164 — CSS variables
Ancestor/root custom properties must be captured separately.

## 165 — Authored vs resolved
Keep both source declaration and browser-resolved value.

## 166 — DOM independence
REF and DEV are not required to share class names or wrapper structure.

## 167 — Semantic mapping
Prefer text/role/media/geometry over class matching.

## 168 — Structure ownership
Flex/grid/display/child-count/topology errors are STRUCTURE_FIRST.

## 169 — Flatsome translation
Translate rendered behavior to Section/Row/Column/Stack/Banner/UX Block/WooCommerce.

## 170 — Minimal CSS
Generate only residual high-confidence CSS after structure is correct.

## 171 — Scope
Candidate patches require page/section scoping.

## 172 — Global protection
Never copy REF framework/reset/theme CSS wholesale.

## 173 — Pseudo-elements
Capture meaningful ::before/::after/::marker evidence.

## 174 — Inheritance
Capture custom properties from section ancestors.

## 175 — Assets
Background/image URLs remain subject to asset identity mapping.

## 176 — Responsive
Desktop/mobile evidence sets are distinct.

## 177 — Interactive state
Hover/focus/expanded/selected/slider states are separate evidence captures.

## 178 — Candidate patch
Generated CSS is advisory until recapture and QA.

## 179 — Re-extract
After a structural repair, old computed evidence is stale and must be recaptured.

## 180 — PASS authority
Only the deterministic visual/semantic/topology gatekeeper can authorize PASS.

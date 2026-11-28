# Audit Loops 181–240 — Visual Clone Suite V9.0

## Loop 181 — Zero-DIV semantics
Redefined as zero raw author DIVs, not zero DIVs in rendered DOM.

## Loop 182 — Native DOM reality
Verified native Row/Col/Image Box/Menu/Featured Box render DIV-based structures.

## Loop 183 — Accordion tag
Corrected child tag to [accordion-item].

## Loop 184 — blog_posts parameter
Verified posts= is a count, not a CPT slug.

## Loop 185 — blog_posts post type
Verified default query post_type is post.

## Loop 186 — CPT architecture
Moved CPT query logic into reusable child plugin/theme component, not page-body loop.

## Loop 187 — WooCommerce ownership
Kept product data/query/actions in WooCommerce-aware elements.

## Loop 188 — Section architecture
Retained Section → Row → Column as major layout default, not dogma.

## Loop 189 — Stack choice
Use Stack for small linear groups where its DOM matches.

## Loop 190 — Image Box choice
Use ux_image_box only when its generated structure fits the reference.

## Loop 191 — Featured Box choice
Use featured_box for icon/content patterns where appropriate.

## Loop 192 — Gap responsive
Verified gap supports height, height__md, height__sm.

## Loop 193 — UX Menu
Verified ux_menu + ux_menu_link runtime shortcodes.

## Loop 194 — Column default spacing
Verified .col padding-bottom:30px in 3.20.9.

## Loop 195 — Context overrides
Do not treat 30px as universal computed padding.

## Loop 196 — Negative row margins
Verified -15px margins in specific nested/container row contexts.

## Loop 197 — Overflow diagnosis
Reject blanket mobile row reset; identify actual offender.

## Loop 198 — Clearfix
Verified .row:after clearfix.

## Loop 199 — Col-inner myth
Did not find generic col-inner clearfix in supplied source.

## Loop 200 — Pseudo gap
Reject unmeasured claim that clearfix creates a 12px spacing gap.

## Loop 201 — Full-width row
Verified row-full-width removes default max-width cap.

## Loop 202 — Default max width
Verified 1080px default source rule for standard row/container.

## Loop 203 — Page Full Width
Verified page-blank.php template name Page - Full Width.

## Loop 204 — Default page wrapper
Verified default page.php row-main/col/col-inner wrapper.

## Loop 205 — Full bleed decision
Make page template conditional on measured wrapper constraint.

## Loop 206 — Icon fonts
Verified fl-icons uses !important on theme icon selectors.

## Loop 207 — Global font selector
Prohibit universal font-family !important.

## Loop 208 — Header axis
Treat shared X-axis widths as measured pattern, not fixed 230px law.

## Loop 209 — Slider height
Reject blanket flickity viewport height:auto!important.

## Loop 210 — Slider state
Keep deterministic slide state before QA.

## Loop 211 — Mobile overflow
Elevated scrollWidth/clientWidth check to hard gate.

## Loop 212 — Logical order
Prefer semantic source order before CSS reordering.

## Loop 213 — Flex order
Allow order where semantics remain correct.

## Loop 214 — display contents
Demoted from default technique because of accessibility risk.

## Loop 215 — wpautop
Acknowledge p/br transformations without globally disabling filter by default.

## Loop 216 — CF7
Prefer Contact Form 7 shortcode/native definition over raw form controls in Builder content.

## Loop 217 — wp_update_post
Corrected claim: sanitization depends on KSES/capability context.

## Loop 218 — Direct DB writes
Rejected as default workaround because hooks/revisions/cache are bypassed.

## Loop 219 — Measurement first
Promoted measure-before-code to global rule.

## Loop 220 — Rendered truth
Rendered reference outranks speculative redesign.

## Loop 221 — Asset mapping
Retained exact asset identity before crop tuning.

## Loop 222 — CSS Evidence
Use live source CSS/computed values as evidence, not blind code copy.

## Loop 223 — Scoped CSS
Promoted section/page scope lint.

## Loop 224 — Global selector audit
Warn on unscoped h1/.row/.col/.button rules.

## Loop 225 — Hard Gate 1
Exact section dimensions remain mandatory.

## Loop 226 — Hard Gate 2
Retained strict SSIM profile; rejected universal 0.73 PASS.

## Loop 227 — Hard Gate 3
Retained strict stable-region pixel mismatch; rejected universal 12%.

## Loop 228 — Hard Gate 4
Edge mismatch remains structural gate.

## Loop 229 — Hard Gate 5
Font-family parity measured on critical live nodes.

## Loop 230 — Hard Gate 6
Typography size/line-height/wrap exactness retained.

## Loop 231 — Hard Gate 7
Header height gate applies when header is part of tested reference.

## Loop 232 — Hard Gate 8
Mobile horizontal overflow must be effectively zero.

## Loop 233 — Local QA
Global scores still cannot override local/micro failures.

## Loop 234 — Structure-first
Wrong child count/topology never fixed cosmetically.

## Loop 235 — Micro-only repair
Structurally correct high-parity sections get minimal local repair.

## Loop 236 — Patch smell
Negative margins/transforms are clues, not automatic fixes.

## Loop 237 — Framework drift
Installed target version outranks 3.20.9 assumptions.

## Loop 238 — Case learning
Project-specific values require abstraction before entering global plugin.

## Loop 239 — Compatibility
Kept flatsome-ux-builder as a tiny alias to flatsome-architect.

## Loop 240 — Final PASS
Completion remains deterministic certificate, not human/AI 'looks close'.

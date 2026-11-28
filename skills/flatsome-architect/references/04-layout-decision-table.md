# Pattern → native Flatsome choice

| Reference pattern | First choice | Notes |
|---|---|---|
| Full-width colored/background band | Section | Put content inside Row/Col. |
| Standard content container | Row + Col | Respect container/full/custom width. |
| Two-column media/text | Row + 2 Col | Use `v_align="middle"` when reference needs it. |
| Four equal cards | Row + four 3/12 Col | Set small/tablet spans from reference. |
| Tight edge-to-edge media split | Row `collapse` + full width | Useful for 50/50 media panels. |
| Small icon/text feature | Featured Box or Stack | Choose by generated DOM and visual needs. |
| Image + title/body card | Image Box | Good when native box structure matches. |
| Hero with positioned copy over media | Banner + Text Box | Better than absolute-positioning arbitrary Cols. |
| Hero with semantic split text/media | Section + Row + Col | Prefer this if content is not truly overlaid. |
| Repeated slideshow | Slider | Preserve slide state and responsive settings. |
| Accordion/FAQ | Accordion + Accordion Panel | Preserve open/closed state during QA. |
| Tabs | Tabs + Tab Panel | Use native state/navigation. |
| Reusable site-wide block | UX Block | Can be inserted by shortcode/Theme Options. |
| Mega menu content | UX Block assigned to menu Design | Do not place a Block as the navigation destination itself. |
| Product grid | Products / Shop elements | Use Woo product data, not static card copies. |
| Custom product page | UX Block + Product Page elements | Use Product Hooks when plugin output depends on Woo hooks. |
| Inline buttons/icons | Stack | Better than unnecessary nested Rows. |
| Arbitrary unsupported markup | HTML/Shortcode | Last resort; keep scoped and maintainable. |

## Choice rule

Choose the element whose **rendered architecture** most closely matches the reference,
not simply the element whose name sounds similar. Visual fidelity and maintainability
both matter.

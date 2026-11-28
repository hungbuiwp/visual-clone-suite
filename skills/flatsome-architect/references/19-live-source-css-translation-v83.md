# Live Source CSS → Flatsome Translation V8.3

For `a.com → a.local`, use reference CSS to learn rendered behavior, not to force source
selectors onto Flatsome.

| REF evidence | Preferred target layer |
|---|---|
| full-width band/background | Section |
| inner max-width/grid | Row + Columns |
| small inline flex group | Stack / composed native elements |
| positioned hero overlay | Banner + Text Box |
| reusable injected fragment | UX Block |
| product grid/card | WooCommerce Products/native loop |
| header/menu | Header Builder + menu/UX Block |
| image crop | Image/Banner options + scoped crop CSS |
| residual typography/paint | native setting first, scoped CSS second |

Workflow:

```text
STRUCTURE_FIRST delta
→ repair UX Builder architecture
→ re-extract CSS evidence

CSS_OK delta
→ minimal scoped CSS candidate
→ recapture
→ full QA
```

Never copy the source theme/framework globally into Flatsome.

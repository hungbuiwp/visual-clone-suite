# CSS Used → CSS Evidence Engine for `a.com → a.local` (V8.3)

## What the CSS Used project proves

`painty/CSS-Used-ChromeExt` is a Chrome DevTools extension that extracts CSS rules used by
the currently selected DOM element and its descendants. Selecting `body` yields the used CSS
for the current page. Its Preview mode lets the user inspect the selected part with the
extracted rules.

The project's own FAQ also documents three important limits:

1. extraction is based on the **current DOM**, so elements created only after an interaction
   can be absent;
2. a rule can depend on an ancestor outside the selected subtree, e.g. `.wrap p`, so copying
   only the selected child can lose selector context;
3. CSS custom properties inherited from ancestors are only partially supported by the
   extension.

Therefore the useful idea is not "copy the CSS and the clone is solved". The useful idea is:
**extract source CSS evidence at the exact section and compare it to DEV**.

## V8.3: five-channel CSS evidence

For live-site cloning the plugin now combines:

```text
A. matched authored CSS rules     → where the source style came from
B. resolved/computed CSS          → what value the browser actually uses
C. DOM + geometry                 → what element is being styled and its rendered box
D. ancestor variables/context     → :root/theme/parent values affecting the section
E. viewport + interaction state   → when the evidence is valid
```

This turns vague feedback such as "the title looks wrong" into a property-level diagnosis:

```text
hero.title
font-size       REF 64px      DEV 56px
font-weight     REF 600       DEV 700
line-height     REF 70px      DEV 67px
letter-spacing  REF -1px      DEV 0px
max-width       REF 720px     DEV 650px
```

## Why both authored and computed CSS are needed

Example source:

```css
.hero-title { font-size: clamp(40px, 5vw, 72px); }
```

The authored declaration explains intent. At a fixed viewport the browser resolves it to a
concrete used/resolved value. Clone repair needs both:

```text
AUTHORED: clamp(40px, 5vw, 72px)
RESOLVED: 72px
```

The target is rendered parity, not selector parity.

## Section capture contract

For the same REF and DEV section capture:

- exact selector;
- exact viewport/device scale;
- exact interaction state;
- DOM subtree and semantic text/roles;
- bounding boxes;
- critical computed longhand properties;
- inherited custom properties;
- meaningful `::before`, `::after`, `::marker`;
- matched authored rules and media conditions;
- section screenshot.

Repeat at every breakpoint/state that changes the component.

## Node mapping

The REF and DEV markup may be completely different, especially with Flatsome. Never map
primarily by class name.

Preferred evidence order:

1. unique visible text;
2. semantic role/control type;
3. image alt/src identity;
4. relative position inside section;
5. box size/aspect ratio;
6. sibling order;
7. tag/class as weak evidence only.

Low-confidence mappings may be used for diagnosis, but must not auto-write CSS.

## Repair classification

### STRUCTURE_FIRST

Examples:

- wrong child/card count or order;
- wrong display/flex/grid topology;
- wrong parent width or section architecture;
- wrong content/data;
- missing/extra control/icon/image.

Fix markup/data/Flatsome architecture first.

### CSS_OK

After structure is correct:

- colors/background;
- border/radius/shadow;
- typography;
- small gap/padding residuals;
- icon size/stroke;
- image crop/object-position.

Only then generate a minimal scoped CSS candidate.

## Translation to Flatsome

Source CSS is an oracle, not necessarily target code.

Example:

```text
REF:
.project-grid {
  display:grid;
  grid-template-columns:repeat(3,1fr);
  gap:32px;
}
```

DEV can correctly reproduce the same behavior with:

```text
Flatsome Row
└─ Column
└─ Column
└─ Column
```

Do **not** replace a good Flatsome Row/Column structure with copied grid CSS just because
the source site used CSS Grid.

Translation path:

```text
REF matched CSS
→ REF resolved behavior
→ closest native Flatsome architecture
→ residual scoped CSS
→ recapture
→ visual QA
```

## State / breakpoint sweep

A one-time extraction is not enough for critical interactive or responsive components.

Capture separately for:

- desktop;
- mobile;
- tablet when topology changes;
- hover/focus when visually relevant;
- expanded FAQ;
- selected tab;
- fixed slider/carousel slide.

Merge the evidence before finalizing CSS.

## Safe CSS patching

Generated patches must be scoped to the DEV page/section, e.g.:

```css
.page-id-123 .clone-hero-v83 .section-title { ... }
```

Never automatically copy:

- source global resets;
- source framework/theme CSS;
- selectors whose ancestor chain does not exist on DEV;
- unrelated `!important`;
- source asset URLs without asset mapping;
- source CSS whose behavior should be represented by a native Flatsome element.

## Final loop

```text
extract REF evidence
→ extract DEV evidence
→ map nodes
→ property deltas
→ classify root cause
→ fix structure/native architecture
→ minimal CSS candidate
→ apply
→ recapture
→ full visual QA
→ repeat
→ deterministic PASS certificate
```

CSS Evidence is a diagnosis/repair accelerator. It does not replace visual QA.

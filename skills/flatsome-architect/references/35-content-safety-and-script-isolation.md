# Content Safety, Script Isolation & Dynamic Features Doctrine V10.2

This reference documents database content hygiene, script lifecycle boundaries, and interaction stability rules discovered and refined during real-world Flatsome clone operations.

---

## 1. WordPress KSES Filter & Script Stripping Prevention

### The Problem
During clone development, developers sometimes embed custom JavaScript directly into post content or UX Blocks (e.g. `<script>jQuery(document).ready(...);</script>`).

### The Catastrophic Result
1. WordPress executes KSES (`wp_kses_post()`) on post content whenever a post is updated via WP Admin, Gutenberg, or standard sanitization filters.
2. The `<script>` and `</script>` tags are silently stripped out, leaving the inner JavaScript code behind.
3. The raw JavaScript code renders directly onto the frontend as visible plain text:
   ```text
   jQuery(document).ready(function($) { $('body').on('click', '.dt-bottom-cat-row ...
   ```
4. This severely degrades site professionalism and visual parity.

### The Immutable Rule
- **ZERO `<script>` Tags in Content**: Never write `<script>` tags inside `post_content`, term descriptions, or UX Builder shortcode strings.
- **Enqueued Scripts Only**: All custom interactivity must be:
  - placed in a standalone JS file enqueued via `wp_enqueue_script()` in `flatsome-child/functions.php`, or
  - hooked cleanly into `wp_footer` using `add_action('wp_footer', ...)`.

---

## 2. Static Table of Contents (TOC) Sanitization Doctrine

### The Problem
Editorial blogs and category descriptions on live sites often contain baked-in Table of Contents tables (e.g. `<table id="muc-luc">...</table>`, `<div id="toc_container">...</div>`).

### Why It Must Be Stripped
- Live sites typically use dynamic TOC plugins (e.g. `X-Table-of-Contents`, Easy Table of Contents) to build anchors dynamically at runtime based on `<h2>` and `<h3>` tags.
- If static TOC markup is imported into the database:
  - Two Table of Contents blocks appear on the page (one static, one dynamic).
  - The static TOC contains hardcoded reference URLs pointing back to the live domain.
  - Section headings edited later become detached from the static TOC links.

### The Rule
During the crawl and import pipeline (`crawl2wp`), always strip static TOC markup before inserting content into `post_content` or `term_description`:
```python
# Strip static TOC tables
soup.find('table', {'id': 'muc-luc'}) and soup.find('table', {'id': 'muc-luc'}).decompose()
soup.find('div', {'id': 'toc_container'}) and soup.find('div', {'id': 'toc_container'}).decompose()
```

---

## 3. Accordion Interaction Collision & Jitter Fix

### The Problem: "Bấm xổ ra bị giật"
When clicking an accordion header (`.accordion-title`), the accordion jumps, stutters, or animates with jarring speed hiccups.

### Root Causes
1. **Multiple Competing Event Handlers**:
   - Flatsome's core JavaScript binds a click listener (`click.flatsome`) to `.accordion-title` to toggle the active class and animate height.
   - If a custom script also binds `$(document).on('click', '.accordion-title', ...)`, both handlers execute simultaneously, fighting over DOM classes and styles.
2. **CSS Transition vs JavaScript `.slideToggle()` Conflict**:
   - Applying `transition: max-height 0.3s ease;` in CSS while simultaneously calling jQuery `.slideToggle()` causes CSS and JS animation engines to fight on every frame, producing jitter.

### The Fix
1. Let Flatsome's native accordion script manage the toggle state whenever possible.
2. If custom toggle behavior is required, explicitly remove Flatsome's native click handler (`$(element).off('click.flatsome')`) before binding custom logic.
3. Remove CSS height transitions on containers being animated by jQuery.

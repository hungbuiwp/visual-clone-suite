# Header, Mega-Menu & Navigation Fidelity Doctrine V10.2

This reference documents the configuration patterns, layout fixes, and menu architecture required to achieve 1:1 fidelity with high-end Flatsome headers and mega-menus.

---

## 1. Menu Item Design Granularity (Full-Width vs Vertical Dropdown)

### The Blanket-Assignment Antipattern
When encountering a site with full-width mega-menus, developers frequently run a bulk script setting `_menu_item_design = 'full-width'` across **all** menu items in `wp_postmeta`.

### The Resulting Failure
- Multi-column menus (e.g. "THƯƠNG HIỆU", "ĐỒNG HỒ NAM", "ĐỒNG HỒ NỮ") render properly across the full viewport width.
- BUT simple single-list menus (e.g. "TIN TỨC", "LIÊN HỆ", "TRA CỨU") are forcibly stretched into full-width white bars with lonely 1-column lists pushed to the far left.
- **Rule**:
  1. Inspect the child menu structure of each top-level menu item.
  2. Assign `_menu_item_design = 'full-width'` **ONLY** to items containing multi-column sub-menus or mega-menu widgets.
  3. Leave simple single-column navigation items as `default` (or `_menu_item_design = 'default'`), allowing them to render as neat vertical dropdowns directly beneath their parent link.

---

## 2. Flatsome Sub-Menu Negative Margin Alignment Bug

### The Problem
Flatsome's native mega-menu CSS applies negative margins to `.nav-dropdown` row containers to offset column padding:

```css
/* Flatsome core default gutter compensation */
.nav-dropdown .row {
  margin-left: -15px;
  margin-right: -15px;
}
```

When custom column classes or nested `ul`/`li` lists are used inside mega-menus, this negative margin causes:
- The first column to shift 15px to the left, overflowing the dropdown padding.
- Inconsistent column starting coordinates between different top-level mega-menus (e.g., Brand mega-menu aligns at 180px, but Men's mega-menu starts at 165px).
- Visual "thò thụt" (jagged indentation) when hovering between adjacent top-level menus.

### The Fix
Normalize the sub-menu container margins and ensure consistent padding:

```css
/* Eliminate nested sub-menu negative gutter shifting */
#wide-nav .nav-dropdown > ul,
#wide-nav .nav-dropdown > .row {
  margin-left: 0 !important;
  margin-right: 0 !important;
}

#wide-nav .nav-dropdown > .row > .col {
  padding-left: 15px;
  padding-right: 15px;
}
```

---

## 3. `#wide-nav` Border & Symmetrical Breadcrumb Spacing

High-end sites often define a crisp bottom rule along `#wide-nav` and its dropdowns:

```css
#wide-nav, 
#wide-nav .menu-item .nav-dropdown {
  border-bottom-style: solid;
  border-bottom-width: 1px;
  border-color: #ededed;
  margin-bottom: 1%;
}
```

### Compensating for `#wide-nav` Bottom Margin in Breadcrumbs:
- A `margin-bottom: 1%` on `#wide-nav` creates ~12px–14px of empty space below the header line.
- If the breadcrumb container below adds default `padding-top: 15px; padding-bottom: 15px;`, the top gap becomes **28px** while the bottom gap is only **15px** (severe asymmetry).
- **Rule**: Always calibrate the breadcrumb container's `padding-top` to account for `#wide-nav`'s bottom margin so the text sits visually centered between header and content.

---

## 4. Header Icon Group Wrapping Prevention

On medium screens (1024px–1200px) or sites with extensive navigation links:
- The shopping cart icon, search bar, and account links may experience flex wrapping if container space tightens.
- A wrapped cart icon drops onto a second line, breaking the header height.
- **Rule**:
  ```css
  .header-nav .header-cart-link,
  .header-nav .cart-icon {
    white-space: nowrap !important;
    flex-shrink: 0 !important;
  }
  ```

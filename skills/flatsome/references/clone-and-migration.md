# Flatsome Cloning & Migration Runbook

This guide details the step-by-step procedure, checklists, and common pitfalls when cloning, duplicating, or migrating a WordPress site powered by Flatsome and UX Builder.

---

## 1. Pre-Migration Checklist

- [ ] Note down the active theme name and stylesheet: Is it parent `flatsome` or a child theme like `flatsome-child`?
- [ ] Export theme options as a backup: **Flatsome > Backup and Import > Export Theme Options**.
- [ ] Record the PHP version (requires 7.4+, 8.0-8.2+ recommended) and memory limits (`WP_MEMORY_LIMIT` at least 256MB).
- [ ] Take a full database and `wp-content/` backup.

---

## 2. Database Search & Replace (Crucial Serialized Data Handling)

> [!CAUTION]
> **NEVER USE RAW SQL `REPLACE()` QUERIES!**
> Flatsome and UX Builder store extensive configuration in PHP serialized arrays:
> - `theme_mods_flatsome` / `theme_mods_<child-theme>` in `wp_options`
> - `_ux_builder_data` in `wp_postmeta` (contains element tree, shortcode mappings, responsive overrides)
> - Widgets, header elements, and layout presets.
>
> If string length counters in serialized data become invalid due to raw SQL string replacement, **all Customizer settings and UX Builder blocks will vanish or corrupt**.

### Recommended Method: WP-CLI
```bash
# Dry run first to verify matches
wp search-replace 'https://old-domain.com' 'https://new-domain.com' --all-tables --dry-run

# Run real replacement with serialized string preservation
wp search-replace 'https://old-domain.com' 'https://new-domain.com' --all-tables --precise --recurse-objects
```

### Alternative Plugin Method
If WP-CLI is not available, use **Better Search Replace** or **WP Migrate DB**:
1. Search for: `https://old-domain.com`
2. Replace with: `https://new-domain.com`
3. Select all tables.
4. Ensure "Replace GUIDs" is unchecked.
5. Run dry run first, then live replacement.

---

## 3. Child Theme Name & Theme Mods Alignment

Theme options in WordPress are keyed by the active theme's stylesheet directory name in `wp_options` (`theme_mods_<stylesheet>`).

If cloning involves renaming the child theme folder (e.g., from `flatsome-child` to `brand-child`):
1. The new theme will appear with default Flatsome styling because WordPress searches for `theme_mods_brand-child`.
2. **Fix Option A**: In **Flatsome > Backup and Import**, import the options JSON exported from the source site.
3. **Fix Option B (Database/WP-CLI)**:
   ```bash
   wp option get theme_mods_flatsome-child --format=json > theme_mods.json
   wp option update theme_mods_brand-child "$(cat theme_mods.json)" --format=json
   ```

---

## 4. UX Blocks (`blocks` CPT) & Shortcode ID Verifications

UX Blocks are registered under the custom post type `blocks`. They are referenced across pages, headers, footers, and mega menus via shortcode:
- By ID: `[block id="123"]`
- By slug: `[block id="header-top-bar"]`

### Post-Clone Inspection
1. **Prefer Slug-based references**: If migrating between separate WordPress installations (via XML export/import), post IDs will change. Where possible, use slugs `[block id="my-block-slug"]` instead of numeric IDs.
2. Check Customizer placements:
   - **Header Builder**: Check custom HTML elements (`HTML 1`, `HTML 2`, etc.) in **Customizer > Header > Header Bottom / Main / Top**. Ensure blocks embedded there load properly.
   - **Footer Builder**: Check **Customizer > Footer > Custom Footer Block**.
   - **Custom Product Layout**: Check **Customizer > WooCommerce > Product Page > Custom Product Layout**.

---

## 5. Cache & Transient Invalidation

After cloning files and database, clear all theme-level and system-level caches:

1. **Flatsome Transient Cache**:
   - Navigate to: **Flatsome > Advanced > Maintenance**.
   - Click **Clear Transient Cache**.
2. **Kirki Customizer Cache**:
   - In **Flatsome > Advanced > Maintenance**, click **Regenerate Kirki Cache** (or clear dynamic CSS).
3. **WooCommerce Transients**:
   - Go to **WooCommerce > Status > Tools**.
   - Clear WooCommerce transients and expired transients.
4. **Regenerate CSS & Assets**:
   - If using caching plugins (WP Rocket, LiteSpeed, W3 Total Cache), clear full cache and minified CSS/JS.
5. **Flush Permalinks**:
   - Go to **Settings > Permalinks** and click **Save Changes** twice. This ensures custom post type rewrites (`/blocks/`, `/featured_item/`) and WooCommerce endpoints work smoothly.

---

## 6. License & Purchase Code Activation

Flatsome requires activation for automatic updates and Flatsome Studio access:
1. If cloning to a staging or local site:
   - Staging environments (`*.local`, `*.dev`, `*.test`, `staging.*`) are permitted by UX-Themes.
2. If moving production domain:
   - Log into your UX-Themes account at `https://account.uxthemes.com`.
   - Manage your registered licenses.
   - Enter your Envato purchase code in **Flatsome > License** on the new site.

---

## 7. Post-Clone Validation Checklist

- [ ] **Homepage & Key Landing Pages**: Check visual layout in desktop, tablet, and mobile views.
- [ ] **UX Builder Test**: Edit any page with UX Builder. Verify the builder loads the preview without an infinite spinning loader.
- [ ] **Mega Menu & Header Icons**: Verify search icon, cart icon, account icon, and hamburger menu open as expected.
- [ ] **WooCommerce Flow**: Add a product to cart -> check mini cart off-canvas/dropdown -> view cart -> proceed to checkout.
- [ ] **Single Product Page**: If using custom product layout, ensure gallery, variations, and add-to-cart buttons function without console JavaScript errors.
- [ ] **Forms**: Test Contact Form 7 / Mailchimp newsletter blocks.

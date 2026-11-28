# Flatsome Troubleshooting & Diagnostics Guide

Common issues encountered when developing, maintaining, or cloning Flatsome websites, along with their root causes and verified resolutions.

---

## 1. UX Builder Infinite Loading Spinner / Server Error

### Symptoms
When clicking "Edit with UX Builder", the editor loads an infinite pulsing wheel, or displays "Server Error: Could not connect to the editor".

### Diagnosis & Fixes
1. **REST API / Admin-AJAX Blocked**:
   - UX Builder loads the live page inside an iframe communicating via `admin-ajax.php` and REST API.
   - Check **Tools > Site Health** for "REST API did not respond successfully".
2. **Cloudflare WAF / Security Plugin Interception**:
   - Plugins like Wordfence, iThemes Security, or Cloudflare WAF frequently flag shortcode-dense POST requests as SQL injection or XSS.
   - *Fix*: Whitelist your IP in Wordfence, or add a WAF bypass rule in Cloudflare for URI path containing `*ux-builder*` and `*uxb_iframe*`.
3. **PHP Memory Limit Exhaustion**:
   - Flatsome + WooCommerce + UX Builder require at least 256MB of RAM.
   - In `wp-config.php`, add:
     ```php
     define( 'WP_MEMORY_LIMIT', '256M' );
     define( 'WP_MAX_MEMORY_LIMIT', '512M' );
     ```
4. **PHP Notices Corrupting JSON Responses**:
   - A third-party plugin throwing `E_NOTICE` or `E_WARNING` will prepend text before the JSON response, breaking the builder parser.
   - Set `WP_DEBUG_DISPLAY` to `false` in `wp-config.php`:
     ```php
     define( 'WP_DEBUG', true );
     define( 'WP_DEBUG_LOG', true );
     define( 'WP_DEBUG_DISPLAY', false );
     ```

---

## 2. Broken Icons / Squares After Clone or Migration

### Symptoms
Header cart, search icon, menu arrows, or social icons render as blank squares `[ ]` or broken glyphs.

### Diagnosis & Fixes
1. **Font MIME Types & CORS Restrictions**:
   - When serving static assets from a CDN or subdomain, fonts (`.woff`, `.woff2`) are blocked by browsers' Cross-Origin Resource Sharing policy.
   - Add CORS header to `.htaccess` (Apache) or `nginx.conf`:
     ```apache
     <FilesMatch "\.(ttf|ttc|otf|eot|woff|woff2|font.css)$">
         Header set Access-Control-Allow-Origin "*"
     </FilesMatch>
     ```
2. **Flatsome 3.20+ SVG Icon System**:
   - In Flatsome 3.20+, icons are rendered dynamically via SVG using `Flatsome_Icon`.
   - Go to **Flatsome > Advanced > Maintenance** and click **Clear Transient Cache** to force icon cache regeneration.

---

## 3. Customizer Settings / Layout Disappeared After Clone

### Symptoms
After cloning a site to a new domain or staging environment, the site reverts to raw default styling; colors, logos, and custom header layouts disappear.

### Diagnosis & Fixes
1. **Child Theme Folder Renamed**:
   - If the old site used `flatsome-child` and the clone uses `my-new-child`, WordPress stores theme options in `theme_mods_<folder_name>`.
   - *Fix*: Export theme options from the source site via **Flatsome > Backup and Import** and import them into the cloned site.
2. **Database Serialized Data Was Corrupted**:
   - If a plain SQL `REPLACE()` was executed on `wp_options` or `wp_postmeta`, the string character count mismatch invalidates the serialized array.
   - *Fix*: Restore the database backup and re-run search & replace using **WP-CLI** (`wp search-replace --precise --recurse-objects`) or **Better Search Replace**.

---

## 4. "Your theme contains outdated copies of WooCommerce template files"

### Symptoms
WooCommerce displays an admin notice that template files in the theme are out of date.

### Diagnosis & Fixes
1. Check if the parent Flatsome theme is updated to the latest version. UX-Themes quickly updates parent templates with every WooCommerce major release.
2. If using a **child theme**, inspect whether custom copies of WooCommerce templates were placed inside `flatsome-child/woocommerce/`.
3. Compare the child theme's overridden file with the latest version from `flatsome/woocommerce/` and update version headers and markup diffs accordingly.

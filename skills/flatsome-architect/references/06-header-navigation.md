# Header Builder and navigation

## Header

Use Header Builder for site-header architecture. The supplied theme snapshot contains
separate top/main/bottom header parts plus native header elements for logo, menu icon,
account, cart, contact, search, social, wishlist, buttons and more.

Do not recreate the global header inside a page Section unless the target site truly
uses page-local header content.

## Responsive header

UX Themes' Header Builder documentation notes that mobile and tablet share the same
header settings in that interface. Always verify the installed version and actual
render before assuming desktop/tablet/mobile equivalence.

## Menus

Use WordPress menu locations and Flatsome navigation rather than hard-coded page links.
For mobile, Flatsome supports sidebar-menu configuration. A separate mobile sidebar
menu can be used when reference architecture requires it.

## Mega menu

Official docs describe the modern mega-menu workflow as:

1. create a unique UX Block;
2. edit the WordPress menu item;
3. enable its Design and select that Block;
4. edit the Block with UX Builder.

If a main menu is also assigned to the mobile menu location, child items can appear in
sidebar navigation; separate desktop/mobile navigation is possible.

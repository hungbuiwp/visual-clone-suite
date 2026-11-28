# CSS Evidence Research Sources — V8.3

Reviewed for this upgrade:

- https://github.com/painty/CSS-Used-ChromeExt
- https://chromewebstore.google.com/detail/css-used/cdopjfddjlonogibjahpnmjpoangjfff
- https://developer.mozilla.org/en-US/docs/Web/API/Window/getComputedStyle
- Chrome DevTools Protocol DOMSnapshot/CSS concepts

Source-derived facts retained in the workflow:

- CSS Used extracts rules used by the selected DOM and descendants.
- It has a Preview mode.
- Results reflect the current DOM/state.
- ancestor-dependent selectors can lose context if the ancestor is outside the selection.
- ancestor-defined CSS custom properties are a documented limitation.
- current repository package metadata identifies version 3.0.0 and PostCSS parsing dependencies.

Visual Clone Suite code below is an independent implementation; no CSS Used source code is redistributed.

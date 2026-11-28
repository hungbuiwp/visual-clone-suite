# Asset Matrix + Contact Sheet V10

Image identity is part of structure.

Workflow:

```text
collect assets
→ SHA-256 + dimensions + filename
→ contact sheet
→ semantic usage mapping
→ DEV asset mapping
```

Required checks include:

- missing expected asset;
- duplicated asset where REF uses distinct assets;
- wrong order;
- correct identity but wrong crop;
- baked visual primitive duplicated by DOM;
- placeholder/stock substitution.

Asset identity is checked before crop/object-position.

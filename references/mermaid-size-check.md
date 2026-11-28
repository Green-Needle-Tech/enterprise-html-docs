# Mermaid Diagram Size Verification

## When to Use

After rendering any HTML document containing Mermaid diagrams, run this check to verify diagrams are readable (not cramped/shrunken) and stay within their containers (no clipping or overflow).

## Root Cause of Tiny Diagrams

When `.mermaid-wrapper` uses `display: flex`, the child `<pre class="mermaid">` has no intrinsic width and shrinks to content size (~300px). The SVG's `width: 100%` then resolves against that shrunken `<pre>`, producing tiny diagrams even when `useMaxWidth: true` is set.

**The fix is CSS, not Mermaid config:** set `width: 100% !important` on `.mermaid-wrapper .mermaid`. Do NOT remove `useMaxWidth: true` to compensate — that causes overflow. The canonical combination is:

```css
.mermaid-wrapper { display: flex; justify-content: center; overflow-x: auto; margin-bottom: 16px; padding: 12px 0; }
.mermaid-wrapper .mermaid { font-size: 15px !important; width: 100% !important; }
.mermaid-wrapper svg { max-width: 100% !important; height: auto !important; }
```

```javascript
mermaid.initialize({
  startOnLoad: true,
  theme: "default", // or "dark" for dark-theme docs
  securityLevel: "loose",
  flowchart: { useMaxWidth: true, htmlLabels: true, curve: "basis", nodeSpacing: 50, rankSpacing: 60 }
});
```

## Automated CDP Check (Recommended on Constrained VMs)

When Playwright or `browser_exec` hits V8 OOM on the 3.3 MB inline Mermaid bundle, run the bundled CDP verifier (uses direct Chromium CDP over Python `websockets`, allocates a free port, and cleans up Chromium in `finally`):

```bash
# Copy to /root/ first if the source lives under ~/.hermes/cache (snap Chromium restriction)
python3 scripts/check_mermaid_sizes.py /root/<doc>.html
```

It launches `chromium-browser --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage --window-size=1280,900 --remote-debugging-port=<port> about:blank`, reads the page websocket URL from `http://localhost:<port>/json` (use `localhost`, not a bracketed IP literal), navigates to the `file://` URL, waits 8s for Mermaid rendering, evaluates the measurement snippet via `Runtime.evaluate`, prints a JSON array with `status: "PASS" | "FAIL"` per diagram, and exits `0` only if every diagram passes.

## JS Measurement Snippet

Embedded in `scripts/check_mermaid_sizes.py` (also usable manually via DevTools or CDP `Runtime.evaluate`):

```javascript
(() => {
  const wrappers = document.querySelectorAll('.mermaid-wrapper');
  const results = [];
  wrappers.forEach((wrapper, i) => {
    const pre = wrapper.querySelector('.mermaid');
    const svg = wrapper.querySelector('svg');
    const container = wrapper.closest('.diagram-card') || wrapper;
    const containerRect = container.getBoundingClientRect();
    const wrapperRect = wrapper.getBoundingClientRect();
    const preRect = pre ? pre.getBoundingClientRect() : { width: 0, height: 0 };
    const issues = [];

    const dataProcessed = pre ? pre.getAttribute('data-processed') : null;
    if (dataProcessed !== 'true') issues.push('not rendered (data-processed != true)');
    if (!svg) {
      issues.push('no <svg> element found inside .mermaid-wrapper');
      results.push({ index: i, status: 'FAIL', issues });
      return;
    }
    if (svg.querySelector('g.error-icon')) issues.push('Mermaid syntax error icon rendered');

    const svgRect = svg.getBoundingClientRect();
    const svgWidth = Math.round(svgRect.width);
    const svgHeight = Math.round(svgRect.height);
    const preWidth = Math.round(preRect.width);
    const wrapperWidth = Math.round(wrapperRect.width);
    const containerWidth = Math.round(containerRect.width);

    const vbAttr = svg.getAttribute('viewBox') || '';
    const vbParts = vbAttr.trim().split(/[\s,]+/).map(Number);
    const vbWidth = vbParts.length === 4 && !Number.isNaN(vbParts[2]) ? vbParts[2] : 0;

    if (preWidth < wrapperWidth - 50) {
      issues.push(`shrunken <pre> (${preWidth}px vs wrapper ${wrapperWidth}px)`);
    }
    if (svgWidth > containerWidth + 2) {
      issues.push(`horizontal overflow (svg ${svgWidth}px > container ${containerWidth}px)`);
    }
    if (svgWidth < 200 || svgHeight < 60) {
      issues.push(`too small (${svgWidth}x${svgHeight}px; min 200x60px)`);
    }
    const aspectRatio = svgHeight > 0 ? +(svgWidth / svgHeight).toFixed(2) : 999;
    if (aspectRatio > 10) issues.push(`extreme aspect ratio (${aspectRatio}:1 > 10:1)`);

    let scale = null;
    if (vbWidth > 0) {
      scale = +(svgWidth / vbWidth).toFixed(2);
      if (vbWidth > 400 && scale < 0.35) {
        issues.push(`over-shrunk (scale ${scale} < 0.35 on viewBox width ${Math.round(vbWidth)})`);
      }
      const targetWidth = Math.min(vbWidth, wrapperWidth);
      if (targetWidth > 0 && svgWidth < targetWidth * 0.8) {
        issues.push(`undersized (${svgWidth}px < 80% of target ${Math.round(targetWidth)}px)`);
      }
    }

    results.push({
      index: i,
      status: issues.length === 0 ? 'PASS' : 'FAIL',
      svgWidth, svgHeight, preWidth, wrapperWidth, containerWidth,
      viewBox: vbAttr, scale, aspectRatio, dataProcessed, issues
    });
  });
  return JSON.stringify(results);
})()
```

## Pass/Fail Criteria

| Check | Pass Condition | Reason |
|---|---|---|
| Diagram rendered | `dataProcessed === "true"` | Mermaid processed the `<pre>` block |
| No syntax error | `svg.querySelector('g.error-icon') === null` | Avoids silent Mermaid bomb/error icon |
| Pre fills wrapper | `preWidth >= wrapperWidth - 50` | Flex child `<pre>` is not shrunken |
| No overflow | `svgWidth <= containerWidth + 2` | SVG fits inside card/wrapper |
| Minimum size | `svgWidth >= 200` and `svgHeight >= 60` | Diagram is not collapsed |
| Natural fill ratio | `svgWidth >= Math.min(vbWidth, wrapperWidth) * 0.8` | Fills container without false-failing narrow vertical (`TD`) diagrams |
| Not over-shrunk | `scale >= 0.35` when `vbWidth > 400` | Text inside wide diagrams remains legible |
| Aspect ratio | `svgWidth / svgHeight <= 10` | Prevents unreadable horizontal ribbons |

## Fixes for Common Failures

- **Shrunken `<pre>` (e.g. 300px in a 700px card):** add `width: 100% !important` to `.mermaid-wrapper .mermaid`.
- **SVG overflows container:** keep `useMaxWidth: true` in Mermaid config AND `max-width: 100% !important` on `.mermaid-wrapper svg`. Never set `max-width: none`.
- **Over-shrunk (`scale < 0.35`) or extreme aspect ratio (`> 10:1`):** switch `flowchart LR` to `flowchart TD`, wrap wide chains into subgraphs, or split into two focused diagrams.
- **Syntax error icon (`g.error-icon`):** quote all node labels (`A["Label"]`), avoid raw `[` / `]` inside labels, and use explicit subgraph IDs (`subgraph S1["Title"]`).

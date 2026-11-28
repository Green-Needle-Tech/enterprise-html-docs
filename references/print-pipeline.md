# Print Pipeline Reference

## Automated Preparation (Recommended)

Use `scripts/prepare_print.py` to run the mandatory pre-flight enterprise compliance gate, strip heading Lucide SVG icons safely, remove unused `<script>` blocks, inject A4 `@page` CSS (light or `--dark`), and warn about unsupported WeasyPrint CSS (`display: grid`, flex `gap:`, or unrendered Mermaid blocks):

```bash
python3 scripts/prepare_print.py \
  -i <HOME>/enterprise-document/<PROJECT>/<DocumentID>-v1_0_0.html \
  -o <HOME>/enterprise-document/<PROJECT>/<DocumentID>-v1_0_0_print.html
# Add --dark for dark-theme HTML documents

weasyprint <DocumentID>-v1_0_0_print.html <DocumentID>-v1_0_0.pdf
```

> **Mermaid diagrams in WeasyPrint:** WeasyPrint does **not** execute JavaScript. If the document contains `<pre class="mermaid">` diagrams, pre-render the DOM with headless Chromium first (`chromium-browser --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage --dump-dom 'file:///root/<doc>.html' > /root/<doc>_rendered.html`) so the inline `<svg>` diagrams are baked into the HTML before running `prepare_print.py` and `weasyprint`.

## A4 `@page` CSS Template (Light Mode)

Key design rules embedded in this template (matches `scripts/prepare_print.py`):
- **No `position: running(hdr)` on the logo header:** keep `header.gnt-header` (logo + 7-field `.doc-frontmatter`) as a normal in-body block on page 1 so the logo never clips or collides with page-1 body text.
- **Text-only running header on pages 2+:** `@top-center` prints `DOC-ID · Version · Title`, suppressed on page 1 via `@page :first { @top-center { content: none; } }`.
- **No flex `gap` or `display: grid`:** all spacing uses margins on children so WeasyPrint renders accurately without warnings.

```css
@page {
  size: A4;
  margin: 18mm 14mm 20mm 14mm;
  @top-center {
    content: "DOC-TS-PROJ-2026-1023-01 · Version v1_0_0 · Document Title";
    font-size: 7.5pt;
    color: #6B7280;
    border-bottom: 0.5pt solid #D1D5DB;
    padding-bottom: 2mm;
    width: 100%;
  }
  @bottom-center {
    content: "Page " counter(page) " of " counter(pages);
    font-size: 7.5pt;
    color: #6B7280;
  }
}
@page :first {
  margin-top: 10mm;
  @top-center { content: none; }
}

:root {
  --bg: #FFFFFF; --surface: #F7F7F5; --ink: #1A1A2E; --body: #37352F;
  --muted: #6B7280; --line: #D1D5DB; --line-soft: #EDECE9; --accent: #5333FF;
  --warn: #D97706; --good: #059669; --bad: #DC2626; --info: #2563EB;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', 'Source Sans 3', system-ui, sans-serif;
  color: var(--body); background: #FFFFFF; line-height: 1.45; font-size: 9.5pt;
}
body { padding: 0; max-width: none; margin: 0; }

header.gnt-header {
  display: flex; align-items: flex-start; justify-content: space-between;
  padding-bottom: 4mm; border-bottom: 0.75pt solid var(--line); margin-bottom: 5mm;
}
.gnt-logo { height: 10mm; width: auto; max-width: 65mm; display: block; flex-shrink: 0; margin-right: 6mm; }
.doc-frontmatter {
  flex: 1; min-width: 0; text-align: right; line-height: 1.35;
  font-size: 7.5pt; color: var(--muted); overflow-wrap: anywhere;
}
.doc-frontmatter .fm-id { font-weight: 600; color: var(--ink); }
.doc-frontmatter .fm-title { font-size: 8.5pt; font-weight: 600; color: var(--ink); }

h1 { font-size: 20pt; font-weight: 700; color: var(--ink); letter-spacing: -0.01em; margin: 0 0 4mm; page-break-after: avoid; break-after: avoid; }
h2 {
  font-size: 13pt; font-weight: 600; color: var(--ink); margin: 7mm 0 2.5mm;
  border-bottom: 1pt solid var(--accent); padding-bottom: 1.5mm;
  page-break-after: avoid; break-after: avoid;
}
h3 { font-size: 10.5pt; font-weight: 600; color: var(--ink); margin: 4.5mm 0 1.5mm; page-break-after: avoid; break-after: avoid; }
p { font-size: 9pt; line-height: 1.5; margin: 1.5mm 0 2.5mm; color: var(--body); }
.subtitle { color: var(--muted); font-size: 8.5pt; margin: 1.5mm 0 4mm; }
code { font-family: 'JetBrains Mono', ui-monospace, Menlo, monospace; background: #F3F4F6; color: #EB5757; padding: 0.4mm 1.2mm; border-radius: 1.5pt; font-size: 84%; }

.icon { display: none !important; }

.legend { display: flex; flex-wrap: wrap; margin: 3mm 0 5mm; padding: 2mm 3mm; background: #F9FAFB; border: 0.5pt solid var(--line); border-radius: 2pt; page-break-inside: avoid; }
.legend-item { display: flex; align-items: center; font-size: 8pt; margin-right: 5mm; margin-bottom: 1mm; }
.dot { width: 2mm; height: 2mm; border-radius: 50%; margin-right: 1.5mm; }

.diagram-card { background: #FFFFFF; border: 0.5pt solid var(--line); border-radius: 2pt; padding: 3mm; margin: 2mm 0 4mm; page-break-inside: avoid; break-inside: avoid; }
.diagram-card svg { width: 100%; height: auto; display: block; max-height: 140mm; }

table { width: 100%; border-collapse: collapse; margin: 2mm 0 5mm; font-size: 7.8pt; page-break-inside: auto; }
th { background: #F3F4F6; color: var(--ink); padding: 1.5mm 2mm; text-align: left; font-weight: 600; border: 0.5pt solid var(--line); font-size: 8pt; }
td { padding: 1.5mm 2mm; border: 0.5pt solid var(--line); vertical-align: top; color: var(--body); word-wrap: break-word; overflow-wrap: break-word; }
tr { page-break-inside: avoid; break-inside: avoid; }

#approval-signoff { page-break-inside: avoid; break-inside: avoid; }
.signoff-table td { padding: 5mm 2.5mm; min-height: 10mm; }

.note, .callout {
  background: #F7F6F3; border-left: 1.5pt solid var(--warn);
  padding: 2.5mm 3mm; border-radius: 1pt; margin: 2mm 0 4mm;
  font-size: 8.5pt; color: var(--body); page-break-inside: avoid; break-inside: avoid;
}
.note > .icon, .callout > .icon { display: none !important; }

.doc-footer { font-size: 7pt; color: var(--muted); margin-top: 6mm; font-style: italic; border-top: 0.5pt solid var(--line); padding-top: 3mm; }
```

## Safe Heading Icon Stripping (Depth-Counting)

Naive regex `<svg class="icon">.*?</svg>` fails on nested SVGs (leaving orphan `</svg>` tags), and naive heading regex `<(h2|h3)>` misses headings with attributes like `<h2 id="sec-1">`. `scripts/prepare_print.py` uses this safe implementation (handles `class="icon"` at any attribute position, nested `<svg>`, self-closing tags, and unclosed-tag termination):

```python
import re

def strip_icon_svgs(text: str) -> str:
    """Remove <svg ... class="...icon...">...</svg> blocks, including nested SVGs."""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if text.startswith("<svg", i) and (i + 4 == n or text[i + 4] in " \t\r\n>/"):
            open_end = text.find(">", i)
            if open_end == -1:
                out.append(text[i:])
                break
            open_tag = text[i : open_end + 1]
            if re.search(r'\bclass\s*=\s*["\'][^"\']*\bicon\b[^"\']*["\']', open_tag):
                if open_tag.endswith("/>"):
                    i = open_end + 1
                    continue
                depth, j = 1, open_end + 1
                while j < n and depth > 0:
                    if text.startswith("<svg", j) and (j + 4 == n or text[j + 4] in " \t\r\n>/"):
                        inner_end = text.find(">", j)
                        if inner_end == -1:
                            j = n
                            break
                        if not text[j : inner_end + 1].endswith("/>"):
                            depth += 1
                        j = inner_end + 1
                    elif text.startswith("</svg>", j):
                        depth -= 1
                        j += 6
                    else:
                        j += 1
                i = j
                continue
        out.append(text[i])
        i += 1
    return "".join(out)

def strip_heading_icons(doc: str) -> str:
    def _clean(m: re.Match[str]) -> str:
        return f"<{m.group(1)}{m.group(2)}>{strip_icon_svgs(m.group(3)).lstrip()}</{m.group(1)}>"
    doc = re.sub(r"<(h[23])(\b[^>]*)>(.*?)</\1>", _clean, doc, flags=re.IGNORECASE | re.DOTALL)
    return re.sub(r"(<h[23]\b[^>]*>)\s*</svg>\s*", r"\1", doc, flags=re.IGNORECASE)
```

> **Note when swapping `<style>` blocks via `re.sub`:** always pass a `lambda _: f"<style>\n{print_css}</style>"` replacement so backslashes in CSS (such as Unicode escapes in `content:`) are never interpreted as regex group escapes.

## WeasyPrint Quirks & Conversions

### Known Warnings
- `Ignored 'display: grid'` — WeasyPrint does NOT support CSS Grid. Grid containers silently collapse into vertical stacks. Convert all grids to flexbox before rendering.
- `Ignored 'gap: M'` — WeasyPrint ignores `gap` on flex containers too. Replace with `margin` on children (half the gap value on each side).
- `Invalid media type '(max-width: 640px)'` — WeasyPrint ignores bare feature `@media` queries. Wrap in `@media screen and (max-width: 640px)` or remove.
- Large base64 images or unused `<script>` bundles increase memory usage; strip `<script>` blocks before running WeasyPrint.

### Grid → Flexbox Conversion Pattern

```css
/* BEFORE */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 0.75rem;
  margin-bottom: 1.5rem;
}

/* AFTER (WeasyPrint-safe) */
.stats-grid {
  display: flex;
  flex-wrap: wrap;
  margin-bottom: 1.5rem;
}
.stats-grid .stat {
  flex: 1 1 160px;
  margin: 0.375rem;
}
```

Replace flex `gap` with child margins:

```css
/* BEFORE */
.card-row { display: flex; flex-wrap: wrap; gap: 0.75rem; }

/* AFTER */
.card-row { display: flex; flex-wrap: wrap; }
.card-row > * { margin-right: 0.75rem; margin-bottom: 0.75rem; }
```

### Dark-Theme HTML → PDF (No Light Print Override)

When converting a dark-themed HTML document (`#0D1117` background) to PDF via WeasyPrint, do NOT add a `@media print` override that forces white backgrounds. A print override leaves dark-theme CSS variables (`--text-muted`, `--border`) and semantic cell colors (`td.green`, `td.warn`, `td.red`) intact, producing invisible text on white. Run `scripts/prepare_print.py --dark` — it strips `@media print` blocks and adds dark-compatible `@page` margins and page counters.

### Wide-Table Overflow (10+ Columns)

Under `table-layout: auto`, tables with many columns can silently clip past the right A4 margin without any WeasyPrint warning. For tables wider than ~8 columns:
- Set `table-layout: fixed` with an explicit `<colgroup>` whose percentage widths sum to `100%`.
- Step down font size (e.g. `7.8pt` → `6.8pt`) and shorten verbose headers (`"Meets Expectations"` → `"Meets Exp."`).
- Keep `word-wrap: break-word; overflow-wrap: break-word` on `td`.

## PDF Verification

```bash
pdfinfo <DocumentID>-v1_0_0.pdf
# Verify: Page count, Page size = 595.276 x 841.89 pts (A4)
```

Save the PDF beside the HTML versions in `<HOME>/enterprise-document/<PROJECT>/` with the matching filename (`<DocumentID>-v<major>_<minor>_<patch>.pdf`).

**Visual verification (two passes, both required):** `pdfinfo` verifies page count and size, not layout.
1. **Structure pass (contact sheet):** `pdftoppm -png -r 60 output.pdf /tmp/lo`, stitch with PIL into a 4-column contact sheet, inspect with `vision_analyze` to catch blank pages, missing page counters, and gross breakage.
2. **Layout pass (per-page, high-res):** inspect the first 2–3 pages, any page holding the widest table, and the final page at 110 dpi, checking explicitly for overlapping elements, margin overflow, clipped columns, and header/title collision:

```bash
pdftoppm -png -r 110 -f 1 -l 3 output.pdf /tmp/hi
```

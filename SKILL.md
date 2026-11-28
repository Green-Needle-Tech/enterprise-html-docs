---
name: enterprise-html-docs
description: "Use when creating, editing, converting Markdown to, or exporting PDF from styled self-contained enterprise HTML documents."
---

# Enterprise HTML Documents

> **Scope boundary:** this skill covers static styled DOCUMENTS. If the deliverable is an interactive app with JS state (practice exam, quiz, calculator, dashboard), use `interactive-html-apps` instead — the enterprise document frame (frontmatter, sign-off, glossary, version history) does not apply to apps.

## When to Use

- Creating a new styled enterprise HTML document (workflow doc, technical spec, architecture doc, CR, effort statement, report, meeting plan)
- Converting a Markdown (`.md`) file into a compliant enterprise HTML deliverable
- Iterating on an existing HTML doc (adding/removing sections, theme conversion, restyling — see `references/editing-existing-docs.md`)
- Generating Jira or Rough Estimate (`ES`) cost/effort reports (see `references/jira-cost-estimation.md`)
- Generating print-friendly A4 HTML + PDF via WeasyPrint (see `references/print-pipeline.md`)

## Bundled Scripts

| Script | Purpose |
|---|---|
| `scripts/build_doc.py` | Injects `LOGO_B64` (light/dark) and optional `MERMAID_JS` (with `<\/script` escape and count assertions) from scratch HTML to final path |
| `scripts/verify_doc.py` | Full batch compliance verifier (tag balance, self-contained deps, 7-field frontmatter, filename match, placeholders, sign-off, `--from-markdown`, `--theme-check`) |
| `scripts/extract_prose.py` | `HTMLParser`-based prose extractor for `sloptrim` scoring (skips code/scripts/styles/frontmatter/sign-off; reports word count) |
| `scripts/prepare_print.py` | Runs pre-flight compliance gate, safely strips heading SVG icons & `<script>`, applies A4 print CSS (or `--dark` mode), flags WeasyPrint CSS hazards |
| `scripts/check_mermaid_sizes.py` | Low-memory Chromium CDP verifier for rendered Mermaid SVG sizing & syntax errors |

## New Document Build Procedure

1. **Resolve inputs:** author name from the Hermes user profile (ask if absent), DOC ID (`DOC-<TYPE>-<PROJECT>-YYYY-MMDD-NN`), and target directory `<HOME>/enterprise-document/<PROJECT>/` (create if missing).
2. **Author in scratch:** write the full HTML to `/root/.hermes/cache/scratch/<name>.html` via `write_file` using two placeholder markers: `LOGO_B64` inside `<img src="data:image/svg+xml;base64,LOGO_B64" class="gnt-logo" ...>` and `MERMAID_JS` as the sole content of the Mermaid `<script>` tag (omit `MERMAID_JS` for diagram-free docs). Never paste 48 KB of base64 or 3.3 MB of JS through `write_file`/`patch`.
3. **Inject assets & batch-verify:** run `scripts/build_doc.py` to inject the logo and Mermaid bundle into the final file in `<HOME>/enterprise-document/<PROJECT>/`, then immediately run `scripts/verify_doc.py` (add `--from-markdown` for `.md` conversions).
4. **Render-verify locally:** copy the final HTML to `/root/<name>.html` (snap Chromium reads `/root` fine; `~/.hermes/cache` is unreadable), run `chromium-browser --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage --dump-dom` for structural checks and `--screenshot=/root/<name>.png --window-size=1280,<height>` for `vision_analyze`. If the doc has Mermaid diagrams, run `scripts/check_mermaid_sizes.py /root/<name>.html`. Delete probe files from `/root` afterward.
5. **Sloptrim pre-delivery de-AI pass:** mandatory for all documents with authored prose paragraphs (skip for pure data tables, forms, or blank templates). Extract prose via `scripts/extract_prose.py`, score with `detect.py`, rewrite flagged prose in-place, re-score to ≤ 25, then re-run `scripts/verify_doc.py` before delivery.

## Naming & Attribution Rules (MANDATORY)

- **Never mention "Iris-SPM"** anywhere in a generated document — no references, examples, code samples, or metadata.
- **Dynamic author attribution:** resolve the author from the Hermes user profile (`user` memory store) or explicit user instruction. Never use an agent name or placeholder. Ask the user if no name is available.
- **Document ID format (mandatory on every doc):** `DOC-<TYPE>-<PROJECT>-YYYY-MMDD-NN`
  - Example: `DOC-CR-GE-2026-0828-01` (`TYPE` = doc type code, `PROJECT` = short project code, `YYYY-MMDD` = date, `NN` = zero-padded sequence per type+project).
- **Filename = Document ID + version suffix:** `<DocumentID>-v<major>_<minor>_<patch>.<ext>`, e.g. `DOC-CR-GE-2026-0828-01-v1_0_0.html` (or `.pdf`/`.docx`). Never use descriptive filenames; underscores keep versions filesystem-safe.
- **Save location:** `<HOME>/enterprise-document/<PROJECT>/` (create base and project folders if missing). `<HOME>` is `/root` if writable, otherwise `$HOME` (e.g. `/home/ubuntu`).

## Frontmatter Header Block (MANDATORY)

Every enterprise document must include a standardized 7-field frontmatter block inside `<header class="gnt-header">` (right of the GNT logo, or directly below the header above `<h1>`). **All 7 fields are ALWAYS present in this exact order — never omit, reorder, merge, or relabel any field.**

**Canonical HTML structure** — always `class="doc-frontmatter"` (never `meta`, `doc-meta`, `meta-block`, or ad-hoc variants):

```html
<header class="gnt-header">
  <img src="data:image/svg+xml;base64,LOGO_B64" class="gnt-logo" alt="Green Needle Tech" />
  <div class="doc-frontmatter">
    <div class="fm-id">DOC-BA-EAT-2026-1023-01</div>
    <div class="fm-title">Inventory System Revamp Proposal</div>
    <div class="fm-version">Version v1_0_0</div>
    <div class="fm-date">2026-10-23</div>
    <div class="fm-project">Project: GNT-EAT</div>
    <div class="fm-status">Status: Draft — For Review</div>
    <div class="fm-author">Prepared By: GNT-BA</div>
  </div>
</header>
```

**Canonical header CSS (built-in flex overflow protection):**
```css
header.gnt-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 24px; padding-bottom: 16px; border-bottom: 1px solid var(--line); margin-bottom: 24px; }
.gnt-logo { height: 42px; width: auto; max-width: 280px; flex-shrink: 0; }
.doc-frontmatter { flex: 1; min-width: 0; text-align: right; color: var(--muted); font-size: 13px; line-height: 1.45; overflow-wrap: anywhere; }
.doc-frontmatter .fm-id, .doc-frontmatter .fm-title { color: var(--ink); font-weight: 600; }
```

**Field rules (in strict order):**
1. **Document ID (`fm-id`)** — `DOC-<TYPE>-<PROJECT>-YYYY-MMDD-NN`, plain, no label prefix.
2. **Title (`fm-title`)** — full document title, plain text, no label.
3. **Version (`fm-version`)** — literal `Version ` + underscore version matching filename suffix (e.g. `Version v1_0_0`).
4. **Date (`fm-date`)** — ISO `YYYY-MM-DD` (e.g. `2026-10-23`), no label.
5. **Project (`fm-project`)** — literal `Project: ` + project code (e.g. `Project: GNT-EAT`).
6. **Status (`fm-status`)** — literal `Status: ` + lifecycle status with em dash (e.g. `Status: Draft — For Review`, `Status: Final — Approved`).
7. **Prepared By (`fm-author`)** — literal `Prepared By: ` + resolved author name (e.g. `Alex Tan`) or user-specified role/team code (e.g. `GNT-BA`). Never an agent name, blank, or placeholder.

Keep `.doc-frontmatter` visible on screen and in print (never hide in `@media print`).

## Markdown → Enterprise HTML Conversion (MANDATORY Workflow)

**Never convert Markdown by rendering HTML fragments and pasting them into a template** — that breaks letterhead flexbox, duplicates titles, and leaks literal markdown syntax. Rebuild via the standard New Document Build Procedure and map elements programmatically:

### Letterhead Integrity Rules
1. **Rebuild letterhead from scratch:** standard `header.gnt-header` flex row (GNT logo left + 7-field `.doc-frontmatter` right). Derive `fm-title` from MD `#` H1; never inherit the MD's own title block, badges, or metadata lines into the header.
2. **Single-title rule:** the MD `#` H1 populates `.fm-title` and the single document `<h1>`. Delete any duplicate title, subtitle, or metadata lines carried at the top of the MD.
3. **Keep `<h1>` OUTSIDE `<header>`:** `<header>` holds only logo + `.doc-frontmatter`; `<h1>` sits below `<header>` so long titles never shrink the logo or overflow the flex row.
4. **Flex overflow protection:** keep `min-width: 0; flex: 1; overflow-wrap: anywhere` on `.doc-frontmatter` and `height: 42px; width: auto; flex-shrink: 0` on `.gnt-logo`.
5. **Spacing via CSS only:** strip consecutive blank lines, `<br>` stacks, and empty `<p>&nbsp;</p>` fillers from the source; let design-system margins control rhythm.

### Element Mapping (Zero Literal Markdown Allowed)

| Markdown source | Enterprise HTML target |
|---|---|
| `# Title` | `.fm-title` + single `<h1>` (demote any extra body `#` headings to `<h2>`) |
| `##` / `###` / `####` | `<h2 id="sec-N">` (with Lucide `.icon`) / `<h3>` / `<h4>` — strict nesting, no skipped levels |
| pipe table | `<table>` with standard table style — convert programmatically, never paste pipe text |
| `> blockquote` | Notion `.callout` / `.note` (left border, icon, `--surface` background) |
| fenced code block | `<pre><code>` with JetBrains Mono style |
| inline `` `code` `` | `<code>` inline style |
| `**bold**` / `*italic*` | `<strong>` / `<em>` |
| `-` / `1.` lists | `<ul>` / `<ol>` — no literal `-` bullets |
| `---` | `<hr class="divider">` or omit before an `<h2>` section break |
| `[text](url)` | `<a href="...">text</a>` — external citation links are permitted |

### Complete the Enterprise Frame & Verify
The MD source will lack enterprise boilerplate — ALWAYS generate the 7-field `.doc-frontmatter`, Approval & Sign-Off (filtered for relevance), Glossary, and Version History. Run `python3 scripts/verify_doc.py <doc.html> --from-markdown` (checks MD-remnant scan excluding `<script>`/`<style>`/`<code>`/`<pre>`, single `<h1>` matching `.fm-title`, `<h1>` outside `<header>`, and frame completeness), plus the 1280px headless-Chromium render check (header flex children do not overlap, logo rendered height ≤ 42px, header `scrollWidth == clientWidth`).

## Client-Facing Billing & CR Documents

- **Final figures only:** state billable hours/days directly. Never expose internal derivation math — no allocation factors (e.g. "x 1/3"), internal estimates, or before/after comparison columns.
- **Same-version iterative edits:** immediate content tweaks before final delivery keep the current version number; bump only when requested or re-delivered as a distinct iteration.
- **Standard CR section flow:** CR Overview → Background & Justification → Requested Change → Billable Breakdown → Rationale → Financial Summary → Approval & Sign-Off → Glossary → Version History.
- **Jira cost reports (`ES`):** use the ticket-type man-day model (Story=8, Task=4, Sub-Task=2, Epic=0 MD; blended rate) and ES structure in `references/jira-cost-estimation.md`.
- **RE (hours-based) cost estimates (`ES`):** use given per-role hours exactly (`cost = hours ÷ 8 × rate`) and display man-days to **3 decimals** (e.g. `428.125`) so totals reconcile. Sections: Exec Summary → Basis & Exclusions → By Discipline → By Feature Group (direct only; shared overhead separate) → Top 10 Drivers → Detailed Line Items → Illustrative Team/Timeline (only if omitted in RE; label illustrative) → Tech Stack → Financial Summary → Approval & Sign-Off (PM, Client Sponsor, Finance) → Glossary → Version History. (Local reference if present: `/root/enterprise-document/EMP/DOC-ES-EMP-2026-1012-01-v1_0_0.html`.)
- **Batch content edits:** apply multi-edit changes in Python using `(old, new, expected_count)` tuples with `raise SystemExit` on mismatch, then run `scripts/verify_doc.py`. **Pitfall:** never name the HTML string `html` in a script that imports `from html.parser import HTMLParser` — the import rebinds `html` to the stdlib module. Name it `doc`.

## Approval & Sign-Off Footer (MANDATORY)

Include `<section id="approval-signoff">` at the end of every enterprise document, ordered **Approval & Sign-Off → Glossary (when applicable) → Version History (always last)**. Columns: **Role | Name | Signature | Remarks | Date** — leave `Name`, `Signature`, `Remarks`, and `Date` blank for wet/digital signing.

The table below gives the **default maximum role set** by `TYPE` code; apply the **Relevance Filter** below to include only roles whose ownership intersects the document's content (union first for multi-type docs; use user-specified roles if given):

| Document Type | TYPE | Default Maximum Approver Roles |
|---|---|---|
| Change Request | `CR` | Project Manager, Solution Architect, Client Sponsor |
| Technical Specification | `TS` | Solution Architect, Technical Lead, Project Manager |
| Business Analysis / Requirements | `BA` | Business Analyst, Project Manager, Solution Architect |
| Meeting Minutes / Decision Record | `MM` | Project Manager, Attendees (Chair) |
| Project Plan / Schedule | `PP` | Project Manager, Client Sponsor |
| Risk Assessment | `RA` | Project Manager, Solution Architect, Risk Owner |
| Research / Investigation Report | `RES` | Solution Architect, Project Manager |
| Performance / Salary Assessment | `EVAL` | Project Manager, HR Lead (Compensation & Benefits), Finance Approver |
| Effort / Billing Statement | `ES` | Project Manager, Client Sponsor, Finance Approver |
| Architecture / Design Document | `AR` | Solution Architect, Technical Lead, Project Manager |
| Test Plan / Test Report | `TP` | Test Lead, Project Manager, Solution Architect |
| Release / Deployment Plan | `RP` | Release Manager, Solution Architect, Project Manager |
| Policy / Governance Document | `POL` | Governance Lead, Project Manager, Client Sponsor |
| General / Other | `GEN` | Project Manager, Solution Architect |

### Relevance Filter (MANDATORY)
Evaluate each default role against actual document content — exclude any role with no direct stake (minimum 1 role; if all are filtered out, fall back to the full default set and note why in chat).
- *Examples:* pure CSS restyling CR → drop SA (keep PM + Client Sponsor); non-technical research → drop SA (keep PM); schedule-only RA → drop SA (keep PM + Risk Owner); tool TS with no timeline/scope → drop PM (keep SA + Technical Lead).

**Role definitions:**
- **Project Manager (PM):** timeline, scope, and delivery accountability.
- **Solution Architect (SA):** technical design, feasibility, and architecture decisions.
- **Business Analyst (BA):** requirements elicitation, analysis, and traceability.
- **Technical Lead:** implementation approach and technical quality.
- **Client Sponsor:** business owner funding the project; final approval authority.
- **Finance Approver:** authorizes billing/invoicing figures (`ES`) and compensation/budget impact (`EVAL`).
- **HR Lead (Compensation & Benefits):** owns performance calibration, pay bands, and HR policy compliance (`EVAL`).
- **Attendees (Chair):** meeting chair / recorded attendees confirming decision accuracy (`MM`).
- **Test Lead:** test strategy, coverage, and quality gates.
- **Release Manager:** deployment risk, rollback, and release coordination.
- **Governance Lead:** policy compliance and audit trail.
- **Risk Owner:** accountable for identified risk mitigation.

```html
<section id="approval-signoff">
  <h2 id="sec-signoff"><svg class="icon" ...>...</svg> Approval &amp; Sign-Off</h2>
  <table class="signoff-table">
    <thead>
      <tr><th>Role</th><th>Name</th><th>Signature</th><th>Remarks</th><th>Date</th></tr>
    </thead>
    <tbody>
      <tr><td>Project Manager</td><td></td><td></td><td></td><td></td></tr>
    </tbody>
  </table>
</section>
```

**Styling & print:** give `Name`, `Signature`, `Remarks`, and `Date` cells `padding: 18px 12px` (`min-height: 36px`). Apply `page-break-inside: avoid; break-inside: avoid` on `#approval-signoff` so the table never splits across A4 pages.

## Design System (Notion-Style Light Mode)

| Token | Value | Usage |
|---|---|---|
| `--bg` | `#FFFFFF` | Page background |
| `--surface` | `#F7F7F5` | Cards, callouts, table headers |
| `--ink` | `#1A1A2E` | Headings, primary text |
| `--body` | `#37352F` | Body paragraphs (Notion near-black) |
| `--muted` | `#6B7280` | Subtitles, frontmatter, captions |
| `--line` | `#E5E7EB` | Table borders, dividers |
| `--line-soft` | `#EDECE9` | Card borders, subtle dividers |
| `--accent` | `#5333FF` | Links, H2 icons, traceability accents |
| `--hover` | `#F1F1EF` | Table row hover |
| `--warn` | `#D97706` | Callout border, warning badges |
| `--good` | `#059669` | Positive status / pass indicators |
| `--bad` | `#DC2626` | Error / risk / fail indicators |
| `--info` | `#2563EB` | Informational callouts / tags |

- **Font stack (no CDN):** `-apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", "Source Sans 3", system-ui, sans-serif`
- **Inline code:** `'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace`, `background: rgba(135,131,120,0.15); color: #EB5757; border-radius: 3px`
- **Callout (`.callout` / `.note`):** `background: #F7F6F3; border-left: 3px solid var(--warn); padding: 14px 16px; border-radius: 4px` (flex row with icon + content)
- **Table:** `border-collapse: collapse; border: 1px solid var(--line-soft); border-radius: 6px; overflow: hidden`; `th` on `var(--surface)`, `td` with `border-bottom: 1px solid var(--line-soft)`, row hover `var(--hover)`
- **Diagram card (`.diagram-card`):** `background: var(--surface); border: 1px solid var(--line-soft); border-radius: 8px; padding: 20px; overflow-x: auto`

## Inline Lucide Icons

Embed hand-tuned Lucide-style SVGs inline (no CDN): `viewBox="0 0 24 24"`, `fill="none"`, `stroke="currentColor"`, `stroke-width="2"`, `stroke-linecap="round"`, `stroke-linejoin="round"`. Always use a **single `<svg>` root** per icon (never nest `<svg>` inside `<svg class="icon">`).

```css
.icon { width: 1em; height: 1em; display: inline-block; vertical-align: -0.125em; stroke: currentColor; fill: none; stroke-width: 2; flex-shrink: 0; }
h2 > .icon { color: var(--accent); width: 24px; height: 24px; }
h3 > .icon { color: var(--muted); width: 16px; height: 16px; }
```

**H2 pattern:** `<h2 id="sec-N"><svg class="icon" viewBox="0 0 24 24">...</svg> Section Title</h2>`

**Common icons:** Overview (`file-text`), Timeline (`calendar`), Flow (`arrow-right`, `workflow`), Traceability (`link`), Stakeholders (`users`), Risk (`alert-triangle`), History (`clock`, `history`), Glossary (`book-open`, `message-square`), Storage (`database`), Approval (`check-circle`).

## GNT Logo Embedding

- **Source file:** `/root/assets/GNT_logo_clean_lightmode.svg` (36 KB, tight viewBox `0 0 7826 1663`).
- **Dark backgrounds (`#0A0A0A`, `#1A1A2E`, `#0D1117`):** do **NOT** use `GNT_logo_clean_darkmode.svg` — it has an A4 canvas viewBox (`0 0 21000 29700`) making the logo invisible at 42px. Instead, run `scripts/build_doc.py --theme dark`, which recolors `fill:black` in the lightmode SVG to `#E6EDF3` (or `--dark-logo-color`) before base64-encoding.
- **Embedding:** always base64-encode into `<img src="data:image/svg+xml;base64,..." class="gnt-logo" alt="Green Needle Tech" />` (~48 KB).
- **Default sizing:** `height: 42px; max-width: 280px` (apply exact user multipliers when requested, e.g. 1.5× = `63px / 420px`).
- **Header layout:** flexbox with logo left and the 7-field `.doc-frontmatter` block right.

## Diagrams: Mermaid.js Standard (Inline Embedding)

Inline embedding is **MANDATORY** (never `<script src=...>`). Only embed Mermaid when the document actually contains diagrams (~3.4 MB impact).

```css
.mermaid-wrapper { display: flex; justify-content: center; overflow-x: auto; margin-bottom: 16px; padding: 12px 0; }
.mermaid-wrapper .mermaid { font-size: 15px !important; width: 100% !important; }
.mermaid-wrapper svg { max-width: 100% !important; height: auto !important; }
```

`width: 100% !important` on `.mermaid` is **MANDATORY** — without it, the `<pre>` flex child shrinks to ~300px and produces tiny diagrams.

**Embed procedure:**
1. Source bundle: `/root/assets/mermaid.min.js` (mermaid@10). If missing: `curl -sL -o /root/assets/mermaid.min.js https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js`.
2. Put `MERMAID_JS` inside `<script>MERMAID_JS</script>` and inject via `scripts/build_doc.py` (which escapes `</script` → `<\/script` and asserts count `== 1`).
3. Initialize AFTER the bundle script:
   ```javascript
   mermaid.initialize({
     startOnLoad: true,
     theme: "default", // or "dark" matching document theme
     securityLevel: "loose",
     flowchart: { useMaxWidth: true, htmlLabels: true, curve: "basis", nodeSpacing: 50, rankSpacing: 60 }
   });
   ```

**Critical Mermaid Syntax Guardrails:**
1. **Quote all node labels:** `A["Step 1: Go Build"] --> B{"Passed?"}`.
2. **No raw square brackets inside labels:** avoid nested `[` / `]` in text; use plain text or `&#91;` / `&#93;`.
3. **Explicit subgraph IDs & quoted titles:** `subgraph L1["L1: Local Context"]`.

## Theme Variants (Dark ↔ Light)

A theme-converted copy of an existing doc is a **minor version bump** (new file e.g. `v1_1_0`, prior version preserved, version-history row added). Convert programmatically:
1. Swap `:root` tokens (dark `#0D1117/#161B22/#1C2129/#E6EDF3/#8B949E/#30363D/#21262D` ↔ light `#FFFFFF/#F7F7F5/#F1F1EF/#1A1A2E/#6B7280/#E5E7EB/#EDECE9` — the last pair is `--line-soft`), keeping `--accent` and mapping semantic colors (`--good` `#3FB950`↔`#059669`, `--bad` `#F85149`↔`#DC2626`, `--warn` `#D29922`↔`#B45309`, `--info` `#58A6FF`↔`#2563EB`).
2. Swap body text (`#E6EDF3` ↔ `#37352F`), inline code (`#FF7B72` ↔ `#EB5757`), and **every hard-coded color outside the token block — hex AND `rgba(...)`**: callout background (`#F7F6F3` light ↔ dark surface), inline-code background, tag/badge backgrounds, gradient stops. Apply each swap via `assert doc.count(old) == n` tuples so a drifted selector fails loudly instead of silently skipping.
3. **Accent contrast:** the light-mode accent `#5333FF` is nearly unreadable on dark backgrounds — re-tune it for the dark variant (e.g. `#7C6CFF`) and exclude the old accent value from the dark-remnant survivor list, since that change is intentional. Every other source-theme hex must still be absent.
4. Re-inject the theme-appropriate logo via `scripts/build_doc.py --theme light|dark`.
5. Update version markers in `<title>`, `.doc-frontmatter`, footer, and prepend the new version as the **top row** of Version History (sorted descending; bold current/top and v1.0.0/bottom).
6. Run `python3 scripts/verify_doc.py <doc.html> --theme-check light|dark` to confirm zero leftover hex tokens from the opposite theme, then render-verify.
7. **Content-integrity check — use a word-level diff, not a string compare.** A naive equality check on stripped text always fails because the CSS color swaps, version markers, and the new version-history row are expected differences. Instead: strip tags and base64 from both versions, normalize version strings to a placeholder, then `difflib.SequenceMatcher` on word lists — every opcode must map to a change on the intended-changes list (token block, hard-coded colors, version markers, history row); anything else is accidental content loss.

## Versioning Convention

| Change Type | Version Bump | File Action | Example |
|---|---|---|---|
| Major restructure / role model change | Major (`v1→v2`) | New file | `DOC-CR-GE-2026-0828-01-v2_0_0.html` |
| New section, lifecycle/theme variant, glossary | Minor (`v1.5→v1.6`) | **New file**, preserve prior | `DOC-CR-GE-2026-0828-01-v1_6_0.html` |
| Typo fix, table fix, CSS tweak | Patch (`v1.6.0→v1.6.1`) | **Rename** existing file | `DOC-CR-GE-2026-0828-01-v1_6_1.html` |

- Never delete or overwrite prior major/minor versions; preserve lifecycle variants (e.g. 8-week vs 24-week) as first-class versions.
- Always include a **Version History** table (last section) **sorted in strictly descending SemVer order** (newest/current version in the top row, oldest `v1.0.0` in the bottom row; bold the current top row and `v1.0.0` bottom row). Always include a **Glossary** for architecture, comparison matrices, specs, and converted docs.
- Update `<title>`, `.doc-frontmatter`, footer, and prepend the new version row to Version History on every bump.

## Print-Friendly HTML + PDF Pipeline

See `references/print-pipeline.md` for full A4 CSS, wide-table rules, and visual QA commands.

1. **Mandatory pre-flight compliance gate + transform:** run `scripts/prepare_print.py -i <src.html> -o <src_print.html>` (add `--dark` for dark-theme docs). This verifies all mandatory enterprise elements (GNT logo, 7-field frontmatter, sign-off, glossary, version history), strips heading Lucide SVGs & `<script>` blocks, injects the A4 `@page` CSS (in-body logo header on page 1 + text-only `@top-center` running header on pages 2+ so logos never clip), and flags WeasyPrint hazards.
2. **Mermaid diagrams:** WeasyPrint does NOT execute JS — if the doc has Mermaid diagrams, bake rendered SVGs first via `chromium-browser --headless=new --no-sandbox --disable-gpu --disable-dev-shm-usage --dump-dom 'file:///root/<doc>.html' > /root/<doc>_rendered.html`, then run `prepare_print.py`.
3. **WeasyPrint CSS rules:** convert all `display: grid` to `display: flex; flex-wrap: wrap` + child `flex: 1 1 <min>px; margin: <half-gap>`; replace flex `gap` with child margins; wrap responsive `@media (max-width: ...)` in `@media screen and (...)`; constrain diagram SVG height to `max-height: 140mm`; for dark-theme PDFs, never add a light `@media print` override (`--dark` strips it).
4. **Render & verify:** `weasyprint <src_print.html> <DocumentID>-v<maj>_<min>_<patch>.pdf`, confirm A4 dimensions via `pdfinfo`, then run **both** visual passes (60-dpi contact sheet + 110-dpi per-page inspection of pages 1–3, widest tables, and final page).

## Sloptrim Pre-Delivery Pass

Mandatory for all documents with authored prose paragraphs (skip for pure data tables, fillable forms, or placeholder-only templates). Uses the `sloptrim` skill at `~/.hermes/skills/productivity/sloptrim/`.

1. **Extract prose cleanly:** `python3 scripts/extract_prose.py <doc.html> -o /tmp/extracted_text.txt` (uses `HTMLParser`, decodes entities, skips scripts/styles/code/frontmatter/sign-off, and prints prose word count).
2. **Score:** `python3 ~/.hermes/skills/productivity/sloptrim/scripts/detect.py /tmp/extracted_text.txt` and check `ai_tell_score`:
   - `≤ 20` (clean): skip rewrite, deliver.
   - `21–40` (light tells): targeted edits to flagged spans only, re-score.
   - `> 40` (mixed/heavy): rewrite prose paragraphs in plain/clear business style, re-score.
3. **Rewrite in-place:** edit text content between tags using exact `str.replace()` with `(old, new, expected_count)` assertions. **Never** run `detect.py --clean` on the HTML file (corrupts attributes/URIs). Preserve all numbers, units, dates, proper nouns, citations, hyphenated terms, and HTML structure.
4. **Re-score & verify:** re-extract via `extract_prose.py`, confirm `ai_tell_score ≤ 25` (max 2 loops), prose word count `≤ 1.25×` original, all key figures intact, and `python3 scripts/verify_doc.py <doc.html>` still passes with zero errors.

## Self-Contained Requirements

Documents open locally via `file://` on Windows. Every deliverable must be a single standalone `.html` file:
- **No external CSS, JS, fonts, images, or embedded docs:** no `<link>`, `<script src=...>`, `@import`, Google Fonts, external `<img src="http...">`, `<iframe>`, `<object>`, or `<embed>`.
- **Permitted URLs:** SVG namespace `http://www.w3.org/2000/svg` and citation hyperlinks `<a href="https://...">`.
- **Cache-bust meta tag:** include `<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate" />`.

## Verification Checklist

Before delivering any HTML version:
1. **Tag balance:** zero unclosed or mismatched tags (`HTMLParser`, skipping void elements).
2. **Self-contained (render deps only):** zero `<link`, `<script src=`, `@import`, `fonts.googleapis`, `<iframe`, `<object`, `<embed`, or external `<img src="http...` after stripping `<script>` blocks (citation `<a>` links allowed).
3. **Version markers & order:** `<title>`, `.doc-frontmatter`, footer, and the top row of Version History all match the current version, and Version History rows are sorted strictly **descending** (newest first, `v1.0.0` last).
4. **Section count:** `<h2>` count matches authored sections + Approval & Sign-Off + Glossary + Version History (never assert a guessed count).
5. **Content integrity:** key phrases and figures from prior version/source preserved.
6. **No placeholders:** zero `LOGO_B64`, `MERMAID_JS`, `PLACEHOLDER`, `TODO` (case-sensitive; Jira `"TO DO"` allowed), `XXX`, `TBD`, `AUTHOR_NAME`, or `{{...}}` after stripping `<script>` and base64 URIs.
7. **File size:** record size (~48 KB for logo; ~3.4 MB if Mermaid embedded).
8. **Approval & Sign-Off:** `#approval-signoff` + `.signoff-table` present with only content-relevant approver roles (per Relevance Filter), 5 columns, and blank Name/Signature/Remarks/Date cells.
9. **Batch script:** run `python3 scripts/verify_doc.py <doc.html>` — automates checks 1–8 plus the 7-field `.doc-frontmatter` order/format/filename check, descending Version History order, and `Iris-SPM` prohibition in one pass.
10. **Real browser render:** render at 1280px in headless Chromium (`--dump-dom` + `--screenshot=/root/<name>.png --window-size=1280,<height>`) and inspect crops with `vision_analyze`.
    - *Local `file://` note:* cloud browser tools block `file://`; use system Chromium with probe files directly under `/root/` (snap Chromium redirects `/tmp` writes into `/tmp/snap-private-tmp/snap.chromium/tmp/`).
    - *Vision-unavailable fallback:* if `vision_analyze` errors (e.g. OpenRouter guardrail), run PIL RGB probes asserting (a) non-blank frame, (b) dark pixels in top-left logo region (~280×50px), (c) accent color pixels present, and (d) dark pixels in footer rows, paired with `--dump-dom` greps; state in summary that inspection was programmatic.
11. **Mermaid diagram size check:** if diagrams exist, run `python3 scripts/check_mermaid_sizes.py /root/<name>.html` (see `references/mermaid-size-check.md`). Every diagram must return `status: "PASS"` (rendered, no `g.error-icon`, unshrunk `<pre>`, no overflow, readable scale/aspect ratio). Fix layout and re-run until all pass.
12. **Sloptrim de-AI check:** if authored prose exists, confirm `ai_tell_score ≤ 25`, prose word count `≤ 1.25×`, key figures preserved, and `verify_doc.py` still passes.
13. **Markdown-conversion check (`.md` sources only):** run `verify_doc.py --from-markdown` (zero MD remnants, single `<h1>` matching `.fm-title`, `<h1>` outside `<header>`, complete enterprise frame) plus header flex alignment render check.

## Pitfalls

1. **Nested SVG icons** — wrapping `<svg>` inside `<svg class="icon">` breaks tag balance; use one `<svg>` root and depth-counting stripping (`scripts/prepare_print.py`).
2. **WeasyPrint ignores `display: grid` and flex `gap`** — grids collapse vertically; convert to `display: flex; flex-wrap: wrap` with child margins (`references/print-pipeline.md`).
3. **Large asset injection** — never paste 48 KB base64 or 3.3 MB JS via `patch`; use `LOGO_B64`/`MERMAID_JS` markers + `scripts/build_doc.py`.
4. **Version history order & bookend** — always sort rows **descending** (newest/current version on top, `v1.0.0` at the bottom), bolding only the current top row and `v1.0.0` bottom row; intermediate rows stay regular weight.
5. **Restoring from wrong source** — when restoring a prior variant (e.g. 24-week vs 8-week), copy from the original saved file, not a derived copy.
6. **Orphan `</svg>` after icon stripping** — clean with `re.sub(r'(<h[23]\b[^>]*>)\s*</svg>\s*', r'\1', doc)` (handled by `scripts/prepare_print.py`).
7. **URL scan false positives on citations** — scan for render dependencies, not all `https?://` links (`verify_doc.py` handles this).
8. **Mermaid bundle false positives** — the 3.3 MB inline JS contains `"Syntax error in text"`, `error-icon`, and `<iframe`. Always strip `<script>` blocks before grep checks; detect real Mermaid errors via `<g class="error-icon"`.
9. **HTMLParser void-element false positives** — `<meta />`, `<img />`, `<br />` trigger `handle_endtag`; skip HTML5 void elements (`verify_doc.py` handles this).
10. **Placeholder false positives** — strip `<script>` and `data:...;base64,...` (`xml:space="preserve"` encodes to `tbd`), and match `TODO` case-sensitively so Jira `"TO DO"` passes.
11. **Dark-theme `@media print` contrast loss** — white-background print overrides leave dark CSS variables invisible; remove `@media print` (`scripts/prepare_print.py --dark`).
12. **Chromium OOM on 3.3 MB Mermaid bundle** — Playwright / `--screenshot` may hit V8 OOM on ≤ 4 vCPU VMs. Do not loop retries: switch immediately to `--dump-dom` for structure and `scripts/check_mermaid_sizes.py` (direct CDP) for diagram sizing.
13. **Mermaid `<pre>` flex shrinking** — set `width: 100% !important` on `.mermaid-wrapper .mermaid` AND keep `useMaxWidth: true` + `max-width: 100% !important` on SVG.
14. **Unescaped angle-bracket placeholders in prose/code** — literal `<prompt>`, `<name>`, `<id>` inside `<code>` or `<td>` break HTMLParser tag balance (`mismatch: expected prompt, got code`). Always entity-escape at authoring time: `&lt;prompt&gt;`.
15. **Entity injection via `execute_code`** — literal `&lt;` / `&gt;` inside tool code payloads can arrive pre-normalized, making `str.replace('<prompt>', '&lt;prompt&gt;')` a silent no-op. Build entities via `chr(38) + 'lt;'` and `chr(38) + 'gt;'` and assert replacement count > 0.
16. **Screenshot height guessing & `%run`** — Chromium `--screenshot` has no full-page flag; surplus `--window-size` height renders as white space at the bottom (shrink height and re-render, not a failure). Run Python scripts with `exec(open(path).read())` — `%run` raises `SyntaxError` in `execute_code`.
17. **Vision model false-positive clipping** — verify suspected clipping against the real DOM (`scrollWidth` vs `clientWidth` on document & table wrappers via an onload `<pre id="probe">` + `--dump-dom`) before editing layout.
18. **`detect.py` on raw HTML under-scores** — raw tags/CSS dilute AI-tell scores by ~20–30%. Always run `detect.py` on extracted prose from `scripts/extract_prose.py`.
19. **`detect.py --clean` breaks HTML** — `--clean` mutates tag attributes and data URIs. Never run it on `.html` files; rewrite prose in-place with counted `str.replace()`.
20. **Sloptrim must preserve HTML structure** — never alter tags, attributes, or nesting during prose edits; re-run `scripts/verify_doc.py` afterward.
21. **Sloptrim 1.25× word limit is prose-only** — measure before/after word counts via `scripts/extract_prose.py`, not raw HTML byte size.
22. **WeasyPrint does not execute JavaScript** — raw `<pre class="mermaid">` blocks will appear as plain code in PDFs unless pre-rendered to inline `<svg>` via headless Chromium `--dump-dom` before running `prepare_print.py` / `weasyprint`.

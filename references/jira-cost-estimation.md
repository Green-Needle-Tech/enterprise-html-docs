# Jira Cost Estimation Model

Reference for generating development cost reports from Jira ticket exports. Used when the user provides a Jira ticket table (Markdown or CSV) and asks for a cost/effort report as an enterprise HTML document (document type `ES` — Effort/Billing Statement).

## Man-Day Estimation by Ticket Type

Effort is estimated using a ticket-type-based weight model. Each Jira ticket type carries a standard effort weight reflecting typical scope for offshore development:

| Ticket Type | Man-Days / Ticket | Rationale |
|---|---|---|
| Epic | 0 | Container/parent — effort is captured in child Stories/Tasks, not double-counted |
| Story | 8 | Full-stack feature: backend API + frontend UI + integration testing |
| Task | 4 | Single-domain development: either backend or frontend, including unit testing |
| Sub-Task | 2 | Focused sub-item: small enhancement, validation change, or minor fix |

## Daily Rate

- **Blended Vietnam offshore rate: USD $120/man-day** — mid-level engineer, development effort only.
- Excludes QA, DevOps, PM, and BA overhead.
- Individual developer rates may vary by seniority; the blended rate is for estimation, not invoicing line-items.

## Parsing Jira Markdown Tables

Jira exports arrive as pipe-delimited Markdown tables. Split on `|` and parse cells rather than relying on rigid `\s+` regex spacing — `\s+(.*?)\s+` silently drops rows with empty cells (unassigned tickets) or compact spacing:

```python
import re

KEY_LINK_RE = re.compile(r"^\[([A-Z][A-Z0-9_]*-\d+)\]\(([^)]+)\)$")
ISO_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?$")

def parse_jira_markdown_row(line: str) -> dict[str, str] | None:
    stripped = line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|")):
        return None
    cells = [c.strip() for c in stripped.strip("|").split("|")]
    if len(cells) != 9:
        return None
    ticket_type, key_col, summary, assignee, reporter, priority, status, created, updated = cells
    km = KEY_LINK_RE.match(key_col)
    if not km or not ISO_TS_RE.match(created) or not ISO_TS_RE.match(updated):
        return None
    return {
        "type": ticket_type,
        "key": km.group(1),
        "url": km.group(2),
        "summary": summary,
        "assignee": assignee or "Unassigned",
        "reporter": reporter or "Unknown",
        "priority": priority,
        "status": status,
        "created": created,
        "updated": updated,
    }
```

Fields captured: `type`, `key`, `url`, `summary`, `assignee`, `reporter`, `priority`, `status`, `created`, `updated`.

- **Empty assignee field:** Jira exports use empty or whitespace-only cells for unassigned tickets. Normalize to `"Unassigned"` (handled above).
- **`"Former user"`:** Represents developers who have left the team. Keep in the breakdown and note in the report that these are departed contributors.
- **Verification pitfall:** Jira status `"TO DO"` must not trigger false-positive placeholder alerts — `scripts/verify_doc.py` matches `TODO` case-sensitively so `"TO DO"` passes cleanly.

## Cost Breakdown Dimensions

Generate these breakdown tables in the report:

1. **By Developer** — tickets, man-days, cost, % of total. Sort by man-days descending.
2. **By Status** — group Jira statuses into delivery phases (map unrecognised workflow statuses into an explicit **Other / Unmapped** bucket so no tickets are silently dropped from totals):
   - **Delivered:** `ON UAT`, `Dev Done`, `Done`, `Closed`
   - **In Progress:** `On Develop`, `Code Review`, `In Progress`, `In Review`
   - **Backlog:** `TO DO`, `Open`, `Backlog`
   - **Other / Unmapped:** any workflow status not listed above (display exact status name in notes)
3. **By Ticket Type** — count, man-days, cost, % of total.
4. **By Month (Created date)** — monthly trend of tickets created and effort estimated.
5. **Ticket Inventory** — top N tickets (50) ranked by man-days, with Jira link, assignee, priority, status.

## Report Structure (ES Document Type)

Standard sections for a Jira cost report:

1. Executive Summary — stat cards (total tickets, total MD, daily rate, total cost, delivered/in-progress/backlog split, active developer count)
2. Estimation Methodology — type-weight table + basis-of-estimate callout + exclusions disclaimer
3. Cost Breakdown by Developer — table + top contributors callout
4. Cost Breakdown by Status — table + delivery status callout
5. Monthly Effort Trend — table + peak period callout
6. Ticket Inventory (Top 50) — detail table with Jira links
7. Financial Summary — stat cards (total/delivered/in-progress/backlog cost) + priority distribution table + important notes callout
8. Approval & Sign-Off — Project Manager, Client Sponsor, Finance Approver (`ES` default roles, filtered for relevance)
9. Glossary — define MD, blended rate, ticket types, Jira statuses, project acronym
10. Version History

## Adjusting the Model

The type-based weights and daily rate are defaults. If the user specifies different rates or a more granular estimation method (e.g., story points, actual timesheets), use those instead. Always state the basis clearly in the Estimation Methodology section so the client understands what the figures represent.

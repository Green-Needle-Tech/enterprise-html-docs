# Editing Existing HTML Docs — Session Notes (2026-08-20)

## Corruption pitfall: `read_file` round-trip

When removing sections from an existing HTML doc, reading the file with `read_file` and writing its returned `content` back to disk corrupts the file because `read_file` output carries line-number prefixes (`N|content`), breaking HTML layout across every line.

**Rule:** never write `read_file`'s returned content back to disk. Edit via:
- the `patch` tool (find/replace), or
- a Python script using `with open(..., encoding='utf-8')` read → modify → write.

**Recovery recipe** (verified working):
```python
import re
from pathlib import Path

p = Path("<HOME>/enterprise-document/<PROJECT>/<file>.html")
lines = p.read_text(encoding="utf-8").splitlines()
# Sanity check: confirm prefixes appear uniformly before stripping globally
clean = [re.sub(r"^(\d+\|){1,2}", "", line) for line in lines]
p.write_text("\n".join(clean) + "\n", encoding="utf-8")
```
Then verify: first line is `<!DOCTYPE html>`, no `\n\d+\|` regex hits, removed sections are absent, and `python3 scripts/verify_doc.py <file>.html` passes with zero tag-balance errors.

> **Note:** `hermes_tools` `read_file` may return a metadata dict without a `content` key in sandboxed `execute_code` contexts — another reason to prefer plain `Path.read_text(encoding="utf-8")` / `open()` there.

## Scope rule for removal requests

A "remove X" request means literal scope only: delete exactly the named sections including their tables and callouts; no renumbering, restructuring, or version bump unless asked. (Example: removing "Compensation & Location", "What Success Looks Like", and "Hiring Process" left a clean Nice to Have → Version History flow.)

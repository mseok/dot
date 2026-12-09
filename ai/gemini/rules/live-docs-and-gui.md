---
trigger: model_decision
description: Use for live shared documents (Overleaf, Google Docs, Figma), desktop and browser automation, Hancom HWP/HWPX, KakaoTalk read-only AX, HTML previews, and Antigravity's molecular structure viewer and interactive widgets.
---

# Live Shared Documents, GUI Automation, and HTML Delivery

For interactive molecular structures, open the `science` plugin's [Biomolecular Structure Viewer](sidecar://science/biomolecular_structure_viewer/ui.html) with a `.cif` or `.pdb` in the artifact directory. For figures or Remote Control, use the existing PyMOL environment (`~/.cache/pymol-oss/env`) and the project's RDKit environment with `concept-figure` or `nature-figure`. Use `generative_ui` for widgets and omit the `U+E200` marker.

- **Live shared documents (Overleaf, Google Docs, Figma)**:
  - Read from an export or local copy, never by select-all or keystrokes in the live editor.
  - Edit only the assigned target region, one writer per file, replacing content in place with no hidden duplicate frames or pages. Each change set applied to a live shared document requires its own user go-ahead.
  - Never upload a whole source file (especially `.tex`) over a live shared project: prepare targeted replacements with `~/dot/bin/shared-doc-apply` (`hash`, `plan`, `verify`) and confirm in the saved live document with a fresh export.
  - If an edit lands in the wrong target inside a live document, repair it with one targeted inverse edit or version history, never repeated undo, and report it. Never weaken a user-stated or venue-required specification (font, physical mm width, live text) to work around a tool limit; hand over local artifacts with exact manual steps if blocked.
- **Desktop, browser and app safety**:
  - Act only in a dedicated background tab, profile or agent-owned window unless the user explicitly asks to act in their visible app; verify the frontmost target and read dialog action/destination before any click that moves, overwrites or deletes a source.
  - Menu paths, setting names and product limits must come from the app's own files, official docs or a screenshot inspected in this turn; otherwise ask for a screenshot. Give GUI and remote calls explicit timeouts; use stall timeouts rather than wall-clock caps that discard partial transfers.
  - **Hancom (한글 / HWP)**: never script native Hancom while the user's own documents are open. Use the `hwp-agent-edit` skill (`hwp-browser` loopback MCP on ports `8766-8775`) on copies, verify first-page layout via `node scripts/native-quicklook.mjs`, and if authorized for native PDF export on macOS use **파일 → PDF로 저장하기…** (never the system print sheet).
  - **KakaoTalk**: strictly read-only across all rooms (including restricted group rooms noted in `~/.codex/host-context.md`) — never type, paste, press keys, set field values or send; background reading/attachment saving follows `~/.codex/host-context.md`.
- **HTML deliverables**:
  - Publish standalone HTML reports and `html-research-deck` slides on this Mac mini via `python3 /Volumes/ExternalSSD/Services/html-preview/publish.py /abs/path/file.html` (read `/Volumes/ExternalSSD/Services/html-preview/README.md`), surfacing the MacBook HTTPS link first and the Mac mini local fallback second. Note that Tailscale Serve URLs time out from the Mac mini itself; verify locally via `http://127.0.0.1:<port>`.

# Project report

The report exists in two formats, because two different handouts were issued. They share
the same underlying content and evidence; they differ in chapter order, heading sizes, page
geometry and reference style. Neither is generated from the other at submission time — both
are maintained, and `format-2` is composed from `format-1` by `build_format2.py`.

| Folder | What it is |
| --- | --- |
| `format-1/` | Eight chapters: Introduction, Analysis and Requirements, Module Description, System Design, Implementation, Testing, Tools and Technologies, Conclusion. IEEE numbered references. |
| `format-2/` | Eleven chapters following the second handout: adds System Analysis, Output Screens and Further Enhancements as chapters of their own, and uses an alphabetical author-title-publisher-year bibliography. |
| `sources/` | The earlier working documents the two formats were assembled from. Kept for provenance; not submitted. |

Each format folder holds `PROJECT-REPORT.md`, which is the editable source, and
`PROJECT-REPORT.docx`, which is built from it and is what gets imported into a word
processor.

## Which one to submit

Check the handout. Format 2 is the stricter of the two: Times New Roman 12 with headings at
14 and subheadings at 13, margins of 4 cm left, 2 cm right and 3 cm top and bottom, no colons
in any heading, and a minimum of 30 pages.

## Figures and diagrams

| Path | Used by |
| --- | --- |
| `../evidence/diagrams/format-1/` | Format 1 diagrams, rendered from its own Mermaid sources |
| `../evidence/diagrams/format-2/` | Format 2 diagrams, which include the object, collaboration and control-flow diagrams the second handout requires |
| `../evidence/screenshots/report/` | Portal screenshots, shared by both formats |

Diagrams are rendered from the Mermaid blocks in the report itself, so editing a diagram
means editing the report and re-rendering:

```bash
cd apps/portal
VERIDEPLOY_RENDER_DIAGRAMS=1 \
  VERIDEPLOY_REPORT_FILE=../../docs/report/format-2/PROJECT-REPORT.md \
  VERIDEPLOY_DIAGRAM_OUT=../../docs/evidence/diagrams/format-2 \
  npx playwright test e2e/render-diagrams.spec.ts
```

Screenshots come from `e2e/report-screenshots.spec.ts`, run against a seeded portal with
`VERIDEPLOY_HIDPI=1` so the figures stay sharp in print.

## Before submitting

The three front pages of format 2 are reserved: the title page and bonafide certificate are
placeholders to replace, and the acknowledgement is written. The table of contents is
generated in the word processor from the heading styles, not stored in the file.

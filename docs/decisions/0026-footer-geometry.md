# ADR 0026 — Share the status line and progress rail sizes at build time

## Context

Reader reserves different amounts of space above the footer. On a short phone
screen Chat moved down when progress disappeared, but its height limit still
reserved the rail. Changing the status line also required updating independent
lengths in two stylesheets.

## Decision

Define the desktop and phone sizes in [the footer configuration](../../web/footer.config.mjs).
Tailwind resolves them to lengths in [the controls stylesheet](../../web/src/styles.css)
at build time. This keeps the existing limit on custom CSS properties and lets
each view choose its own clearance.

Find, queue and Chat reserve the rail only while it is present and visible.
Chat fills the available height up to its cap. Find keeps a separate margin.
The other views reserve the status line and their existing spacing. The status
line includes the bottom safe area, as do the overlays, article padding and
phone explorer and panel sheets.

## Consequences

Changing a size requires rebuilding the controls. The bundle manifest tracks
the configuration. [The geometry test](../../tests/web_footer_geometry.cjs)
measures the shipped styles on both sides of the 700 px breakpoint.

# L2 source palette and seeded strategy demonstration

![Equal-scale mock comparison](comparison.png)

The original [synthetic portrait PNG](reference.png) and [SVG](reference.svg)
contain gradual skin-like shades, dark facial features, a dominant soft
background, a red accent and transparent margins. The image is independent
of the target pixel grid. It has no relation to the owner's private portrait.

- [Desktop palette setup](setup-desktop.png)
- [Mobile palette setup](setup-mobile.png)
- [Desktop strategy comparison](strategies-desktop.png)
- [Mobile strategy comparison](strategies-mobile.png)
- [Exported mock experiment](mock-experiment.zip)

The browser QA generated an automatic source-derived palette, locked an
existing swatch, rapidly changed the desired count, sampled the normalized
source at desktop fit and mobile 512px zoom, and regenerated 12 colours
while retaining the locks. The live preview before creation byte-matched
the saved baseline. All three drafts used the same saved reference,
32×32 target, framing and palette. Freehand has no seed, Guided and
Hybrid use the exact baseline, and a later accepted-version refinement
uses the accepted Guided candidate. The export contains the frame,
immutable baseline, proposals, reviewed previews, strategy/prompt/input
hash provenance and revision history. Guided was accepted, Hybrid was
rejected after becoming stale, and the selected accepted region was refined.

All artwork candidates in this export are deterministic simulations.
They demonstrate distinct input strategies and reviewed state transitions.
Actual artistic evaluation requires separately authorized live jobs.

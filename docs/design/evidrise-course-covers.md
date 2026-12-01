# Evidrise programme and course covers

The approved direction is a professional business-book cover: clear title typography,
subject-specific conceptual photography and orange/charcoal/ivory publishing design.
The exact brand spelling is **Evidrise**. Do not use all capitals or LearnHub on covers.
Use flat 16:10 artwork, with generous safe margins so titles survive the catalogue cards.

The current bundle contains three learning-area covers and seven programme covers.
The user deferred individual course artwork until the actual Bunny/live inventory is
linked. Information-only modules inherit their programme cover, or their learning-area
cover where there is no programme. This is editable in the console. The separate
AI in Marketing sample remains a style reference, outside the imported cover bundle.

Final originals: `output/kbc-catalogue-20261201/images/*-v3-evidrise.png`.
WebP production copies: `backend/apps/catalog/data/images/`.
Exact generation/edit recipes: `backend/apps/catalog/data/cover-prompts.json`.
Artwork was generated and corrected with built-in ImageGen. Earlier variants remain
in output; production uses only the assets listed in `kbc_images.json`.

## Reusable prompt for the next course-inventory phase

```text
Use case: stylized-concept.
Create a finished premium professional course cover for Evidrise, with the visual
quality and crafted typography of a modern business textbook jacket.
Flat full-bleed artwork, wide landscape 16:10; no physical book or device mockup.
Exact main title: "{ACTUAL_COURSE_TITLE}".
Optional smaller label, only if confirmed: "{LEVEL_OR_COURSE_TYPE}".
Exact small brand word: "Evidrise" (capital E, all remaining letters lowercase).
No other writing, invented awards or accreditation seals.

Actual verified course topics: {ACTUAL_TOPICS_FROM_THE_LINKED_COURSE}.
Create this distinct visual subject: {SUBJECT_SPECIFIC_VISUAL_IDEA}.
Integrate photograph-quality imagery with restrained conceptual graphics.
Palette: orange #ea802d, deep charcoal #1f262e, warm ivory #f9f8f6.
Strong editorial hierarchy, legible title, superb contrast, deliberate asymmetry,
safe margins, subtle print texture and a polished professional publishing aesthetic.
Avoid ceramic still-life sculptures, blank pedestals, horses, birds, country flags,
maps, university crests, fake credentials, watermarks, extra text and random letters.
One complete cover, not a contact sheet. Do not imply a real lecturer is pictured.
```

For a text correction, inspect the existing image first, then ask ImageGen to change
only the specific word while preserving all other type, imagery, layout and colour.
Save the corrected original as a new sibling version before packaging it as WebP.

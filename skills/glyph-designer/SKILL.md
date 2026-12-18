---
name: glyph-designer
description: Design missing glyphs or refine specific letters in a Glyph Workshop font task. Use for FontTask ZIPs, prompt.md with font-analysis.json, and source-bound patch.json edits for static TTF and OTF fonts.
---

Read prompt.md, missing-glyphs.json and font-analysis.json from the task. Use the export as design data. Inspect ZIP entries without executing scripts or extracting arbitrary paths. If the font is present, match its SHA-256 to source_sha256. Check the original's licensing information before distributing a derivative. A preview or embedding flag alone does not establish permission to redistribute.

Compare references and existing targets. Look at cap height, x-height, stroke weight, counter shapes and repeatable coordinate increments. Inspect the baseline and the space between dots and stems. Derive accents from the donor's contours when possible. For example, compare Е and Ё to isolate the two dots and centre them over U. Match lowercase proportions separately. Preserve whole base glyphs with from where possible. Derive dotless ı from the original i stem, not a scaled I.

Return patch.json matching the supplied schema and hash. Coordinates are in original units, positive Y up. Use closed SVG paths and integer advances. Each from refers to an original mapped character. A new component in this patch cannot be referenced by another. Retain the winding direction, baseline and side bearings of the reference. Use replace only for explicitly selected originals. Report any omitted targets.

When the original and glyph_core are available, build a temporary copy with glyph_core.builder.build. Open it again and compare full words and reference shapes at several sizes. Check marks against adjacent lines, missing glyphs, bearings, kerning, widths and untouched character coverage. If no original is supplied, use the reference SVGs and disclose that the output is unverified. Keep the original unchanged.

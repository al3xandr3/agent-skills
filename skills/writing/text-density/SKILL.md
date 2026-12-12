---
name: text-density
description: "Measure the information density of any text: how many distinct ideas it holds, how many core points a summary can't drop, how short a faithful summary can be, and what it repeats. Use when the user asks about signal vs noise, information density, how dense or padded a text is, how many points it would take to summarize, how much is actually in a book, article or note, or wants to compare texts by how much content they carry."
license: MIT
compatibility: "Needs Python 3 (standard library only)."
---

# text-density: information density of a text

The text is broken into idea units, repeats are merged, each unique idea is ranked, and then summaries at doubling word budgets show how short a summary can be and still keep most ideas. A script does the counting and checking; you do the reading and judging.

Script: `scripts/density.py` in this skill's folder. Run it with `python scripts/density.py <command>` from the skill folder, or give its full path.

## What the user gets

| Measure | Meaning |
|---|---|
| Unique ideas | Idea units after merging repeats |
| Core points | Ideas a summary can't drop without changing what a reader takes away. This answers "10 points or 100?" |
| Density | Unique ideas per 100 words: how tightly it is written |
| W90 core / W90 all | Smallest word budget tried whose summary keeps ≥ 90% of core / all ideas: how much content there is. "Not reached within an N-word budget" means no summary tried got there; it says nothing about budgets not tried |
| Compression | Source words ÷ W90. **Core compression is the signal-vs-noise headline**: how much shorter the essential content can be said. Near 1× means almost every word carries content; high means padding |
| Repetition | (unique + unplanned repeats) ÷ unique; 1.00 means nothing is said twice by accident. Intentional repeats are listed but not counted. Padding usually shows up as high compression, not as repetition: vague filler adds no units at all |
| Repeated ideas, trim candidates | Listed separately, for the writer to decide |

## Procedure

1. **Prep.** Save pasted text to a file first, then run:
   `density.py prep <file>`
   It creates a fresh private workdir in the system temp folder and prints its path; use that path as `<workdir>` below. It writes `source.txt`, numbered `sentences.txt`, and `prep.json`, and prints the grain and chunk plan. Never reuse a workdir for a new run: `prep` refuses one that already holds `units.json`, `coverage.json` or `report.json`.
2. **Extract units** into `<workdir>/units.json` (schema below), one chunk at a time for long texts, following the unit rubric. Give each unit the sentence ids it comes from. Never invent a unit to fill the file: if the text has none (a greeting, a bare question), write `{"units": []}`, skip steps 3–7, and the report shows 0 ideas with W90, compression and repetition as n/a.
3. **Mark repeats.** When a unit restates an earlier one (same content, any wording, anywhere in the text), keep it as its own entry with `repeat_of` set to the first id. It needs only `id`, `text`, `sentences`, `repeat_of`; the script copies tier and type from the original. For texts with several chunks, do a merge pass across chunks after extraction. Set `"intentional": true` and a short `why` when the repeat does a job: a conclusion restating the thesis, a recap, the closing Point in a PREP answer, deliberate emphasis in speech. Omitting `intentional` means false.
   A sentence that conflicts with another (different date, number or status) is not a repeat: extract it as its own unit and name the conflict in your reading in step 8.
4. **Rank each unique unit** with the tier rubric.
5. **List trim candidates**: sentences you would consider cutting, each with a reason such as "restates [4] without adding anything", "hedge with no content", "throat-clearing opener". To flag only part of a sentence, add a `phrase` copied from it. Do not list questions, transitions, signposting or emphasis that help the reader follow. They are not trim candidates just because they add no new unit.
6. **Write summaries** at budgets 25, 50, 100, 200, … doubling. The last budget is the source word count (`prep` prints it), never more. Stop after the first budget where both core and all coverage reach 90%, or after the source-length budget. Each summary:
   - is plain readable prose or bullets a stranger could understand without the source;
   - uses no invented abbreviations, codes or symbols to squeeze content in; standard units and symbols (%, s, dB, km, $) are fine;
   - tries to keep as many units as fit, core first, then support, then detail;
   - stays at or under its budget. Words are runs of letters and digits; hyphens and apostrophes join a word, while slashes, dots and em dashes split it, so URLs and paths count as several words. Draft the summaries into `coverage.json`, then run `density.py count <workdir>` to check every budget before judging; it exits nonzero on any problem.
7. **Judge coverage** into `<workdir>/coverage.json`. A unit is kept only if a reader of the summary alone would learn its full content, including its essential qualifiers (see the unit rubric). Partial means not kept. Every kept unit needs a verbatim `quote` from the summary that contains the unit's subject, claim and essential qualifiers, not just a matching keyword; the script rejects quotes it can't find, so re-judge any summary you edit afterwards. Judge strictly; when your harness can spawn subagents, give the judging to a fresh agent that sees only `units.json` and the summaries, not the source.
8. **Report.** Run `density.py report <workdir>`. Fix any validation errors it prints and rerun. Show the user its Markdown, then add at most three lines of your own reading: what drives the density, the biggest repeat, the most useful cut.
   For several texts, run `density.py compare <workdir1> <workdir2> …`.
9. **Clean up.** After reporting (and after `compare`, for several texts), delete each workdir: it holds a plain copy of the source text.

## Unit rubric

- One unit = one subject + one predicate + its essential qualifiers. A qualifier is essential when dropping it makes the unit false or misleading: numbers, conditions, time, scope.
  - "Rome, founded in 753 BC, became an empire" → 2 units: Rome was founded in 753 BC; Rome became an empire.
  - "Sales rose 12% in Q3 in Europe" → 1 unit: the figure, quarter and region belong together.
  - "At its annual summit, Acme launched X" → "Acme launched X" plus, if the occasion matters, a separate detail unit "the launch was at its annual summit". Occasion and setting are not essential qualifiers.
- Types: `fact`, `event` (something happens in a story), `claim` (an opinion or thesis), `argument` (a reason or evidence for a claim), `recommendation`, `instruction`, `definition`, `other`. Narrative events, recommendations and instructions count as content just like facts.
- Not units: pure transitions ("Now let's turn to…"), questions that only set up an answer, greetings, sign-offs, table header rows, license or boilerplate lines. Rhetorical questions that assert something count as the claim they make. Headings are not units unless they hold information missing from the body; extract that as a detail unit.
- Vague promotional claims with nothing checkable ("a bold new approach", "uniquely positioned") are units only if they state a specific claim; otherwise list them as trim candidates.
- Attributed opinions: who holds the opinion (person's role or organization) is an essential qualifier; the exact name is not.
- Split coordinated claims ("X and Y are both true") into separate units. Keep a modifier inside its unit when it can't stand alone.
- Partial repeats: when a sentence restates part of an earlier unit and adds something new, split it. The restated part is a repeat; the new part is a new unit.
- Tables, lists, file trees and command lines: one unit per row, item or file, or per value when a row holds several independent thresholds (a row "Pace: Good 120–170 wpm, measured from syllable peaks" is 2 units, the band and the method). Citations and reference lists are not units; they back the unit they cite. Count a source as a detail unit only when the text's point is the source itself.

## Tier rubric

- `core`: removing it changes what a reader takes away. The thesis, key result, main recommendation, plot turning point, a definition everything else depends on. Test: would someone who knows only the core units have the gist? If dropping a unit would not change that gist, it is not core. Core is usually a minority of units.
- `support`: evidence, reasons, examples or steps that back a core unit.
- `detail`: specifics a summary can drop without misleading anyone.

## Grain

`prep` sets `grain`. Use `full` (all tiers) up to 50,000 words. Above that (books), use `coarse`: extract only core and support units, per chapter or chunk, then merge. Scores at different grains can't be compared; the report shows which was used.

## Schemas

`units.json`:
```json
{
  "title": "Short name for the text",
  "units": [
    {"id": "u1", "text": "Rome was founded in 753 BC.", "type": "fact", "tier": "support", "sentences": [1]},
    {"id": "u7", "text": "Rome was founded in 753 BC.", "sentences": [9], "repeat_of": "u1", "intentional": true, "why": "recap"}
  ],
  "trim": [
    {"sentence": 3, "reason": "restates [1] without adding anything"},
    {"sentence": 5, "phrase": "a bold new approach", "reason": "promotional, nothing checkable"}
  ]
}
```
The script copies a repeat's `tier` and `type` from the original; only originals count toward density and coverage.

`coverage.json`:
```json
{
  "summaries": [
    {"budget": 25, "text": "…", "covered": [{"unit": "u1", "quote": "Rome was founded in 753 BC"}]}
  ]
}
```

## Reading the numbers

- Unit counts and coverage are model judgments with run-to-run spread. Compare texts scored in the same run, with the same model and rubric; do not compare against numbers from another session. In testing (two runs per text, with the rubric revised between them, so not a clean repeatability test), W90 moved by at most one doubling step and the core-compression ranking held, while unique-idea counts moved by as much as 31%.
- W90 is the smallest budget tried, so it is an upper bound on the real minimum, at doubling resolution. Compression is therefore a lower bound.
- With few core points, 90% means all of them (7 core points need 7 kept), so one strict miss moves W90 core up a whole doubling. The curve shows kept counts so you can see this.
- When W90 all equals the source length, a summary needs about as many words as the source to keep 90% of everything; check the curve's "words used" column for the real length. Only the core numbers then say how compressible the text is.
- Density and W90 answer different questions. In testing, a tight speech and a padded press release had similar density (6.6 and 6.4 ideas per 100 words) while core compression separated them (1.3× and 14.6×). A long textbook can have medium density and a very high W90.
- Surface stats (vocabulary variety, repeated three-word phrases, zlib compression ratio) come from fixed rules and are only comparable between texts of similar length.
- Spoken transcripts: fillers ("um", "you know") are not units; a framework's deliberate restatement is an intentional repeat.

Background and sources: `SOURCE.md`.

## What it does

`text-density` measures how much a text actually says. It breaks the text into idea units, merges repeats, ranks each idea as core, support or detail, then writes summaries at doubling word budgets (25, 50, 100, ...) until one keeps 90% of the ideas. The headline number is **core compression**: how many times shorter the essential content can be said. Near 1x, almost every word carries content. A high number means padding.

The agent does the reading and judging. A small Python script (standard library only) does the counting and enforces one check: each kept idea needs a quote found verbatim in the summary, or it does not count. The script checks that the quote is there, not that it carries the idea; that judgment stays with the agent.

## When to reach for it

Type `/text-density`, or the agent reaches for it automatically when you ask how dense or padded a text is, how many points it would take to summarize, signal vs noise, or to compare texts by how much they carry.

## What you get

| Measure | Meaning |
|---|---|
| Unique ideas | idea units after merging repeats |
| Core points | ideas a summary cannot drop |
| Density | unique ideas per 100 words |
| W90 core / all | smallest word budget tried whose summary keeps 90% of the core / all ideas; the curve also shows the words each summary actually used. "Not reached within an N-word budget" means no budget tried was enough |
| Core compression | source words divided by W90 core |
| Repetition | how much is said twice by accident |

Plus the repeated ideas and a list of sentences worth cutting, with reasons.

## Common questions

**Can I compare scores from different days?**
Only roughly. Idea counts are model judgments and moved by up to 31% between test runs. Score the texts you want to compare in the same session. In testing, the core compression ranking held across runs.

**Why was it called signalvnoise?**
That was its first name. It was renamed so the name says what it measures.

## It's working if

- A tight speech and a padded press release with similar idea counts get very different core compression (in testing: 1.3x and 14.6x).
- The cut list names real filler, not transitions that help the reader.

---
name: technical-writing
description: "Apply when writing or reviewing a document people will read to learn, decide, or act: analysis reports, metric definitions, runbooks, READMEs, design notes, RFCs, PR descriptions, commit messages. Layered standard: Diátaxis structure, Google developer style, STE, Global English."
license: MIT
---

# Technical writing

Write so a tired reader understands on the first read.

- Cut every word that does no work.
- Use the short, everyday word: "use", not "utilize".
- When a rule makes a sentence worse, fix the sentence another way or leave it alone.
- Write the real table, column, metric, file, flag, or command name, not a synonym or a description of it.
- Don't invent jargon. Use the words a colleague would say out loud. Say what a named method means the first time.

## Vary the rhythm

- Mix sentence lengths. Split the sentence that carries two thoughts. Keep the long sentence that carries one.
- Have a view in explanation. Keep reference dry.
- Be specific. Not "data quality issues can affect results" but "12% of rows have a null tenant id and drop out of the join".

## Pick the mode first (Diátaxis)

One document, one mode. Don't mix modes. Split and link instead.

- **Tutorial: learning by doing.** Example: an onboarding notebook. Say what the learner will build. Every step produces a visible result, and you say what they should see. Explanation gets one clause and a link.
- **How-to: steps to a goal.** Example: a runbook for refreshing a dashboard or rerunning a pipeline. Solve the reader's problem. Assume competence. Action only. Allow forks. Name the guide by the task.
- **Reference: facts for lookup.** Example: a metric definition or data dictionary. Only describe. Be dry, complete, and sure. Mirror the structure of the thing described.
- **Explanation: understanding and why.** Example: an analysis report or design note. One bounded topic. Give context: decisions, history, constraints, alternatives. Opinion is allowed here and nowhere else.

## Write sentences to the reader (Google developer style)

- Talk to the reader as "you", in the present tense.
- Say who does what. Passive is fine only when the actor is unknown or beside the point.
- Write instructions as commands. Put the condition before the instruction and the common case first.
- No buzzwords, no figurative language, no "please", and never "simply", "easy", or "quickly" in a procedure.
- Don't pre-announce, and don't start consecutive sentences with the same phrase.
- Link with words that say where the link goes.
- Headings carry the point, in sentence case. One h1 per page, no skipped levels.
- Numbered lists for sequences, bullets for everything else. Introduce a list with a complete sentence. Keep items parallel.
- Code, queries, and column names go in code font. UI elements go in bold. Use serial commas. Drop "etc.".

## Make statements load one at a time (STE rules)

- One instruction per sentence. One thought per sentence everywhere else.
- Split instructions longer than about 20 words and other sentences longer than about 25.
- Put the warning or condition before the step it guards.
- Keep "the" and "a".
- Give each word one meaning, and pick one word per action.
- Write procedures as direct commands, never as narration and never in the passive.
- Avoid "-ing" words where you can.

## Leave no sentence open to two readings (Global English)

- Keep words like "only" and "not" next to the word they change.
- Break up long noun strings.
- Make every "it", "they", and "this" point at one obvious thing. Never use "this" or "which" to point at a whole clause.
- Don't drop verbs, or the small words that show structure, such as "that".
- Repeat the article in a series when it prevents a misread. Say which parts "and" or "or" joins.
- Use periods, not semicolons or em dashes. No slashes, and no "(s)". Make text in parentheses a full grammatical unit.
- Call each thing by one name, everywhere.
- Skip idioms, colloquialisms, Latin abbreviations, and metaphors.

## Voice and specifics

- If an `unslop` skill is installed, load it for every document this skill touches. That skill owns the catalog of AI patterns.
- PR descriptions and commit messages are writing too. Every layer except Diátaxis applies to them. A PR body is a briefing a reviewer reads in under a minute. Link logs and long tables instead of pasting them.
- Every number in the document needs its source: the query, notebook, or dashboard that produced it. For a measured result, load the `explain-the-number` skill if it is installed (plugin installs list it as `al3xandr3-skills:explain-the-number`).
- Write only names, commands, and behavior you were given or verified. Mark anything else as a placeholder, such as `<week column>`, and list the open questions after the document. Never invent a destructive step (delete, drop, overwrite, force). If one may be needed, write the check that decides it and tell the reader to stop and confirm with the owner.

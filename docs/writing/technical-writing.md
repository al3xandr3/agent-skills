## What it does

`technical-writing` makes an agent write documents that a tired reader understands on the first read: analysis reports, metric definitions, runbooks, READMEs, design notes, PR descriptions and commit messages. It stacks four published standards, each doing one job: Diátaxis picks the document type, Google developer style shapes the sentences, Simplified Technical English (STE) keeps one thought per sentence, and Global English removes double meanings.

It also refuses to make things up. Names, commands and numbers must come from you or from a check the agent ran. Anything else becomes a visible placeholder such as `<week column>`, and the open questions are listed after the document. It never invents a destructive step.

## When to reach for it

Type `/technical-writing`, or the agent reaches for it automatically when it writes or reviews a document people will read to learn, decide or act.

For a quick explanation in chat, use [explain-formats](./explain-formats.md) instead: it picks between prose, a diagram, a web page and a video.

## The four modes

Every document gets exactly one mode, and the mode decides its shape:

| Mode | Example | Shape |
|---|---|---|
| Tutorial | onboarding notebook | steps that each show a result |
| How-to | runbook | actions only, for someone competent |
| Reference | metric definition | dry, complete facts |
| Explanation | analysis report | context, reasons, opinion allowed |

## Common questions

**Does it need other skills?**
No. If `unslop` is installed it calls it to remove AI writing patterns, and for a measured number it calls [explain-the-number](../data/explain-the-number.md).

## It's working if

- Each document does one job, and you can tell which.
- Placeholders and an open-questions list appear where the agent did not know something, instead of confident guesses.
- Sentences are short, and every number says where it came from.

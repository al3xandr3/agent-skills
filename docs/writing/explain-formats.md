## What it does

`explain-formats` picks the clearest format for an explanation, from cheapest to richest: short prose in a Simplified Technical English style, a diagram, an interactive HTML page, or a 3Blue1Brown-style animated video. It always takes the cheapest format that does the job, and moves up only when the topic deserves it. The idea comes from four prompting tricks attributed to Andrej Karpathy.

## When to reach for it

Type `/explain-formats`, or the agent reaches for it automatically when you ask to explain something clearly, "diagram this", "make it a page", "build me a calculator", or ask for an explainer video.

For a document people will keep and reuse, use [technical-writing](./technical-writing.md) instead.

## The four formats

| Format | Best for | You get |
|---|---|---|
| Prose ("80% STE") | short answers, steps to follow | text |
| Diagram | flows, parts, timelines | a Mermaid block or SVG |
| Web page | numbers to play with, change over time | one self-contained `.html` file, tested in a browser |
| Video | concepts worth watching | an MP4 made with Manim, narrated if a voice is available |

## Prerequisites

Only the video format needs tools: Manim and ffmpeg. The agent checks for them each time and asks before installing anything. Narration uses [text-to-speech](../audio/text-to-speech.md) when it is installed. A hosted voice is used only if its API key is already set in the environment and you agree to send it the script.

## Common questions

**Is the prose real ASD-STE100?**
No. "80% STE" borrows the main habits of the aerospace standard and keeps a natural tone. The agent never calls the result STE-compliant. A strict ASD-STE100 request is handled separately and is only claimed after a check against the official rules and dictionary.

## It's working if

- Simple questions still get a few clear sentences, not a web page.
- Pages open and work before the agent says they are done.
- A video starts with a scene plan for you to approve, not a long render.

---
name: explain-formats
description: "Pick the best output format when explaining a topic: STE-inspired prose (\"80% STE\"), a diagram, an interactive HTML page, or a 3Blue1Brown-style explainer video. Use when the user says \"explain in STE\", \"ASD-STE100\", \"explain X clearly\", \"diagram this\", \"draw it\", \"make it a page\", \"build me a calculator\", \"explainer video\", \"3Blue1Brown style\", \"Karpathy formats\", or asks which format would explain something best."
license: MIT
---

# Explain formats: prose, diagram, page, video

Four ways to explain one topic. Each costs more than the last and carries more. Pick the cheapest format that does the job. If the user names a format, use it.

| Format | Use it when | Output |
|---|---|---|
| 1. STE-inspired prose | The answer is short, or the reader must act on it | Text in chat or a note |
| 2. Diagram | The topic has structure: steps, flows, parts, relations, timelines | Mermaid block, or SVG |
| 3. HTML page | The reader should play with numbers or see change over time | One self-contained `.html` file |
| 4. Explainer video | The topic is a concept worth watching, such as math or a mechanism | MP4 with narration |

## 1. STE-inspired prose ("80% STE")

ASD-STE100 is the controlled language for aerospace maintenance manuals. LLMs know it well. Following all of it makes the text sound robotic.

"80%" is a mnemonic, not a compliance level: borrow the main STE habits and keep a natural tone. This section covers only selected STE rules, not the full standard (its controlled dictionary and complete rule set).

- Use the main STE habits: one thought per sentence, short sentences, one meaning per word, the condition before the step, instructions as direct commands. If the `technical-writing` skill is installed (plugin installs list it as `al3xandr3-skills:technical-writing`), load it and apply its "STE rules" section.
- Break a rule when following it makes the sentence stiff or unnatural. Keep the clarity and the natural tone.
- If an `unslop` skill is installed, load it and apply it to the result.
- Never call this output "ASD-STE100" or "STE-compliant".

**Strict ASD-STE100 is a separate request.** If the user asks for real STE conformance, follow the standard itself, not this section. Do not claim conformance unless you checked the text against the official standard (rules and dictionary). If you cannot get the standard, say the result is unchecked.

## 2. Diagram

Text has to be read. A diagram is faster to take in.

- Default to Mermaid. It renders in GitHub, Obsidian, and many chat UIs. Use `flowchart` for steps and flows, `sequenceDiagram` for who calls whom, `timeline` for history, `mindmap` for parts of a topic.
- Use hand-written SVG when Mermaid cannot place things the way the idea needs.
- Keep labels to a few words. Put the explanation next to the diagram, not inside it.

## 3. Interactive HTML page

LLMs are strong at front-end code. A working page with sliders beats a paragraph of numbers. Example: a SIP calculator that shows compounding year by year.

- Write one self-contained `.html` file: inline CSS and JS, no build step. Load a library from a CDN only when it saves real work, such as a charting library.
- Give every input a slider or field, and update the output live.
- Save it in the system temp folder unless the user names a place. Open it in a browser and check that it works before you report it done.
- For a polished or lasting page, load a front-end design skill if one is installed (for example `impeccable`).

## 4. Explainer video (3Blue1Brown style)

A fully custom animated video on any topic. Prompt shape: "Create a 3Blue1Brown-style video explainer on X."

- Check the tools first, every time. Do not assume either one is installed:
  - Animation: Manim, the Python library 3Blue1Brown made for his videos. Check with `manim --version`.
  - Joining audio and video: ffmpeg. Check with `ffmpeg -version`.
  - If either is missing, tell the user and ask before you install anything.
- Narration, in this order:
  1. Local text to speech. If the `text-to-speech` skill is installed (plugin installs list it as `al3xandr3-skills:text-to-speech`), load it. It needs no key.
  2. A hosted voice such as ElevenLabs, only if its key is already set in the environment (for example `ELEVENLABS_API_KEY`) and the user agrees to send the narration text to that service. Ask first, every time. Never ask the user to paste a key into the chat. If the key is missing, tell the user which variable to set.
  3. Neither: make the video with on-screen captions and no voice, and say so.
- Plan first: write the script, split it into scenes, and show the user the plan before you render. Rendering is slow.
- Watch the result, or at least check frames and length, before you report it done.

## The bigger idea

Code is now cheap. Build large, custom, throwaway software that never made sense to build before: a one-off page, tool, or video for one question. Push the format up the table when the topic deserves it.

## Source

A short Threads video (2026-12-08) that summarized four prompting tricks attributed to Andrej Karpathy.

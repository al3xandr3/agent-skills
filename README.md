# al3xandr3 agent skills

Six small skills for AI coding agents (Claude Code, GitHub Copilot, Codex, omp and any agent that reads the [Agent Skills](https://agentskills.io) format). They make an agent write clearly, distrust its own numbers, and do two concrete jobs on your machine: a regression report and offline text to speech.

Each skill is one folder with a `SKILL.md`. Read it, change it, make it yours.

## Install

Pick one route per agent. Installing twice gives you every skill twice.

<details open>
<summary><strong>Claude Code</strong> (plugin)</summary>

```bash
claude plugin marketplace add al3xandr3/agent-skills
claude plugin install al3xandr3-skills@al3xandr3
```

Update with `claude plugin marketplace update al3xandr3`.

</details>

<details>
<summary><strong>GitHub Copilot CLI</strong> (plugin)</summary>

```bash
copilot plugin marketplace add al3xandr3/agent-skills
copilot plugin install al3xandr3-skills@al3xandr3
```

</details>

<details>
<summary><strong>Any other agent</strong> (skills.sh, manual updates)</summary>

Needs Node.js 22.20 or later. Run it from your project folder: skills install into the current project by default. Add `-g` to install them for every project.

```bash
npx skills@latest add al3xandr3/agent-skills       # this project
npx skills@latest add al3xandr3/agent-skills -g    # every project
```

Update with `npx skills update`. The skills CLI sends anonymous usage data; set `DISABLE_TELEMETRY=1` to turn it off.

</details>

<details>
<summary><strong>From a clone</strong> (edit the skills, <code>git pull</code> to update)</summary>

```bash
git clone https://github.com/al3xandr3/agent-skills
cd agent-skills
./scripts/link-skills.sh                                          # macOS, Linux
powershell -ExecutionPolicy Bypass -File scripts\link-skills.ps1  # Windows
```

Links every skill into `~/.claude/skills`, `~/.agents/skills` and `~/.omp/agent/skills`, for each of those folders whose parent exists.

</details>

## Use

Ask in plain words. Each skill's description tells the agent when to reach for it, so "read this note aloud" loads `text-to-speech` on its own. To call one by name:

| Installed with | Type |
|---|---|
| Claude Code plugin | `/al3xandr3-skills:text-to-speech` |
| skills.sh or a clone, in Claude Code | `/text-to-speech` |
| Codex | `$text-to-speech`, or pick it from `/skills` |
| omp | `/skill:text-to-speech` |

## The skills

### ✍️ Writing · [all](./skills/writing/README.md)

<table>
<tr>
<td width="33%" valign="top">

**[technical-writing](./skills/writing/technical-writing/SKILL.md)**

Documents a tired reader gets on the first read. Four standards stacked, and no invented facts: unknowns become visible placeholders.

*Try:* "Write a runbook for restarting the ingest job."

[How it works →](./docs/writing/technical-writing.md)

</td>
<td width="33%" valign="top">

**[explain-formats](./skills/writing/explain-formats/SKILL.md)**

Picks the clearest format: plain prose, a diagram, an interactive web page, or a 3Blue1Brown-style video. Cheapest first.

*Try:* "Build me a page that shows compound interest year by year."

[How it works →](./docs/writing/explain-formats.md)

</td>
<td width="33%" valign="top">

**[text-density](./skills/writing/text-density/SKILL.md)**

Counts the ideas in a text, finds the shortest faithful summary, and lists what to cut. Signal vs noise, as a number.

*Try:* "How padded is this blog post?"

[How it works →](./docs/writing/text-density.md)

</td>
</tr>
</table>

### 📊 Data · [all](./skills/data/README.md)

<table>
<tr>
<td width="50%" valign="top">

**[explain-the-number](./skills/data/explain-the-number/SKILL.md)**

Before a number drives a decision, rule out what else it could be measuring: leakage, selection, lost rows, seasonality, one big customer.

*Try:* "Conversion went up 8% after the launch. Is that real?"

[How it works →](./docs/data/explain-the-number.md)

</td>
<td width="50%" valign="top">

**[regression-drivers-report](./skills/data/regression-drivers-report/SKILL.md)**

What drives a number in your CSV? LightGBM plus SHAP, written up as a 5 to 6 slide PowerPoint with honest quality labels.

*Try:* "What drives `charges` in insurance.csv?"

[How it works →](./docs/data/regression-drivers-report.md)

</td>
</tr>
</table>

### 🔊 Audio · [all](./skills/audio/README.md)

<table>
<tr>
<td width="100%" valign="top">

**[text-to-speech](./skills/audio/text-to-speech/SKILL.md)**

Text, a file or a Markdown note to a WAV, on your own CPU with Gradium's open Phonon model. No cloud, no API key, any length.

*Try:* "Read this note aloud."

[How it works →](./docs/audio/text-to-speech.md)

</td>
</tr>
</table>

## Requirements

| Skill | Needs |
|---|---|
| technical-writing, explain-formats, explain-the-number | nothing |
| text-density | Python 3 (standard library) |
| regression-drivers-report | Python 3.11+, uv or pip; installs LightGBM, matplotlib, python-pptx and friends |
| text-to-speech | Python 3.9+ and Gradium's `ptts`; the skill installs it on Windows, or `brew install gradium-ai/tap/ptts` |
| explain-formats (video only) | Manim and ffmpeg; the agent asks before installing |

## Contributing

Run `npm ci && npm run check` before a pull request. It validates every `SKILL.md` frontmatter against the Agent Skills rules and checks that each skill is listed here, in its category README, in `.claude-plugin/plugin.json`, and has a docs page.

## License

MIT. `technical-writing` and `explain-the-number` are adapted from [cursor/plugins](https://github.com/cursor/plugins) (MIT); see the `CREDITS.md` in each folder.

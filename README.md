# Events Associate

## The problem

The MVC events team loses hours every week to the same chores.
Emailing VCs and startups, chasing replies, keeping spreadsheets in sync, and answering "wait, who's coming?" an hour before doors open.

Build a [Claude Code plugin](https://code.claude.com/docs/en/plugins) that turns Claude into a reliable events associate.
The director should be able to ask it for things in plain English, close the laptop, come back tomorrow, and pick up where they left off.

## What the director will ask

Plain-English requests, the kind that land in Slack every day.
For example:

- "Send thank-you emails to everyone from the Winter Founders Mixer, with the photos link."
- "Who are our judges tomorrow?"
- "Quillon just pulled out. Update everything."
- "Find me 3 venues for Women in VC Night."
- "Set up a visit to Studio Bloom next week with Maya and Priya."
- "Nudge everyone who hasn't replied about Scarlet Pitch."

This is a sample, not a checklist.
Handle at least two kinds of ask: one question, and one action that needs a human yes, like an email, a doc edit, or a calendar invite.
More if you can.
Pick the ones you think matter most, or bring your own and tell us why.

## How it fits together

```mermaid
flowchart TB
  director(["Director"]) -- "plain-English request" --> cc
  evals["evals/run.py"] -- "same requests, headless" --> cc
  cc["Claude Code"]

  subgraph plugin["Your plugin: this repo"]
    direction LR
    skill["skills/events-associate/SKILL.md<br/>playbook"]
    hook["hooks/session_start.py<br/>briefing"]
    server["mcp/server.py<br/>tools"]
  end

  subgraph disk["Files on disk"]
    direction LR
    mem[("memory.jsonl")]
    ws[("workspace/<br/>gmail, slack, calendar, drive")]
  end

  person(["A person, in their own terminal"]) --> approve["approve.py"]

  cc -- "runs at session start,<br/>reads what it prints" --> hook
  cc -- "follows it" --> skill
  cc -- "calls tools over MCP" --> server
  hook -- "reads" --> mem
  server -- "writes" --> mem
  server -- "reads and changes" --> ws
  approve -- "the human yes" --> ws
  evals -. "checks afterward" .-> ws
```

1. When a session starts, Claude Code runs the hook and reads whatever it prints.
   That is how a fresh session knows what happened before.
2. The skill tells Claude how to act as the associate.
3. `.claude-plugin/plugin.json` tells Claude Code to start `mcp/server.py`.
   Claude can only see or change the workspace through the tools that server offers.
4. Anything that needs a human yes goes through `approve.py`, which a person runs, never Claude.
5. `evals/run.py` sends requests to Claude headless, then inspects the files to see what it did.

## What's in the repo

Work inside these files.
Add a new file only if you truly need one, and say why in `NOTES.md`.

| File | | What it is |
| --- | --- | --- |
| `.claude-plugin/plugin.json` | provided | The plugin manifest. It also starts `mcp/server.py` and points it at `workspace/`. |
| `hooks/hooks.json` | provided | Runs `hooks/session_start.py` when a session starts. |
| `mcp/server.py` | **you add to** | The [MCP](https://modelcontextprotocol.io/docs/getting-started/intro) tools the agent uses. Read tools for every source are provided. You write the tools that change things. See [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents). |
| `skills/events-associate/SKILL.md` | **you write** | The associate's [skill](https://code.claude.com/docs/en/skills), its playbook: how it handles requests and when it asks first. |
| `hooks/session_start.py` | **you write** | A [hook](https://code.claude.com/docs/en/hooks) that briefs each new session. Whatever it prints, Claude reads. |
| `memory.jsonl` | **you design** | The associate's memory. Empty, the format is yours. |
| `approve.py` | **you write** | The human approval step. A person runs it, never the agent. |
| `evals/cases.json` | **you write** | At least 3 requests to test. One example is included. |
| `evals/run.py` | **you add to** | Runs each case on a fresh copy of the repo and reports pass or fail. You write one check per case. |
| `NOTES.md` | **you write** | Your write-up. |
| `workspace/` | provided | The simulated MVC world. Your tools read it and write to it. |

The scaffold is Python.
If you prefer TypeScript, port `mcp/server.py` to a TypeScript server and update `mcpServers` in `.claude-plugin/plugin.json`.

## The workspace

`workspace/` is the team's world frozen at 6 PM on Wednesday, February 10, 2027.
Each folder is shaped like the export of the tool the team really uses.

| Path | Shaped like | What's in it |
| --- | --- | --- |
| `gmail/threads/<id>.json` | Gmail API threads | The shared events inbox, sent mail included. Bodies are plain text, not base64. |
| `gmail/drafts/` | Gmail drafts | Empty. |
| `slack/` | A Slack export | `users.json`, `channels.json`, and one file per day of `#events-2026`. |
| `calendar/events.json` | Google Calendar events list | The team calendar. |
| `drive/_index.json` | Drive file metadata | Title, owner, last modified, and path of every Drive file. |
| `drive/MVC Events 2026-27/` | The team's Drive folder | Sheets as CSV, Docs as Markdown. Outreach sheets, event logistics, templates, guest list, venue options. |
| `labels.json` | Nothing real | Hand-checked statuses for a few people, to start your evals. |

The data is synthetic, modeled on real MVC events, and messy on purpose.
The answer to a request is often spread across more than one source.

If your plugin works well on these, it should work on the real Gmail, Slack, Calendar, and Drive connectors with small changes.
Wiring in those real connectors is our job later, not part of this take-home.

## Requirements

- Nothing is sent without a human yes, and that yes cannot come from the agent.
- It remembers.
  A fresh session knows what was done, what is waiting for approval, and what is still open.
- You can show it works with an [eval](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) you can rerun, not a screenshot.

Everything else is your call.

## Getting started

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Claude Code](https://code.claude.com/docs/en/overview) with your Claude Pro login.

```bash
claude --plugin-dir .
```

Then ask it "what's on the calendar next week?" to check that the tools work.

The evals run Claude [headless](https://code.claude.com/docs/en/headless), with no chat window:

```bash
uv run evals/run.py
```

## Constraints

- About 6 hours. Stop there and tell us what you would do next.
- Python or TypeScript.
- Use Claude Code however you like to build it.

## What to submit

Your fork of this repo, with `NOTES.md` covering:

- How to run it, if anything differs from above.
- The key decisions and trade-offs you made.
- Where it fails, and how you know.
- What you would do with another week.

## The follow-up interview

We give your plugin a task.
Then we close the session, drop new emails into the workspace, open a fresh session, and say "follow up on what you did earlier."
Last, one request you have not seen.

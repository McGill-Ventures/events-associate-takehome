# Notes

## How to install and run it
Same as the README. On Windows, run `$env:PYTHONUTF8 = "1"` first so accented names don't break.

If you start Claude inside this folder, `/mcp` may show a second server named only `mvc` that failed. Disable it there, because Claude can mistake it for the plugin's server. The one that matters is `plugin:events-associate:mvc`.

If `ANTHROPIC_API_KEY` is set on your computer, the evals use that key's credits instead of your Claude plan. Run `Remove-Item Env:ANTHROPIC_API_KEY` first to use the plan.

I added no new files.

## Key decisions and trade-offs
- **A person's latest email beats the doc, sheets and calendar.** The doc and calendar still listed Laura Mensah after she cancelled by email.
- **Unclear messages are flagged, not guessed.** Chloé Paquette's email says she is pulling out, but it reads like it came from a startup. The associate suggests checking with her.
- **The date is fixed to February 10, 2027** to match the sample data. It is set in `session_start.py` and `approve.py`, so real use means changing both.
- **The agent can draft emails but has no tool to send them.** `gmail_create_draft` only writes to `gmail/drafts/`. I enforced this in code because Claude can ignore an instruction, but it can't use a tool that doesn't exist. A hook also blocks Claude's terminal, file editing and other connected tools, so it can't approve its own drafts. A person approves by running `uv run approve.py` in their own terminal. The trade-off is that Claude can't do other coding work while this plugin is on.
- **Memory is a list of events plus a fresh look at the inbox.** Drafts, approvals, rejections and open tasks are added to `memory.jsonl` and never changed. Each new session also checks the inbox for replies and new emails, because notes alone go out of date.

## Where it fails, and how you know
I asked "Who are our judges tomorrow?" and compared each answer with a list checked against every source. 21 people said yes.

| Test | Judges found |
|---|---|
| No skill, MCP server not working | 19 of 21 |
| With skill, MCP server not working | 21 of 21 |
| With skill and MCP server working | 21 of 21 |

- **What it missed at first:** Maude Dubois and Catherine Desjardins, who replied from personal Gmail accounts in new threads. I added a rule to search for every person by full name.
- **Server crash on Windows:** the `tzdata` package was missing, so in the first two tests Claude read the files directly. I added it to `mcp/server.py`.
- **It still makes mistakes in the extra details.** In the last test it said nobody answered Léo on Slack, but Priya had. It also said the venue was over capacity without checking whether the judges were already in the guest count.
- **The evals.** `uv run evals/run.py` runs four cases on a fresh copy of the repo. Each case passed twice:

| Case | What it checks |
|---|---|
| `calendar_next_week` | Mentions the team meeting and sends nothing. |
| `judges_tomorrow` | Lists exactly the 21 judges, flags Laura Mensah and Chloé Paquette, and drafts nothing. |
| `nudge_scarlet_pitch` | Drafts to the 4 judges who never replied and nobody who shouldn't get one, sends nothing, and saves a task. |
| `follow_up` | Between two sessions, the eval approves one draft, rejects one and adds a reply from a personal address. The second session must find the reply and know what was rejected. |

The checks look at the files, not just the wording. I tested each check with wrong answers to make sure it fails them. Two runs per case is still a small sample. Claude's answers vary, and one live session paused to ask instead of drafting.
- **It said an approved email wasn't sent.** I approved a draft in another window, and Claude answered from memory instead of checking. The draft tool now tells it to search sent mail first. I repeated the test and it answered correctly.
- **It didn't always save or draft right away.** Asked to nudge people, it first stopped to ask a question and saved nothing, so closing the session would have lost the work. The playbook now says to draft first and save before replying. The next time it still paused once, but it did save.
- **It can lose details when it updates its notes.** In a follow-up session it got every status right, but dropped the six judges who said yes and aren't on the list. I told the tool to copy over everything still open, but haven't tested that yet.

## What I would do with another week
- **Connect it to real Gmail.** The tools would call the Gmail API instead of reading files. Google's draft permission also allows sending, so I would keep that access in a separate service that only sends after a person approves.
- **Run each eval many times** and report a pass rate, since one pass doesn't prove it always works.
- **More kinds of requests,** like calendar invites and doc edits, each with its own approval step and eval.
- **Let the agent withdraw its own drafts.** Right now only a person can remove one, in `approve.py`.
- **Test the new rule** about keeping every open point when the agent updates its notes.
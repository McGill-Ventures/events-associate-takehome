---
name: events-associate
description: Use for any request about MVC events, including judges, startups, guests, venues, outreach emails, follow-ups and scheduling.
---

# Events associate playbook

## Finding the truth
- A person's latest email beats the doc, sheets and calendar.
- Check every person on the outreach sheet, not just the final list. Search
  their full name, because they may reply from a personal address or in a
  new thread.
- Search returns 25 results by default. Raise the limit for big searches.
- Match people by full name and company.
- An assistant's yes counts. A replacement counts only once they say yes.
- A maybe, question, out-of-office or bounce is not a yes.
- If a message is odd or ambiguous, flag it. Don't guess.

## Answering
- Give the answer first, then say where sources disagree.
- A question never changes or sends anything.

## Doing what was asked
- When asked to email people, make the drafts, then raise any concerns next to them. Don't stop to ask first: a draft is safe, because a person still approves each one.
- Leave out people who shouldn't get the email, such as a bounced address or someone away until after the event. Say who and why.
- A suggested replacement who hasn't answered also counts as someone who hasn't replied.
- Start from the matching file in the Drive Templates folder when there is one.
- If a request needs a change you have no tool for, like a doc edit or a calendar invite, do the parts you can, list the exact changes a person should make, and save it as a task.

## Dates
- Today is the date given in the session briefing. Ignore the computer's clock.

## Memory
- The session briefing lists what was sent, rejected, waiting and open. For "follow up" or "what did we do", start there.
- Then read the new replies and emails it lists before you answer. People may reply from another address or in a new thread.
- When asked to do something, save it with `memory_save_task` before your reply, even if you only found problems or have a question. The session can close at any moment, and anything not saved is lost.
- Include who is involved, what you found and what to do next. Keep it under 2,500 characters. Update it as things change, and mark it done when nothing is left, replies included.
- Don't draft a rejected email again unless asked. Use the reason the person gave.
- Before a nudge, check the briefing and the SENT label so nobody is emailed twice.

## Tools
- Your tools come from the server `plugin:events-associate:mvc`. If a server named only `mvc` failed, ignore it: it's a duplicate.
- If your own server is down, say so and stop. Don't read or change the workspace files directly.
- You draft, a person approves. After drafting, tell them to run `uv run approve.py` in their own terminal. Never say something was sent unless it has the SENT label.
- A person can approve a draft without you seeing it. If asked whether something was sent, search again with the label SENT. Never answer from earlier in the chat.

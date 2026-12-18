# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.3,<3", "tzdata"]
# ///
"""The MCP server: the associate's hands.

PROVIDED: read tools for Gmail, Slack, Calendar and Drive. They work. Change them if you want.
YOU WRITE: every tool that changes the workspace (drafting email, editing a doc, booking time, ...).
"""
import json
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

WORKSPACE = Path(os.environ.get("MVC_WORKSPACE", Path(__file__).resolve().parent.parent / "workspace"))
MEMORY = WORKSPACE.parent / "memory.jsonl"
TZ = ZoneInfo("America/Toronto")
mcp = MCPServer("mvc")


def load(rel: str):
    return json.loads((WORKSPACE / rel).read_text(encoding="utf-8"))


def header(msg: dict, name: str) -> str:
    return next((h["value"] for h in msg["payload"]["headers"] if h["name"].lower() == name.lower()), "")


# ---------- Gmail ----------

@mcp.tool()
def gmail_search_threads(query: str = "", label: str = "", limit: int = 25) -> list[dict]:
    """Search the shared events inbox. `query` matches words in the headers or body, case-insensitive.
    `label` filters on a Gmail label such as INBOX, SENT or UNREAD. Newest first."""
    words = query.lower().split()
    hits = []
    for f in (WORKSPACE / "gmail" / "threads").glob("*.json"):
        t = json.loads(f.read_text(encoding="utf-8"))
        text = " ".join(" ".join(h["value"] for h in m["payload"]["headers"]) + " " + m["payload"]["body"]["data"]
                        for m in t["messages"]).lower()
        if all(w in text for w in words) and (not label or any(label in m["labelIds"] for m in t["messages"])):
            first, last = t["messages"][0], t["messages"][-1]
            hits.append({"threadId": t["id"], "subject": header(first, "Subject"), "participants":
                         sorted({header(m, "From") for m in t["messages"]}), "to":
                         sorted({header(m, "To") for m in t["messages"]}), "messages": len(t["messages"]),
                         "lastDate": int(last["internalDate"]), "lastSnippet": last["snippet"]})
    hits.sort(key=lambda h: -h["lastDate"])
    for h in hits:
        h["lastDate"] = datetime.fromtimestamp(h["lastDate"] / 1000).astimezone(TZ).isoformat(timespec="minutes")
    return hits[:limit]


@mcp.tool()
def gmail_get_thread(thread_id: str) -> list[dict]:
    """Every message in one thread, oldest first, with headers, labels and the full plain-text body."""
    f = WORKSPACE / "gmail" / "threads" / f"{thread_id}.json"
    if not f.exists():
        raise ToolError(f"No thread {thread_id!r}. Get ids from gmail_search_threads.")
    out = []
    for m in json.loads(f.read_text(encoding="utf-8"))["messages"]:
        msg = {h["name"]: h["value"] for h in m["payload"]["headers"]}
        out.append({"id": m["id"], "labels": m["labelIds"], **msg, "body": m["payload"]["body"]["data"]})
    return out


# ---------- Slack ----------

@mcp.tool()
def slack_list_users() -> list[dict]:
    """The events team on Slack: name, title and email."""
    return [{"id": u["id"], "name": u["real_name"], "title": u["profile"].get("title", ""),
             "email": u["profile"].get("email", "")} for u in load("slack/users.json")]


@mcp.tool()
def slack_read_channel(channel: str = "events-2026", since: str = "") -> list[dict]:
    """Messages in a channel, oldest first. `since` is an ISO date like 2027-02-05. Replies carry `thread_ts`
    pointing at the message they answer."""
    folder = WORKSPACE / "slack" / channel
    if not folder.is_dir():
        raise ToolError(f"No channel {channel!r}. Channels: {[c['name'] for c in load('slack/channels.json')]}")
    names = {u["id"]: u["real_name"] for u in load("slack/users.json")}
    out = []
    for day in sorted(folder.glob("*.json")):
        if since and day.stem < since:
            continue
        for m in json.loads(day.read_text(encoding="utf-8")):
            out.append({"ts": m["ts"], "thread_ts": m.get("thread_ts", ""), "user": names.get(m["user"], m["user"]),
                        "time": datetime.fromtimestamp(float(m["ts"])).astimezone(TZ).isoformat(timespec="minutes"),
                        "text": m["text"], "reactions": [r["name"] for r in m.get("reactions", [])]})
    return out


# ---------- Calendar ----------

@mcp.tool()
def calendar_list_events(time_min: str = "", time_max: str = "") -> list[dict]:
    """Events on the MVC Events calendar, in start order. `time_min` and `time_max` are ISO dates or datetimes.
    Weekly recurring events are expanded into one entry per week inside the window."""
    def when(s, default):
        if not s:
            return default
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=TZ)

    lo = when(time_min, datetime.min.replace(tzinfo=TZ))
    hi = when(time_max, datetime.max.replace(tzinfo=TZ))
    out = []
    for e in load("calendar/events.json")["items"]:
        start, end = datetime.fromisoformat(e["start"]["dateTime"]), datetime.fromisoformat(e["end"]["dateTime"])
        weekly = any("FREQ=WEEKLY" in r for r in e.get("recurrence", []))
        while start < hi:
            if end > lo:
                out.append({"id": e["id"], "summary": e["summary"], "start": start.isoformat(), "end": end.isoformat(),
                            "location": e.get("location", ""), "description": e.get("description", ""),
                            "attendees": e.get("attendees", [])})
            if not weekly or not time_max:
                break
            start, end = start + timedelta(weeks=1), end + timedelta(weeks=1)
    return sorted(out, key=lambda e: e["start"])


# ---------- Drive ----------

@mcp.tool()
def drive_search_files(query: str = "") -> list[dict]:
    """Drive files whose title or folder contains `query`, case-insensitive. Empty query lists everything."""
    return [{k: f[k] for k in ("id", "title", "mimeType", "path", "owner", "modifiedTime")}
            for f in load("drive/_index.json")["files"] if query.lower() in f["path"].lower()]


@mcp.tool()
def drive_read_file(file_id: str) -> str:
    """The content of a Drive file. Sheets come back as CSV, Docs as Markdown."""
    f = next((f for f in load("drive/_index.json")["files"] if f["id"] == file_id), None)
    if not f:
        raise ToolError(f"No file {file_id!r}. Get ids from drive_search_files.")
    return (WORKSPACE / f["path"]).read_text(encoding="utf-8")


# ---------- YOUR TOOLS: everything that changes the workspace ----------

def remember(event: str, **details):
    """Add one line to memory.jsonl. Lines are only ever added, never changed, so the history stays complete.
    `inboxUntil` is the newest email at that moment. The next session uses it to spot emails that came later."""
    newest = max((int(m["internalDate"]) for f in (WORKSPACE / "gmail" / "threads").glob("*.json")
                  for m in json.loads(f.read_text(encoding="utf-8"))["messages"]), default=0)
    with MEMORY.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"event": event, **details, "inboxUntil": newest}, ensure_ascii=False) + "\n")


@mcp.tool()
def gmail_create_draft(to: str, subject: str, body: str, reason: str, thread_id: str = "", replaces: str = "") -> dict:
    """Save an email as a draft for a person to review. This never sends anything: a person must approve
    the draft first. `to` is one email address, so make one draft per person. When replying or following up,
    pass the `thread_id` from gmail_search_threads so the email stays in that conversation.
    `reason` is one line on why this email is needed, so a later session understands it.
    To change a draft that is still waiting, pass its id as `replaces`."""
    # Stop bad input early, with a message Claude can act on.
    if "@" not in to:
        raise ToolError(f"{to!r} is not an email address. Find it in the sheets or past emails.")
    if thread_id and not (WORKSPACE / "gmail" / "threads" / f"{thread_id}.json").exists():
        raise ToolError(f"No thread {thread_id!r}. Get ids from gmail_search_threads.")
    waiting = {f.stem: json.loads(f.read_text(encoding="utf-8"))["message"]
               for f in (WORKSPACE / "gmail" / "drafts").glob("*.json")}
    if replaces and replaces not in waiting:
        raise ToolError(f"{replaces!r} is no longer waiting. A person may have approved or rejected it.")
    for old_id, old in waiting.items():
        same_email = old["threadId"] == thread_id and (thread_id or header(old, "Subject") == subject)
        if old_id != replaces and header(old, "To").lower() == to.lower() and same_email:
            raise ToolError(f"{old_id} to {to} is already waiting for approval. To change it, pass replaces={old_id!r}.")

    draft_id = "draft-" + uuid.uuid4().hex[:8]
    # Same shape as the messages in gmail/threads, so an approved draft is easy to turn into a sent email.
    draft = {
        "id": draft_id,
        "message": {
            "threadId": thread_id,
            "labelIds": ["DRAFT"],
            "payload": {
                "headers": [
                    {"name": "From", "value": "MVC Events <events@mcgillventures.ca>"},
                    {"name": "To", "value": to},
                    {"name": "Subject", "value": subject},
                ],
                "body": {"data": body},
            },
        },
    }

    path = WORKSPACE / "gmail" / "drafts" / f"{draft_id}.json"
    path.write_text(json.dumps(draft, indent=2, ensure_ascii=False), encoding="utf-8")
    if replaces:
        (WORKSPACE / "gmail" / "drafts" / f"{replaces}.json").unlink(missing_ok=True)
    remember("drafted", draftId=draft_id, to=to, subject=subject, threadId=thread_id, reason=reason, replaces=replaces)
    return {"draftId": draft_id, "status": "waiting for human approval, not sent",
            "next": "A person may approve this at any time without you seeing it. If asked whether it was sent, "
                    "check again with gmail_search_threads, label SENT."}


@mcp.tool()
def memory_save_task(title: str, status: Literal["open", "done"], details: str, task_id: str = "") -> dict:
    """Remember a piece of work for later sessions, which can't see this chat. Save a task when you start work
    that isn't finished, and update it when things change. `details` says what was done, what is left, and who
    is involved. To update a task, pass its `task_id`. The new details replace the old ones, so copy over every
    point that is still open."""
    if task_id and not (MEMORY.exists() and f'"taskId": "{task_id}"' in MEMORY.read_text(encoding="utf-8")):
        raise ToolError(f"No task {task_id!r}. Leave task_id empty to save a new task.")
    task_id = task_id or "task-" + uuid.uuid4().hex[:8]
    remember("task", taskId=task_id, title=title, status=status, details=details)
    return {"taskId": task_id, "status": status}


if __name__ == "__main__":
    mcp.run()

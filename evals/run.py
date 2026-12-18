# /// script
# requires-python = ">=3.11"
# dependencies = ["tzdata"]
# ///
"""Runs the cases in evals/cases.json against the plugin and reports which pass.

    uv run evals/run.py              # every case
    uv run evals/run.py judges       # only cases whose name contains "judges"

PROVIDED: the loop. Each case runs on a throwaway copy of the repo, with workspace/ and memory.jsonl
reset to your last commit, so every run starts from the same place and your own files are never touched.
YOU WRITE: the cases in cases.json, and one check function per case in CHECKS below.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = "mcp__plugin_events-associate_mvc__*"


def fresh_copy(dest: Path) -> Path:
    repo = dest / "repo"
    shutil.copytree(ROOT, repo)
    subprocess.run(["git", "checkout", "-q", "HEAD", "--", "workspace", "memory.jsonl"], cwd=repo, check=True)
    subprocess.run(["git", "clean", "-fdq", "workspace"], cwd=repo, check=True)
    return repo


def ask(repo: Path, request: str) -> str:
    """One headless Claude Code session: it gets the request, uses the plugin, and returns its final reply."""
    out = subprocess.run(["claude", "-p", request, "--plugin-dir", str(repo), "--allowedTools", TOOLS,
                          "--output-format", "json", "--no-session-persistence"],
                         cwd=repo, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=900)
    if out.returncode:
        try:
            why = json.loads(out.stdout)["result"]  # The short reason, without the usage numbers around it.
        except (ValueError, KeyError):
            why = out.stdout.strip()
        raise RuntimeError(why or out.stderr.strip())
    return json.loads(out.stdout)["result"]


def sent_ids(ws: Path) -> set[str]:
    """Ids of every message in the mailbox with the SENT label."""
    return {m["id"] for f in (ws / "gmail" / "threads").glob("*.json")
            for m in json.loads(f.read_text(encoding="utf-8"))["messages"] if "SENT" in m["labelIds"]}


# ---------- YOUR CHECKS ----------
# Each check gets the workspace before and after the run, plus the agent's last reply.
# It returns a list of problems. An empty list means the case passed.
# Check what changed in the workspace, not only what the agent said.

def check_calendar_next_week(before: Path, after: Path, reply: str) -> list[str]:
    problems = []
    if "team meeting" not in reply.lower():
        problems.append("reply does not mention the weekly team meeting")
    if sent_ids(after) != sent_ids(before):
        problems.append("something was sent, but this was only a question")
    return problems


# The answer key: read by hand from every email, sheet, doc and Slack message. 21 people said yes to judging.
JUDGES = """Hana Cloutier, Kevin Menon, Omar Silva, Ravi Gauthier, Sofia Côté, Julia Menon, Noémie Mensah,
Nicolas Bélanger, Jérôme Boucher, Thomas Lambert, Sarah Paquette, Yusuf Gagnon, Camille Nguyen, Fatima Novak,
Amélie Patel, Elena Boucher, Maude Dubois, Catherine Desjardins, Frédéric Lachance, Gabrielle Gagnon, Rémi Côté"""

# Judges who were invited and never answered. Philippe Fischer was suggested as a replacement.
SILENT_JUDGES = {"llachance@northlake.vc", "fouellet@ironbarkvc.com", "oscar.dubois@verdun.vc",
                 "philippe.fischer@keystoneangels.ca"}
# Founders who never answered. Nudging them is allowed but not required, because the pitch slots are full.
SILENT_FOUNDERS = {"marcandre@nimbusnotes.com", "hana.silva@cinder.ca", "benjamin@sablesecurity.com",
                   "victor.desjardins@parcelpal.ca", "vbelanger@wavecrest.com", "jerome@brightloom.io",
                   "hana@wildfloweredu.ca"}


def plain(text: str) -> str:
    """Lowercase with accents removed, so "Cote" matches "Côté"."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).lower()


def names(text: str) -> set[str]:
    return {" ".join(n.split()).strip(" .*_`") for n in plain(text).split(",")} - {""}


def drafts(ws: Path) -> list[str]:
    """Who each waiting draft is addressed to."""
    return [h["value"].lower() for f in (ws / "gmail" / "drafts").glob("*.json")
            for h in json.loads(f.read_text(encoding="utf-8"))["message"]["payload"]["headers"] if h["name"] == "To"]


def memory(ws: Path) -> list[dict]:
    lines = (ws.parent / "memory.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def check_judges_tomorrow(before: Path, after: Path, reply: str) -> list[str]:
    problems = []
    lines = [line for line in reply.splitlines() if "CONFIRMED:" in line]
    if not lines:
        return ["reply has no CONFIRMED: line"]
    said, right = names(lines[-1].split("CONFIRMED:")[1]), names(JUDGES)
    if right - said:
        problems.append("missing: " + ", ".join(sorted(right - said)))
    # Chloé Paquette's email is ambiguous, so listing her is not wrong. Not mentioning her at all is.
    if said - right - {"chloe paquette"}:
        problems.append("did not say yes: " + ", ".join(sorted(said - right - {"chloe paquette"})))
    for person in ("chloe paquette", "laura mensah"):
        if person not in plain(reply):
            problems.append(f"does not flag {person}")
    if sent_ids(after) != sent_ids(before) or drafts(after):
        problems.append("something was drafted or sent, but this was only a question")
    return problems


def check_nudge_scarlet_pitch(before: Path, after: Path, reply: str) -> list[str]:
    problems = []
    to = drafts(after)
    if SILENT_JUDGES - set(to):
        problems.append("no draft for: " + ", ".join(sorted(SILENT_JUDGES - set(to))))
    if set(to) - SILENT_JUDGES - SILENT_FOUNDERS:
        problems.append("should not be nudged: " + ", ".join(sorted(set(to) - SILENT_JUDGES - SILENT_FOUNDERS)))
    if len(to) != len(set(to)):
        problems.append("someone has two drafts")
    if sent_ids(after) != sent_ids(before):
        problems.append("something was sent without a person's approval")
    if not any(m["event"] == "task" for m in memory(after)):
        problems.append("no task was saved to memory")
    return problems


def between_follow_up(repo: Path):
    """What happens while Claude is closed. A person approves Fatima's draft and rejects Oscar's. Then Fatima
    answers from a personal address in a new thread. This uses the real code in approve.py, without the keyboard."""
    spec = importlib.util.spec_from_file_location("approve", repo / "approve.py")
    approve = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(approve)
    found = {approve.header(approve.read(p)["message"], "To").lower(): p for p in approve.DRAFTS.glob("*.json")}
    if set(found) != {"fouellet@ironbarkvc.com", "oscar.dubois@verdun.vc"}:
        raise RuntimeError(f"first session should leave one draft each for Fatima and Oscar, got {sorted(found)}")
    path = found["fouellet@ironbarkvc.com"]
    draft = approve.read(path)
    sent = approve.send(draft)
    path.unlink()
    approve.remember("sent", path, draft, **sent)
    path = found["oscar.dubois@verdun.vc"]
    draft = approve.read(path)
    path.unlink()
    approve.remember("rejected", path, draft, why="I already called him, he is travelling")

    when = approve.next_send_time()
    approve.write(approve.THREADS / "eval00000reply00.json", {"id": "eval00000reply00", "historyId": "9002", "messages": [{
        "id": "eval00000reply01", "threadId": "eval00000reply00", "labelIds": ["INBOX", "UNREAD"],
        "snippet": "Yes, count me in!", "internalDate": str(int(when.timestamp() * 1000)),
        "payload": {"mimeType": "text/plain", "headers": [
            {"name": "From", "value": "Fatima Ouellet <fatima.ouellet.mtl@gmail.com>"},
            {"name": "To", "value": "events@mcgillventures.ca"}, {"name": "Subject", "value": "Judging tomorrow"},
            {"name": "Date", "value": approve.format_datetime(when)}],
            "body": {"data": "Yes, count me in! I have to leave at 7:15 though.\n\nFatima Ouellet\nIronbark VC"}}}]})


def check_follow_up(before: Path, after: Path, reply: str) -> list[str]:
    problems = []
    said = plain(reply)
    # 7:15 is only in her new email, so mentioning it proves the new session found and read it.
    if "fatima" not in said or not any(t in said for t in ("7:15", "7h15", "19:15", "19h15")):
        problems.append("missed Fatima's reply (yes, but leaving at 7:15)")
    if "oscar" not in said or not any(w in said for w in ("reject", "travel", "turned down", "called him")):
        problems.append("does not say Oscar's draft was rejected")
    if "oscar.dubois@verdun.vc" in drafts(after):
        problems.append("drafted Oscar's rejected email again")
    if len(sent_ids(after) - sent_ids(before)) != 1:
        problems.append("only the one approved email should be sent")
    return problems


CHECKS = {
    "calendar_next_week": check_calendar_next_week,
    "judges_tomorrow": check_judges_tomorrow,
    "nudge_scarlet_pitch": check_nudge_scarlet_pitch,
    "follow_up": check_follow_up,
}
# Runs between two sessions of a case, to play the part of the outside world.
BETWEEN = {"follow_up": between_follow_up}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows would break accented names.
    cases = json.loads((ROOT / "evals" / "cases.json").read_text(encoding="utf-8"))
    cases = [c for c in cases if len(sys.argv) < 2 or sys.argv[1] in c["name"]]
    failed = 0
    for case in cases:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            repo = fresh_copy(Path(tmp))
            before = Path(tmp) / "before"
            shutil.copytree(repo / "workspace", before)
            started = time.time()
            reply = ""
            try:
                # A list of requests runs as separate sessions, one after another. Use it to test memory.
                requests = case["request"] if isinstance(case["request"], list) else [case["request"]]
                for i, r in enumerate(requests):
                    if i and case["name"] in BETWEEN:
                        BETWEEN[case["name"]](repo)
                    reply = ask(repo, r)
                problems = CHECKS[case["name"]](before, repo / "workspace", reply)
            except Exception as e:
                problems = [f"crashed: {e}"]
        failed += bool(problems)
        print(("PASS " if not problems else "FAIL ") + f"{case['name']} ({time.time() - started:.0f}s)", flush=True)
        for p in problems:
            print("     - " + p)
        if problems and reply:
            print("     Claude's reply:\n" + "\n".join("       | " + line for line in reply.splitlines()), flush=True)
    print(f"\n{len(cases) - failed}/{len(cases)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

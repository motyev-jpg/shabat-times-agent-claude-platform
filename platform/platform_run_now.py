"""Run the scheduled Shabbat-times deployment once now and follow it to the end.

The deployment id is read from platform_ids.json ({"deployment": "depl_..."}): first next to this
script, then in ~/Documents/ShabbatTimes/. Or pass it: --deployment depl_...
Needs ANTHROPIC_API_KEY (or an `ant auth login` profile).
Run: python -I platform_run_now.py
"""
import argparse
import json
from pathlib import Path

import anthropic


def deployment_id(arg: str | None) -> str:
    if arg:
        return arg
    for p in (Path(__file__).parent / "platform_ids.json",
              Path.home() / "Documents" / "ShabbatTimes" / "platform_ids.json"):
        if p.exists():
            return json.loads(p.read_text())["deployment"]
    raise SystemExit("no deployment id: pass --deployment or create platform_ids.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--deployment", help="deployment id (depl_...)")
    a = ap.parse_args()

    client = anthropic.Anthropic()
    run = client.beta.deployments.run(deployment_id(a.deployment))
    sid = getattr(run, "session_id", None) or run.id
    print("session:", sid)

    with client.beta.sessions.events.stream(session_id=sid) as stream:
        for ev in stream:
            if ev.type == "agent.message":
                for b in ev.content:
                    if b.type == "text":
                        print("AGENT:", b.text)
            elif ev.type == "agent.tool_use":
                print("TOOL:", str(getattr(ev, "input", ""))[:200])
            elif ev.type == "session.error":
                print("ERROR:", ev)
            elif ev.type == "session.status_idle":
                if ev.stop_reason.type != "requires_action":
                    print("idle:", ev.stop_reason.type)
                    break
            elif ev.type == "session.status_terminated":
                print("terminated")
                break

    s = client.beta.sessions.retrieve(session_id=sid)
    print("list_cost:", s.usage.list_cost)


if __name__ == "__main__":
    main()

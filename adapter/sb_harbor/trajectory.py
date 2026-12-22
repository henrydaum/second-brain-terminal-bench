"""A Second Brain transcript as an ATIF trajectory, the format `harbor view` shows and the leaderboard takes."""
from datetime import datetime, timezone

from harbor.models.trajectories import Trajectory


def when(node):
    at = node.get("at") or node.get("created")
    return datetime.fromtimestamp(at, tz=timezone.utc).isoformat() if isinstance(at, (int, float)) else None


def text(value):
    return value if isinstance(value, str) else "" if value is None else str(value)


def convert(transcript, session, name, version, model, total, cost):
    """The main chat's steps; helpers' chats stay in transcript.json, and their tokens are in the totals."""
    steps, open_calls = [], {}
    for node in transcript["conversations"][transcript["main"]]["nodes"]:
        body, step = node.get("body") or {}, None
        if node["kind"] == "UserSaid":
            step = {"source": "user", "message": text(body.get("text"))}
        elif node["kind"] in ("ContextNoted", "Compacted"):
            step = {"source": "system", "message": text(body.get("text") or body.get("summary"))}
        elif node["kind"] == "ModelSaid":
            usage = body.get("usage") or {}
            step = {"source": "agent", "message": text(body.get("text")), "model_name": model,
                    "metrics": {"prompt_tokens": usage.get("input_tokens"), "completion_tokens": usage.get("output_tokens"),
                                "cached_tokens": usage.get("cached_tokens")}}
            if body.get("reasoning"):
                step["reasoning_content"] = text(body["reasoning"])
            calls = [{"tool_call_id": c["id"], "function_name": c["name"],
                      "arguments": c["args"] if isinstance(c.get("args"), dict) else {"raw": c.get("args")}}
                     for c in body.get("tool_calls") or []]
            if calls:
                step["tool_calls"], step["observation"] = calls, {"results": []}
                open_calls.update({c["tool_call_id"]: step for c in calls})
        elif node["kind"] == "ToolAnswered" and body.get("call_id") in open_calls:
            said = text(body.get("result")) or text(body.get("error"))
            open_calls[body["call_id"]]["observation"]["results"].append({"source_call_id": body["call_id"], "content": said})
        if step:
            steps.append({"step_id": len(steps) + 1, "timestamp": when(node), **step})
    whole = {"schema_version": "ATIF-v1.7", "session_id": session, "steps": steps,
             "agent": {"name": name, "version": version or "unknown", "model_name": model},
             "final_metrics": {"total_prompt_tokens": total["input"], "total_completion_tokens": total["output"],
                               "total_cached_tokens": total["cached"], "total_cost_usd": cost, "total_steps": len(steps)}}
    return Trajectory.model_validate(whole).model_dump(mode="json", exclude_none=True)

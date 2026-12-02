"""Source policy identity plus dependency injection for local student records."""

import ast
import hashlib
import json
from functools import lru_cache
from pathlib import Path

from .context import approved_files
from .monthly_assignment import assignment_checks


@lru_cache(maxsize=1)
def engine():
    root = Path(__file__).parent
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    parts = []
    for filename, names in sorted(manifest.items()):
        nodes = {}
        for node in ast.parse((root / filename).read_text(encoding="utf-8")).body:
            key = getattr(node, "name", None)
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                key = node.targets[0].id
            if key in names:
                nodes[key] = node
        if set(nodes) != set(names):
            raise RuntimeError("The pinned assignment policy is incomplete")
        parts.extend(
            filename + ":" + name + ":" + ast.dump(nodes[name], include_attributes=False)
            for name in sorted(nodes)
        )
    return "apprentice-monthly-v1:" + hashlib.sha256("\n".join(parts).encode()).hexdigest()


def evaluate(payload, *, files, meeting_booked, allowed_ksbs, claimed_hours, today):
    if not isinstance(files, dict) or not isinstance(claimed_hours, dict) or today is None:
        raise ValueError("Local assignment ownership and hours must be verified before checking")
    token = approved_files.set(files)
    try:
        answer = (payload.get("monthlyAssignment") or {}).get("answerFile") or {}
        file = files.get(str(answer.get("id") or ""))
        answer_valid = bool(
            file
            and file["purpose"] == "answer"
            and file["filename"] == answer.get("name")
            and file["filename"].lower().endswith((".pdf", ".doc", ".docx"))
            and 0 < file["size_bytes"] <= 50 * 1024 * 1024
        )
        # All seven source ownership/aggregate dependencies are explicit. The
        # pure function cannot fall back to a source database or account.
        return assignment_checks(
            payload,
            evidence_ids=set(files),
            meeting_booked=bool(meeting_booked),
            allowed_ksbs=set(allowed_ksbs),
            claimed_hours=claimed_hours,
            today=today,
            answer_file_valid=answer_valid,
        )
    finally:
        approved_files.reset(token)

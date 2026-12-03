"""Type-aware local patches. Retain Source IDs, types, private media and quiz engines."""

import json
import math
from copy import deepcopy

from core import html
from core.errors import ServiceError

TEXT_FIELDS = {
    "learningBrief",
    "readingContent",
    "lessonContent",
    "transcript",
    "speakerNotes",
    "assignmentBrief",
    "reflectionPrompt",
    "learnerInstruction",
    "postWatchTask",
}
BOOL_FIELDS = {"required", "optional", "evidenceRequired", "completionConfirmationRequired"}
NUMBER_FIELDS = {
    "durationMinutes": 10080,
    "durationSeconds": 604800,
    "passMarkPercentage": 100,
    "requiredProgressPercentage": 100,
    "attemptsAllowed": 1000,
}


def settings_patch(values):
    result = {}
    for key, value in (values or {}).items():
        if key in TEXT_FIELDS and isinstance(value, str) and len(value) <= 100000:
            result[key] = html.clean(value)
        elif key in BOOL_FIELDS and isinstance(value, bool):
            result[key] = value
        elif (
            key in NUMBER_FIELDS
            and not isinstance(value, bool)
            and isinstance(value, (float, int))
            and math.isfinite(value)
            and 0 <= value <= NUMBER_FIELDS[key]
            and (key != "attemptsAllowed" or int(value) == value)
        ):
            result[key] = int(value) if key == "attemptsAllowed" else value
        else:
            raise ServiceError("invalid_activity_setting", "Choose a valid activity setting.")
    return result


def quiz_patches(quiz, edits):
    if not quiz:
        if edits:
            raise ServiceError("not_quiz", "This activity has no assessment to edit.")
        return {}
    existing = {str(q["id"]): q for q in quiz.get("questions", [])}
    result = {}
    seen_questions = set()
    for edit in edits or []:
        key = str(edit["id"])
        original = existing.get(key)
        if not original or key in seen_questions:
            raise ServiceError("quiz_changed", "Choose current assessment questions.", status=409)
        seen_questions.add(key)
        patch = {"text": html.clean(edit["text"]), "points": edit["points"]}
        if (
            not html.plain(patch["text"]).strip()
            or not math.isfinite(patch["points"])
            or not 0 < patch["points"] <= 1000
        ):
            raise ServiceError("invalid_question", "Give the question text and valid points.")
        answers = {str(a["id"]): a for a in original.get("answers", [])}
        changed = {}
        seen_answers = set()
        for answer in edit.get("answers", []):
            identity = str(answer["id"])
            if identity not in answers or identity in seen_answers:
                raise ServiceError("quiz_changed", "Choose current question options.", status=409)
            seen_answers.add(identity)
            text = answer["text"]
            if not isinstance(text, str) or not text.strip() or len(text) > 20000:
                raise ServiceError("invalid_answer", "Give each option its text.")
            if original["type"] == "image_matching":
                from apps.learning.lms_grading import _parse_image_matching_answer

                if _parse_image_matching_answer(text).get("imageUrl") != _parse_image_matching_answer(
                    answers[identity]["text"]
                ).get("imageUrl"):
                    raise ServiceError(
                        "image_changed", "Retain the source question image when editing its labels."
                    )
                text = json.dumps(_parse_image_matching_answer(text))
            else:
                text = html.clean(text)
            desired = {"text": text, "isCorrect": bool(answer["is_correct"])}
            if desired != {
                "text": answers[identity]["text"],
                "isCorrect": bool(answers[identity].get("isCorrect")),
            }:
                changed[identity] = desired
        effective = [{**a, **changed.get(str(a["id"]), {})} for a in original.get("answers", [])]
        if (
            original["type"] in {"single_choice", "true_false"}
            and sum(bool(a.get("isCorrect")) for a in effective) != 1
        ):
            raise ServiceError("correct_answer_required", "Choose one correct option.")
        if original["type"] == "multiple_choice" and not any(a.get("isCorrect") for a in effective):
            raise ServiceError("correct_answer_required", "Choose the correct options.")
        if original["type"] == "ordering" and len(edit.get("answers", [])) == len(answers):
            order = [str(a["id"]) for a in edit["answers"]]
            if order != [str(a["id"]) for a in original["answers"]]:
                patch["answer_order"] = order
        if changed:
            patch["answers"] = changed
        patch = {k: v for k, v in patch.items() if k in {"answers", "answer_order"} or v != original.get(k)}
        if patch:
            result[key] = patch
    return result


def apply(item, policy):
    # Source cache objects and fingerprints must remain unchanged by a local view.
    item = deepcopy(item)
    if policy.get("settings"):
        item = deepcopy(item)
        item["settings"] = {**item.get("settings", {}), **policy["settings"]}
        if "durationMinutes" in policy["settings"]:
            item["settings"]["durationSeconds"] = round(policy["settings"]["durationMinutes"] * 60)
        if item.get("quiz"):
            if "durationMinutes" in policy["settings"]:
                item["quiz"].update(duration=item["settings"]["durationSeconds"], time_unit="seconds")
            elif "durationSeconds" in policy["settings"]:
                item["quiz"].update(duration=policy["settings"]["durationSeconds"], time_unit="seconds")
            if "passMarkPercentage" in policy["settings"]:
                item["quiz"]["passing_grade"] = policy["settings"]["passMarkPercentage"]
            if "attemptsAllowed" in policy["settings"]:
                item["quiz"]["limit_attempts"] = policy["settings"]["attemptsAllowed"] > 0
    if policy.get("questions") and item.get("quiz"):
        item = deepcopy(item)
        for question in item["quiz"].get("questions", []):
            patch = policy["questions"].get(str(question["id"]), {})
            for key in ("text", "points"):
                if key in patch:
                    question[key] = patch[key]
            if patch.get("answer_order"):
                order = {key: index for index, key in enumerate(patch["answer_order"])}
                question["answers"].sort(key=lambda a: order.get(str(a["id"]), 0))
            for answer in question.get("answers", []):
                answer.update(patch.get("answers", {}).get(str(answer["id"]), {}))
    item["local_hidden"] = bool(policy.get("hidden"))
    item["local_removed"] = bool(policy.get("removed"))
    item["local_removed_at"] = policy.get("removed_at")
    return item

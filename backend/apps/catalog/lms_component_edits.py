"""Type-aware local patches. Retain Source IDs, types, private media and quiz engines."""

import json
import math
from copy import deepcopy

from core import html
from core.errors import ServiceError

from .lms_content_fields import FIELDS

TEXT_FIELDS = set(FIELDS)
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
    if policy.get("topics") and item.get("work_requirements"):
        for topic in item["work_requirements"].get("topics", []):
            topic.update(policy["topics"].get(str(topic["id"]), {}))
    if policy.get("quiz_structure") and item.get("quiz"):
        from apps.learning.lms_grading import NATIVE_ENGINE

        structure = policy["quiz_structure"]
        questions = {str(q["id"]): q for q in item["quiz"].get("questions", [])}
        questions.update(deepcopy(structure["added"]))
        for identity in structure["removed"]:
            questions.pop(identity, None)
        order = {identity: index for index, identity in enumerate(structure["order"])}
        item["quiz"]["questions"] = sorted(
            questions.values(), key=lambda q: order.get(str(q["id"]), len(order))
        )
        # A locally authored assessment uses the same native grader as its demo.
        # Historical attempts retain their original immutable engine and snapshot.
        item["quiz"]["engine"] = NATIVE_ENGINE
        item["quiz"].pop("original_quiz", None)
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
            for key in ("text", "points", "imageUrl"):
                if key in patch:
                    question[key] = patch[key]
            if "full_answers" in patch:
                question["answers"] = deepcopy(patch["full_answers"])
            if patch.get("answer_order"):
                order = {key: index for index, key in enumerate(patch["answer_order"])}
                question["answers"].sort(key=lambda a: order.get(str(a["id"]), 0))
            for answer in question.get("answers", []):
                answer.update(patch.get("answers", {}).get(str(answer["id"]), {}))
    item["local_hidden"] = bool(policy.get("hidden"))
    item["local_removed"] = bool(policy.get("removed"))
    item["local_removed_at"] = policy.get("removed_at")
    if policy.get("assets"):
        assets = {a["id"]: a for a in item.get("assets", [])}
        for identity in policy["assets"].get("removed", []):
            assets.pop(identity, None)
        assets.update(deepcopy(policy["assets"].get("added", {})))
        item["assets"] = list(assets.values())
    if policy and item.get("source_revision") or item.get("origin") == "local":
        from .lms_review import digest

        item["source_revision"] = digest(
            {"base": item.get("source_revision"), "id": item["id"], "local": policy}
        )
    return item


def assessment_patch(quiz, edits, assets):
    """Store only changed questions/options and explicit structural exceptions."""
    from apps.learning.lms_grading import NATIVE_ENGINE, _parse_image_matching_answer, quiz_submission_error

    if not quiz:
        raise ServiceError("not_quiz", "This activity has no assessment to edit.")
    existing = {str(q["id"]): q for q in quiz.get("questions", [])}
    types = {
        "single_choice",
        "multiple_choice",
        "true_false",
        "fill_gap",
        "matching",
        "image_matching",
        "ordering",
        "keywords",
    }
    if not edits:
        raise ServiceError("questions_required", "Keep at least one assessment question.")
    images = {a["uri"] for a in assets if a["kind"] == "image"}
    patches, added, result, seen = {}, {}, [], set()
    for edit in edits:
        identity = str(edit["id"])
        original = existing.get(identity)
        if identity in seen or (not original and not identity.startswith("LOCAL-Q-")):
            raise ServiceError("quiz_changed", "Choose current questions or add a new question.", status=409)
        seen.add(identity)
        kind = original["type"] if original else edit["type"]
        if kind not in types or (edit.get("type") and edit["type"] != kind):
            raise ServiceError("question_type", "Choose a supported question type.")
        text, points = html.clean(edit["text"]), edit["points"]
        if not html.plain(text).strip() or not math.isfinite(points) or not 0 < points <= 1000:
            raise ServiceError("invalid_question", "Enter question text and valid points.")
        question = {
            **deepcopy(original or {}),
            "id": original["id"] if original else identity,
            "text": text,
            "type": kind,
            "points": points,
        }
        image = edit.get("image_url", (original or {}).get("imageUrl", ""))
        if image and image not in images and image != (original or {}).get("imageUrl"):
            raise ServiceError("image_scope", "Choose an image uploaded to this activity.")
        question["imageUrl"] = image
        answer_ids, answers = set(), []
        known_answers = {str(a["id"]): a for a in (original or {}).get("answers", [])}
        for answer in edit.get("answers", []):
            aid = str(answer["id"])
            if aid in answer_ids or (aid not in known_answers and not aid.startswith("LOCAL-A-")):
                raise ServiceError("quiz_changed", "Choose current options or add a new option.", status=409)
            answer_ids.add(aid)
            value = answer["text"]
            if not isinstance(value, str) or not value.strip() or len(value) > 20000:
                raise ServiceError("invalid_answer", "Give every option its text.")
            if kind == "image_matching":
                pair = _parse_image_matching_answer(value)
                old_image = _parse_image_matching_answer(known_answers.get(aid, {}).get("text", "")).get(
                    "imageUrl"
                )
                if pair.get("imageUrl") not in images and pair.get("imageUrl") != old_image:
                    raise ServiceError("image_scope", "Choose an image from this activity for each pair.")
                value = json.dumps(pair)
            else:
                value = html.clean(value)
            answers.append(
                {
                    **deepcopy(known_answers.get(aid, {})),
                    "id": known_answers.get(aid, {}).get("id", aid),
                    "text": value,
                    "isCorrect": bool(answer["is_correct"]),
                }
            )
        question["answers"] = answers
        if len(answers) < (
            2
            if kind
            in {"single_choice", "multiple_choice", "true_false", "matching", "image_matching", "ordering"}
            else 1
        ):
            raise ServiceError("answers_required", "Add enough options for this question type.")
        if kind in {"single_choice", "true_false"} and sum(a["isCorrect"] for a in answers) != 1:
            raise ServiceError("correct_answer_required", "Choose one correct option.")
        if kind == "multiple_choice" and not any(a["isCorrect"] for a in answers):
            raise ServiceError("correct_answer_required", "Choose the correct options.")
        if original:
            delta = {
                k: question[k]
                for k in ("text", "points", "imageUrl")
                if question[k] != original.get(k, "" if k == "imageUrl" else None)
            }
            if answers != original.get("answers", []):
                delta["full_answers"] = answers
            if delta:
                patches[identity] = delta
        else:
            added[identity] = question
        result.append(question)
    definition = {**quiz, "engine": NATIVE_ENGINE, "questions": result}
    if quiz_submission_error(definition, {}):
        raise ServiceError("invalid_quiz", "Review the assessment answer key before saving.")
    return patches, {
        "added": added,
        "removed": [key for key in existing if key not in seen],
        "order": [str(q["id"]) for q in result],
    }

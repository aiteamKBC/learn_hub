"""Pinned pure legacy LMS grading; no source learner/database/network imports."""

import html
import json
import math
import re


class ContentUnavailable(ValueError):
    pass


LEGACY_ENGINE = "apprentice-legacy-v1:a799c1b1c4ce169056a36b07cb45a744edf10dcc999652a56bc82cced55d7ff9"


def as_list(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    return value if isinstance(value, list) else []


def clean_text(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", str(value or ""))).split())


def quiz_definition(quiz):
    if not isinstance(quiz, dict):
        return None
    raw_solutions = {
        str(row.get("question_id")): as_list(row.get("correct_answer"))
        for row in as_list(quiz.get("solutions"))
        if isinstance(row, dict)
    }
    questions, issues = [], []
    seen = set()
    for index, raw in enumerate(as_list(quiz.get("questions"))):
        if not isinstance(raw, dict):
            issues.append("An original question is incomplete.")
            continue
        qid = str(raw.get("question_id") or index + 1)
        if qid in seen:
            issues.append("An original question has a duplicate identifier.")
        seen.add(qid)
        options = [
            {
                "id": str(option.get("option_order") or oi + 1),
                "text": str(option.get("option_body") or option.get("option_text") or ""),
            }
            for oi, option in enumerate(as_list(raw.get("options")))
            if isinstance(option, dict)
        ]
        lookup = {}
        for option in options:
            lookup.setdefault(clean_text(option["text"]), []).append(option["id"])
        solution_ids = []
        for answer in raw_solutions.get(qid, []):
            matches = lookup.get(clean_text(answer), [])
            if len(matches) == 1:
                solution_ids.append(matches[0])
            else:
                issues.append("An original answer cannot be matched to its options.")
        kind = raw.get("question_type") or "single_choice"
        if kind not in ("single_choice", "multi_choice", "true_or_false", "true_false"):
            issues.append("This question needs additional grading information from the original course.")
        if not solution_ids or not options:
            issues.append("The original quiz is missing answer definitions.")
        if len({o["id"] for o in options}) != len(options):
            issues.append("An original question has duplicate option identifiers.")
        if kind != "multi_choice" and len(solution_ids) != 1:
            issues.append("The original single-choice answer is ambiguous.")
        questions.append(
            {
                "id": qid,
                "text": str(raw.get("question_body") or ""),
                "type": kind,
                "options": options,
                "solution_ids": solution_ids,
            }
        )
    try:
        maximum = float(quiz.get("maximum_score"))
        passing = float(quiz.get("passing_score"))
        if (
            not math.isfinite(maximum)
            or not math.isfinite(passing)
            or maximum <= 0
            or not 0 <= passing <= maximum
        ):
            raise ValueError()
        passing_percent = passing / maximum * 100
    except (ValueError, TypeError):
        passing_percent = None
        issues.append("The original passing score is unavailable.")
    if not questions:
        issues.append("The original quiz questions are unavailable.")
    configured = quiz.get("configured_questions")
    if configured is not None and str(configured).isdigit() and int(configured) != len(questions):
        issues.append("The original question list is incomplete.")
    return {
        "id": str(quiz.get("quiz_id") or ""),
        "body": str(quiz.get("quiz_body") or ""),
        "questions": questions,
        "passing_percent": passing_percent,
        "ready": not issues,
        "message": next(iter(dict.fromkeys(issues)), ""),
        "scoring": "equal_questions_all_correct_options",
    }


def grade_quiz(definition, answers):
    quiz = definition.get("quiz")
    if not quiz or not quiz.get("ready"):
        raise ContentUnavailable("This quiz is not ready for automatic marking.")
    if not isinstance(answers, dict) or set(answers) != {q["id"] for q in quiz["questions"]}:
        raise ValueError("Answer every question before submitting.")
    correct = 0
    review = []
    for question in quiz["questions"]:
        selected = answers[question["id"]]
        valid_ids = {option["id"] for option in question["options"]}
        if (
            not isinstance(selected, list)
            or not selected
            or any(not isinstance(v, str) or v not in valid_ids for v in selected)
        ):
            raise ValueError("One or more answers are invalid.")
        if len(set(selected)) != len(selected) or (question["type"] != "multi_choice" and len(selected) != 1):
            raise ValueError("Select a valid answer for each question.")
        is_correct = set(selected) == set(question["solution_ids"])
        correct += is_correct
        review.append({"question_id": question["id"], "is_correct": is_correct})
    score = correct / len(quiz["questions"]) * 100
    return {"score_percent": round(score, 4), "passed": score >= quiz["passing_percent"], "review": review}

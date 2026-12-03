"""Editable learner fields, kept separately so unrelated Source fields stay live."""

from html import escape

from core import html

FIELDS = {
    "shortDescription": "Short description",
    "learningBrief": "Learning instructions",
    "readingContent": "Reading text",
    "lessonContent": "Lesson text",
    "transcript": "Transcript",
    "speakerNotes": "Presentation notes",
    "lessonMaterialsNotes": "Material notes",
    "listeningFocus": "Listening focus",
    "postWatchTask": "After watching",
    "reflectionPrompt": "Reflection prompt",
    "learnerInstruction": "Learner instructions",
    "assignmentBrief": "Assignment brief",
    "submissionInstructions": "Submission instructions",
    "markingRubric": "Marking rubric",
}
BY_KIND = {
    "video": ["learningBrief", "transcript", "postWatchTask"],
    "podcast": ["learningBrief", "listeningFocus", "transcript"],
    "audio": ["learningBrief", "listeningFocus", "transcript"],
    "presentation": ["learningBrief", "speakerNotes", "lessonMaterialsNotes"],
    "powerpoint": ["learningBrief", "speakerNotes", "lessonMaterialsNotes"],
    "reading": ["readingContent", "learningBrief"],
    "assignment": ["assignmentBrief", "submissionInstructions", "markingRubric"],
    "reflection": ["reflectionPrompt", "learnerInstruction"],
    "quiz": ["learnerInstruction"],
}


def definitions(item):
    values = item.get("settings", {})
    keys = list(
        dict.fromkeys(
            [
                *BY_KIND.get(item["type"], ["learningBrief"]),
                *(key for key in FIELDS if isinstance(values.get(key), str) and values[key]),
            ]
        )
    )
    return [{"key": key, "label": FIELDS[key]} for key in keys]


def display_text(value):
    """Present structured Source notes as readable text, retaining their meaning."""
    if isinstance(value, list):
        return "<ul>" + "".join("<li>" + display_text(part) + "</li>" for part in value) + "</ul>"
    if isinstance(value, dict):
        return (
            "<dl>"
            + "".join(
                "<dt>" + escape(str(key).replace("_", " ")) + "</dt><dd>" + display_text(part) + "</dd>"
                for key, part in value.items()
            )
            + "</dl>"
        )
    return html.clean(str(value or ""))

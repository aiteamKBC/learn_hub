"""Pinned source pure rules. Ownership, storage and bookings are verified locally."""

import json
import re

_RESOURCE_PREFIXES = ("https://", "http://", "/curriculum_api/curriculum/uploads/")


_TAGS = re.compile(r"<[^>]*>")


def topic_id(value):
    if value in (None, ""):
        return ""
    if not isinstance(value, str) or value not in {"1", "2", "3"}:
        raise ValueError("Choose Topic 1, 2 or 3.")
    return value


def _has_text(value):
    return bool(_TAGS.sub("", str(value or "")).replace("&nbsp;", " ").strip())


def topic_has_content(topic):
    """A topic a learner can open: it has a question, instructions or a resource."""
    return bool(
        _has_text(topic.get("question")) or _has_text(topic.get("instructions")) or topic.get("resources")
    )


def _topic(identity, row):
    resources = row.get("resources") if isinstance(row.get("resources"), list) else []
    return {
        "id": identity,
        "name": str(row.get("name") or ""),
        "question": str(row.get("question") or ""),
        "instructions": str(row.get("instructions") or ""),
        "resources": [
            file
            for file in resources
            if isinstance(file, dict) and str(file.get("url") or "").startswith(_RESOURCE_PREFIXES)
        ],
    }


def definitions(value):
    """The topics an author configured, keeping their ids.

    The builder stores three slots; an empty slot is not an option and is not
    offered to learners. Ids are never renumbered: submissions are saved
    against them.
    """
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            return []
    if not isinstance(value, list) or not value:
        return []
    result = []
    for identity in ("1", "2", "3"):
        row = next(
            (item for item in value if isinstance(item, dict) and str(item.get("id")) == identity), None
        )
        topic = _topic(identity, row) if row is not None else None
        if topic and topic_has_content(topic):
            result.append(topic)
    return result


def topics_from_settings(settings):
    settings = settings or {}
    topics = definitions(settings.get("assignmentTopics"))
    if topics:
        return topics
    url = settings.get("assignmentFileUrl") or settings.get("uploadedFileUrl")
    resources = (
        [
            {
                "fileName": settings.get("assignmentFileName")
                or settings.get("uploadedFileName")
                or "Assignment file",
                "url": url,
                "size": settings.get("uploadedFileSize") or 0,
                "contentType": settings.get("uploadedFileContentType") or "",
            }
        ]
        if url
        else []
    )
    # An assignment without topics is a single Topic 1, even before it has
    # content: drafts and submissions made since topics existed use that id.
    return [
        _topic(
            "1",
            {
                "question": settings.get("assignmentContent") or settings.get("assignmentBrief") or "",
                "instructions": settings.get("submissionInstructions") or "",
                "resources": resources,
            },
        )
    ]

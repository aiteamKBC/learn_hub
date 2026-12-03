"""Readable Source overview text, including the LMS's structured overview format."""

import ast
import json
from html import escape

from core import html


def overview(data):
    for field in ("module_overview", "description"):
        value = data.get(field) or ""
        if isinstance(value, str) and value.lstrip().startswith("{"):
            try:
                value = json.loads(value[:20000])
            except (ValueError, TypeError):
                try:
                    value = ast.literal_eval(value[:20000])
                except (ValueError, SyntaxError, TypeError, RecursionError):
                    value = ""
        if isinstance(value, dict):
            parts = [value.get(key) for key in ("summary", "description")]
            for section in value.get("descriptionSections") or []:
                if not isinstance(section, dict):
                    continue
                title = section.get("title") or section.get("heading")
                if isinstance(title, str) and title.strip():
                    parts.append("<h3>" + escape(title) + "</h3>")
                parts.append(section.get("body") or section.get("content"))
            value = "\n".join(part for part in parts if isinstance(part, str))
        if isinstance(value, str) and html.plain(value).strip():
            return html.clean(value)
    return ""

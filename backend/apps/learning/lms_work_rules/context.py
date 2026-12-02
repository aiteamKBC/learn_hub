"""Only server-verified local files may satisfy the pure presentation check."""

from contextvars import ContextVar

approved_files = ContextVar("local_lms_work_files", default=None)


def missing_dependency(*args, **kwargs):
    raise RuntimeError("Local assignment ownership dependencies must be supplied explicitly")


def valid_uploaded_presentation(payload):
    selected = payload.get("monthlyAssignment", {}).get("uploadedPresentation") or {}
    file = (approved_files.get() or {}).get(str(selected.get("id") or ""))
    return bool(
        file
        and file["purpose"] == "presentation"
        and file["filename"].lower().endswith((".ppt", ".pptx"))
        and 0 < file["size_bytes"] <= 50 * 1024 * 1024
    )

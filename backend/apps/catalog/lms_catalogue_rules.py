"""Catalogue-only screening; Source records and existing learner rights are retained."""

import re

from core import html

_TEST_NAME = re.compile(
    r"(?<![a-z0-9])(?:test\d*|testing|demo\d*|sandbox|placeholder)(?![a-z])"
    r"|(?:تجريبي(?:ة)?|تجربة)"
    r"|(?:khaled|khalid|khaleeda|khalida)[\s_-]*cover"
    r"|cover[\s_-]*(?:khaled|khalid|khaleeda|khalida)"
    r"|(?:خالد|خالدة|خليدة)\s*(?:كوفر|cover)",
    re.IGNORECASE,
)


def is_test_reference(row):
    data = row.source_metadata or {}
    names = [row.source_title, *(data.get(key) for key in ("programme_name", "cohort_name", "group_name"))]
    return any(_TEST_NAME.search(html.plain(str(name or ""))) for name in names)


def verified_video_count(row):
    proof = row.mapping_info.get("bunny_verification") or {}
    if proof.get("eligible") is not True:
        return 0
    return sum(max(0, int(item.get("video_count") or 0)) for item in proof.get("collections", []))

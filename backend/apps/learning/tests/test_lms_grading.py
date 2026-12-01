"""Native grading fixtures and a guard against drifting from the exported engine."""

import ast
import hashlib
import json
from pathlib import Path
from unittest import TestCase

from apps.learning import lms_grading as grader


class NativeLmsGradingTests(TestCase):
    def test_vendored_pure_functions_match_the_declared_source_ast_hash(self):
        tree = ast.parse(Path(grader.__file__).read_text(encoding="utf-8"))
        constants = {"IMAGE_MATCHING_KIND", "IMAGE_SOURCE_PATTERN", "CHOICE_TYPES"}
        parts = [(node.name, node) for node in tree.body if isinstance(node, ast.FunctionDef)]
        parts += [
            (node.targets[0].id, node)
            for node in tree.body
            if isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in constants
        ]
        digest = hashlib.sha256(
            "\n".join(ast.dump(node, include_attributes=False) for _, node in sorted(parts)).encode()
        ).hexdigest()
        self.assertEqual(grader.NATIVE_ENGINE, "apprentice-native-v1:" + digest)

    def test_all_eight_native_types_and_partial_credit(self):
        def answer(key, text, correct=False, order=0):
            return {"id": key, "text": text, "isCorrect": correct, "sortOrder": order}

        cases = [
            ("single_choice", [answer(1, " Same answer ", True), answer(2, "same answer")], 2, 6),
            ("true_false", [answer(1, "True", True), answer(2, "False")], 2, 0),
            ("multiple_choice", [answer(1, "A", True), answer(2, "B", True), answer(3, "C")], [1, 2], 6),
            ("fill_gap", [answer(1, " Learning   objective ")], "learning objective", 6),
            (
                "matching",
                [answer(1, "Left A -> Right A"), answer(2, "Left B -> Right B")],
                {"1": "Right A"},
                3,
            ),
            (
                "image_matching",
                [
                    answer(
                        1,
                        json.dumps(
                            {
                                "kind": "image_matching_pair",
                                "imageUrl": "https://example.test/image.png",
                                "label": "Diagram",
                                "match": "System",
                            }
                        ),
                    )
                ],
                {"1": "System"},
                6,
            ),
            ("ordering", [answer(1, "First", order=0), answer(2, "Second", order=1)], [2, 1], 0),
            (
                "keywords",
                [answer(1, "Scope"), answer(2, "Cost"), answer(3, "Time")],
                ["SCOPE", "cost", "extra"],
                4,
            ),
        ]
        for kind, answers, submitted, expected in cases:
            with self.subTest(kind=kind):
                question = {"id": 1, "type": kind, "points": 6, "text": "Question", "answers": answers}
                self.assertEqual(grader._grade_question(question, submitted)["earned"], expected)
                safe = grader._scrub_answer_key({"questions": [question]})
                serialised = json.dumps(safe)
                self.assertNotIn("isCorrect", serialised)
                self.assertNotIn("sortOrder", serialised)

import ast
import hashlib
from pathlib import Path

from django.test import SimpleTestCase

from apps.learning.lms_legacy_grading import LEGACY_ENGINE, grade_quiz, quiz_definition


class LegacyGradingTests(SimpleTestCase):
    def definition(self):
        return quiz_definition(
            {
                "quiz_id": 1,
                "maximum_score": 100,
                "passing_score": 70,
                "questions": [
                    {
                        "question_id": "single",
                        "question_type": "single_choice",
                        "question_body": "Choose one",
                        "options": [
                            {"option_order": 1, "option_body": "A"},
                            {"option_order": 2, "option_body": "B"},
                        ],
                    },
                    {
                        "question_id": "multiple",
                        "question_type": "multi_choice",
                        "question_body": "Choose both",
                        "options": [
                            {"option_order": 1, "option_body": "X"},
                            {"option_order": 2, "option_body": "Y"},
                            {"option_order": 3, "option_body": "Z"},
                        ],
                    },
                ],
                "solutions": [
                    {"question_id": "single", "correct_answer": ["A"]},
                    {"question_id": "multiple", "correct_answer": ["X", "Y"]},
                ],
            }
        )

    def test_legacy_score_is_equal_question_weight_and_requires_all_correct_options(self):
        definition = {"quiz": self.definition()}
        passed = grade_quiz(definition, {"single": ["1"], "multiple": ["1", "2"]})
        self.assertEqual((passed["score_percent"], passed["passed"]), (100, True))
        partial = grade_quiz(definition, {"single": ["1"], "multiple": ["1"]})
        self.assertEqual((partial["score_percent"], partial["passed"]), (50, False))
        extra = grade_quiz(definition, {"single": ["1"], "multiple": ["1", "2", "3"]})
        self.assertEqual(extra["score_percent"], 50)
        with self.assertRaises(ValueError):
            grade_quiz(definition, {"single": ["1"]})

    def test_pure_function_ast_is_pinned_to_the_source_engine(self):
        import apps.learning.lms_legacy_grading as grading

        names = {"as_list", "clean_text", "quiz_definition", "grade_quiz"}
        tree = ast.parse(Path(grading.__file__).read_text(encoding="utf-8"))
        nodes = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names}
        digest = hashlib.sha256(
            "\n".join(ast.dump(nodes[name], include_attributes=False) for name in sorted(nodes)).encode()
        ).hexdigest()
        self.assertEqual(LEGACY_ENGINE, "apprentice-legacy-v1:" + digest)

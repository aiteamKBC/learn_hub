"""Run only the scoped Admin Instructor unit tests with database and network disabled."""

import json
import os
import socket
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.dev"
with (
    patch("dotenv.load_dotenv"),
    patch.dict(os.environ, {"DATABASE_URL": "postgresql://localhost/disabled", "DATABASE_URL_OWNER": "",
                            "DATABASE_URL_REPLICA": "", "REDIS_URL": ""}),
    patch.object(socket.socket, "connect", side_effect=AssertionError("Network disabled")),
):
    import django
    from django.conf import settings

    settings.DATABASES = {"default": {"ENGINE": "django.db.backends.dummy"}}
    settings.DATABASE_ROUTERS = []
    django.setup()
    if "--schema" in sys.argv:
        from core.api import api
        path = ROOT / "logs" / "instructors-openapi.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(api.get_openapi_schema(), default=str), encoding="utf-8")
        print("Offline schema exported; database and network disabled.")
        sys.exit(0)
    suite = unittest.TestSuite([
        unittest.defaultTestLoader.loadTestsFromName("core.tests.test_instructors_offline"),
        unittest.defaultTestLoader.loadTestsFromName("apps.payouts.tests.test_course_rule_selection"),
        unittest.defaultTestLoader.loadTestsFromName("apps.commerce.tests.test_commission_guards"),
        unittest.defaultTestLoader.loadTestsFromName("apps.payouts.tests.test_payout_safety"),
    ])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(not result.wasSuccessful())

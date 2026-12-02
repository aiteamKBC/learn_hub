"""Disposable local PostgreSQL only; external credentials and DNS are disabled.

Run with the backend virtualenv. Requires the local workspace_review database on
127.0.0.1:55440 with the synthetic roles described in the harness README.
"""

import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT / "backend")
from dotenv import dotenv_values

local_values = dotenv_values(ROOT / "backend/.env", interpolate=False)
source_media = os.environ.get("LMS_TEST_ALLOW_SOURCE_MEDIA") == "1"
project_storage = os.environ.get("LMS_TEST_ALLOW_PROJECT_STORAGE") == "1"
for key in set(local_values) | set(os.environ):
    if key.startswith(
        (
            "BUNNY_",
            "STRIPE_",
            "AZURE_",
            "MICROSOFT_",
            "GRAPH_",
            "MAIL_",
            "GOOGLE_",
            "COACHING_",
            "LMS_SOURCE_",
        )
    ):
        os.environ[key] = ""
os.environ.update(
    {
        "DJANGO_SETTINGS_MODULE": "config.settings.dev",
        "DATABASE_URL": "postgresql://lms_app:local_catalog_app_only@127.0.0.1:55440/workspace_review",
        "DATABASE_URL_OWNER": "postgresql://lms_owner:local_catalog_owner_only@127.0.0.1:55440/workspace_review",
        "DATABASE_URL_REPLICA": "",
        "TEST_DB_NAME": "test_lms_isolated",
        "LEARNHUB_WORKSPACE_PREVIEW": "1",
        "LEARNHUB_WORKSPACE_PREVIEW_SECRET": "local-workspace-activation-for-isolated-tests-only-0000000000",
        "LEARNHUB_DEV_WORKSPACES": "0",
        "REDIS_URL": "",
        "MAIL_MODE": "console",
        "DJANGO_SECRET_KEY": "local-catalog-check-only-key-with-no-production-access",
        "LMS_SOURCE_ENABLED": "0",
        "LMS_SOURCE_TOKEN": "",
    }
)
if source_media:
    assert (
        local_values.get("LMS_SOURCE_BASE_URL")
        == "https://lms.kentbusinesscollege.org/login_api/content-export/v1/"
    )
    os.environ.update(
        {
            key: value
            for key, value in local_values.items()
            if key.startswith("LMS_SOURCE_") and isinstance(value, str)
        }
    )
    os.environ["LMS_SOURCE_ENABLED"] = "1"
    if os.environ.get("LMS_TEST_LIVE_READ") == "1":
        os.environ["LMS_SOURCE_LIVE"] = "1"
if project_storage:
    os.environ.update({key: value for key, value in local_values.items() if key.startswith("AZURE_STORAGE_") and isinstance(value, str)})
resolve = socket.getaddrinfo


def isolated_dns(host, *args, **kwargs):
    name = host.decode() if isinstance(host, bytes) else host
    if source_media and name == "lms.kentbusinesscollege.org":
        return resolve(host, *args, **kwargs)
    if project_storage and name in {"login.microsoftonline.com", local_values["AZURE_STORAGE_ACCOUNT_NAME"] + ".blob.core.windows.net"}:
        return resolve(host, *args, **kwargs)
    if name not in {"127.0.0.1", "localhost", "::1", socket.gethostname(), None}:
        raise OSError("External network disabled in LMS browser checks")
    return resolve(host, *args, **kwargs)


socket.getaddrinfo = isolated_dns
import django

django.setup()
from django.conf import settings
from django.core.management import execute_from_command_line

settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
settings.CSRF_TRUSTED_ORIGINS = ["http://127.0.0.1:5187"]

if __name__ == "__main__":
    if sys.argv[1:] == ["fixture-partial"]:
        from lms_partial_fixture import main

        main()
    elif len(sys.argv) == 4 and sys.argv[1] == "settle-partial":
        from lms_partial_fixture import settle

        settle(sys.argv[2], int(sys.argv[3]))
    elif sys.argv[1:] == ["fixture-achievement"]:
        from lms_achievement_fixture import main

        main()
    elif sys.argv[1:] == ["fixture-attendance"]:
        from lms_attendance_fixture import main

        main()
    elif sys.argv[1:] == ["fixture-reflection"]:
        from lms_reflection_fixture import main

        main()
    elif sys.argv[1:] == ["fixture-work"]:
        from lms_work_fixture import main

        main()
    elif sys.argv[1:] == ["fixture-delivery"]:
        from lms_delivery_fixture import main

        main()
    elif sys.argv[1:] == ["fixture-live"]:
        from lms_live_fixture import main

        main()
    elif sys.argv[1:] in (["fixture"], ["fixture-real"]):
        from lms_acceptance_fixture import main

        main(real=sys.argv[1] == "fixture-real")
    else:
        execute_from_command_line(["manage.py", *sys.argv[1:]])

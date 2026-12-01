import os
import socket

from .base import *  # noqa: F401,F403
from .base import MIDDLEWARE

DEBUG = True

# Local actor switcher (core/dev_switch.py). Lives only in dev settings, never in prod.
DEV_ACTOR_SWITCH = os.getenv("LEARNHUB_DEV_WORKSPACES", "1") == "1"

# Phones open the Vite dev server through this computer's current LAN address. DHCP can
# change that address between sessions, so trust the machine's active addresses
# automatically in development instead of leaving mobile sign-in tied to a stale IP.
_LAN_HOSTS = sorted(
    {
        info[4][0]
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        if info[4][0] != "127.0.0.1"
    }
)
ALLOWED_HOSTS = list(dict.fromkeys([*ALLOWED_HOSTS, *_LAN_HOSTS]))
# The browser sends the address bar's origin with every write, and Django refuses writes
# from an untrusted origin (CSRF 403). Vite answers on localhost and 127.0.0.1, and moves to
# 5174, 5175... when 5173 is already taken, so trust that small port range on every address.
_DEV_ORIGINS = [
    f"http://{host}:{port}" for host in ("localhost", "127.0.0.1", *_LAN_HOSTS) for port in range(5173, 5181)
]
CORS_ALLOWED_ORIGINS = list(dict.fromkeys([*CORS_ALLOWED_ORIGINS, *_DEV_ORIGINS]))
CSRF_TRUSTED_ORIGINS = list(dict.fromkeys([*CSRF_TRUSTED_ORIGINS, *_DEV_ORIGINS]))

# Warn on N+1 queries and slow requests while developing (adds X-DB-Queries header).
MIDDLEWARE = [*MIDDLEWARE[:-1], "core.middleware.QueryBudgetMiddleware", MIDDLEWARE[-1]]

# Dev can run without built static files.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

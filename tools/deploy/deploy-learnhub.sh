#!/usr/bin/env bash
set -euo pipefail
umask 077
exec /root/learnhub-deploy-runtime/bin/python /root/learnhub-deploy/learnhub.py --run

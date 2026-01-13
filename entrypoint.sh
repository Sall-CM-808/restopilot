#!/usr/bin/env sh
set -e

exec gunicorn --config gunicorn-cfg.py core.wsgi

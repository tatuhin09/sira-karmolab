#!/bin/sh
set -eu
exec gunicorn -c pilot_gunicorn.py --workers 1 --threads 4 --timeout 45 --bind "0.0.0.0:${PORT:-8000}" 'azure_preview:from_env()'

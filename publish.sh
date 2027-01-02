#!/bin/sh
# Collect finished web sessions, plan again and send out the week. Setup is in README.md.
# The secret key comes from the Mac's Keychain, so it is never in a file.
cd "$(dirname "$0")" || exit 1
SUPABASE_URL=$(cat state/supabase_url) || exit 1
SUPABASE_SECRET_KEY=$(security find-generic-password -s academic-engine-supabase -w) || exit 1
export SUPABASE_URL SUPABASE_SECRET_KEY
PYTHONPATH=src exec .venv/bin/python -m academic_engine publish "$@"

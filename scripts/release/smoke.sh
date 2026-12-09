#!/usr/bin/env bash
# Fail unless the backend at URL answers requests that need the database.
#
#     scripts/release/smoke.sh https://solveki-backend-...run.app
#
# The bogus session cookie makes /auth/me/ look the session up in the database
# (sessions are DB-backed), so a 200 means the code started and can query its
# schema, without needing an account. Retries while a new instance starts.
set -uo pipefail

url=${1%/}
for attempt in $(seq 1 10); do
  code=$(curl -s -o body.txt -w '%{http_code}' --max-time 60 \
    -H "Cookie: sessionid=smoke-$attempt" "$url/auth/me/")
  echo "attempt $attempt: GET /auth/me/ -> $code $(head -c 120 body.txt)"
  if [ "$code" = 200 ] && grep -q '"authenticated"' body.txt; then
    exit 0
  fi
  sleep 10
done
echo "::error::$url did not answer /auth/me/ with 200."
exit 1

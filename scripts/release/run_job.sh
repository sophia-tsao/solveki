#!/usr/bin/env bash
# Run a manage.py command against a service's database as a Cloud Run job, and
# fail if it fails. Used by .github/workflows/deploy-backend.yml for migrations
# and post-deploy seeding.
#
#     SERVICE=solveki-backend REGION=us-central1 \
#       scripts/release/run_job.sh IMAGE migrate --noinput
#
# The job runs IMAGE (the release's image) with the service's own service
# account, env vars and secrets, copied from the service on every run so they
# can't drift. So GitHub never sees the database URL, and commands that decrypt
# student names (NAME_KMS_KEY) work the same as in the service.
set -euo pipefail

image=$1
shift
job="$SERVICE-manage"
args=$(IFS=,; echo "manage.py,$*")

svc=$(gcloud run services describe "$SERVICE" --region "$REGION" --format=json)
account=$(jq -r '.spec.template.spec.serviceAccountName' <<<"$svc")
# Not needed by management commands. The CORS and CSRF origins are left out
# because production's has a trailing slash, which fails corsheaders' system
# check (corsheaders.E014) that every manage.py command runs.
skip='["CORS_ALLOWED_ORIGINS","CSRF_TRUSTED_ORIGINS","PERF_LOGIN_TOKEN"]'
env_vars=$(jq -r --argjson skip "$skip" '
  [.spec.template.spec.containers[0].env[]?
   | select(.value != null) | select(.name as $n | $skip | index($n) | not)
   | "\(.name)=\(.value)"] | join("@")' <<<"$svc")
secrets=$(jq -r --argjson skip "$skip" '
  [.spec.template.spec.containers[0].env[]?
   | select(.valueFrom.secretKeyRef != null) | select(.name as $n | $skip | index($n) | not)
   | "\(.name)=\(.valueFrom.secretKeyRef.name):\(.valueFrom.secretKeyRef.key)"] | join("@")' <<<"$svc")

# "^@^" makes @ the list separator, so values may contain commas.
config=(--image "$image" --service-account "$account"
  --command python --args "$args"
  --tasks 1 --max-retries 0 --task-timeout 20m --cpu 1 --memory 1Gi)
[ -n "$env_vars" ] && config+=(--set-env-vars "^@^$env_vars")
[ -n "$secrets" ] && config+=(--set-secrets "^@^$secrets")

echo "Running 'manage.py $*' as job $job"
gcloud run jobs deploy "$job" --region "$REGION" --quiet "${config[@]}"

status=0
gcloud run jobs execute "$job" --region "$REGION" --wait --quiet || status=$?

# Show the command's output in the workflow log (it lands in Cloud Logging a
# few seconds after the job ends).
execution=$(gcloud run jobs executions list --job "$job" --region "$REGION" \
  --limit 1 --format='value(metadata.name)')
sleep 15
echo "---- output of $execution ----"
gcloud logging read --freshness 1h --order asc --limit 1000 --format='value(textPayload)' \
  "resource.type=\"cloud_run_job\" AND resource.labels.job_name=\"$job\" AND labels.\"run.googleapis.com/execution_name\"=\"$execution\"" ||
  echo "(could not read the job's logs)"
echo "----"

if [ "$status" -ne 0 ]; then
  echo "::error::'manage.py $*' failed on $SERVICE's database (execution $execution)."
fi
exit "$status"

#!/usr/bin/env bash
# One-time setup so .github/workflows/release.yml can deploy the staging and
# production backends, run their migrations, and merge staging into main.
# Safe to re-run: every step skips what already exists or is idempotent.
#
# Google Cloud:
#   - service account github-staging-deployer: builds from source and deploys
#     solveki-backend-staging, runs its migration job (as the staging runtime
#     account), reads job logs
#   - service account github-prod-deployer: deploys an existing image to
#     solveki-backend and runs its migration job (as the production runtime
#     account). It can't build, and nothing else can use it (below).
#   - workload identity pool "github" + provider "github-actions": GitHub's
#     OIDC tokens are accepted only from this repo's staging branch, so no key
#     file exists anywhere. The production deployer additionally accepts only
#     jobs in the backend-production GitHub environment, which only the
#     staging branch may deploy to.
#   - Secret Manager secret solveki-staging-perf-token, mounted on the staging
#     service as PERF_LOGIN_TOKEN (turns on auth/perf-login/ there only)
#
# GitHub:
#   - repo variable GCP_WIF_PROVIDER, secret PERF_LOGIN_TOKEN
#   - environments backend-staging and backend-production, each with its own
#     GCP_DEPLOY_SA variable; backend-production restricted to staging
#   - environment release-approval: every release waits there for
#     RELEASE_APPROVER to approve it before production
#   - "Allow GitHub Actions to create and approve pull requests", so the
#     release can open the staging -> main PR
#
# Needs: gcloud signed in as a project owner, and gh signed in to the repo as
# an admin.
set -euo pipefail

PROJECT=solveki
PROJECT_NUMBER=889079853058
REGION=us-central1
REPO=sophia-tsao/solveki
STAGING_SERVICE=solveki-backend-staging
PROD_SERVICE=solveki-backend
STAGING_DEPLOYER=github-staging-deployer@$PROJECT.iam.gserviceaccount.com
PROD_DEPLOYER=github-prod-deployer@$PROJECT.iam.gserviceaccount.com
STAGING_RUNTIME=solveki-staging@$PROJECT.iam.gserviceaccount.com
# Production's runtime account; also the account Cloud Build uses for source
# builds.
PROD_RUNTIME=$PROJECT_NUMBER-compute@developer.gserviceaccount.com
POOL=github
PROVIDER=github-actions
POOL_ID=projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL
# GitHub user who approves releases before production.
RELEASE_APPROVER=${RELEASE_APPROVER:-sophia-tsao}
GH=${GH:-gh}

gcloud config set project "$PROJECT" >/dev/null

grant_project() {  # member role...
  local member=$1
  shift
  for role in "$@"; do
    gcloud projects add-iam-policy-binding "$PROJECT" --condition=None --quiet \
      --member "serviceAccount:$member" --role "$role" >/dev/null
  done
}

ensure_sa() {  # email display-name
  gcloud iam service-accounts describe "$1" >/dev/null 2>&1 ||
    gcloud iam service-accounts create "${1%%@*}" --display-name "$2"
}

echo "== Staging deploy service account"
ensure_sa "$STAGING_DEPLOYER" "GitHub Actions: staging deploys"
# run.developer: deploy, move traffic, create and run the migration job.
grant_project "$STAGING_DEPLOYER" roles/run.sourceDeveloper roles/run.developer \
  roles/serviceusage.serviceUsageConsumer roles/logging.viewer
for sa in "$STAGING_RUNTIME" "$PROD_RUNTIME"; do
  gcloud iam service-accounts add-iam-policy-binding "$sa" --quiet \
    --member "serviceAccount:$STAGING_DEPLOYER" --role roles/iam.serviceAccountUser >/dev/null
done
# Migrations now run inside Cloud Run as the runtime account, so the deployer
# no longer reads the staging database URL (earlier versions granted it).
gcloud secrets remove-iam-policy-binding solveki-staging-database-url --quiet \
  --member "serviceAccount:$STAGING_DEPLOYER" --role roles/secretmanager.secretAccessor \
  >/dev/null 2>&1 || true

echo "== Production deploy service account"
ensure_sa "$PROD_DEPLOYER" "GitHub Actions: production deploys"
grant_project "$PROD_DEPLOYER" roles/run.developer \
  roles/serviceusage.serviceUsageConsumer roles/logging.viewer
gcloud iam service-accounts add-iam-policy-binding "$PROD_RUNTIME" --quiet \
  --member "serviceAccount:$PROD_DEPLOYER" --role roles/iam.serviceAccountUser >/dev/null

echo "== Workload identity federation (GitHub -> Google Cloud, no keys)"
gcloud iam workload-identity-pools describe "$POOL" --location global >/dev/null 2>&1 ||
  gcloud iam workload-identity-pools create "$POOL" --location global \
    --display-name "GitHub Actions"
gcloud iam workload-identity-pools providers describe "$PROVIDER" \
  --location global --workload-identity-pool "$POOL" >/dev/null 2>&1 ||
  gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" \
    --location global --workload-identity-pool "$POOL" \
    --display-name "GitHub Actions" \
    --issuer-uri "https://token.actions.githubusercontent.com" \
    --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition "assertion.repository == '$REPO' && assertion.ref == 'refs/heads/staging'"
# Staging: any workflow job on staging.
gcloud iam service-accounts add-iam-policy-binding "$STAGING_DEPLOYER" --quiet \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/$POOL_ID/attribute.repository/$REPO" >/dev/null
# Production: only jobs in the backend-production environment (their token's
# subject names the environment instead of the branch).
gcloud iam service-accounts add-iam-policy-binding "$PROD_DEPLOYER" --quiet \
  --role roles/iam.workloadIdentityUser \
  --member "principal://iam.googleapis.com/$POOL_ID/subject/repo:$REPO:environment:backend-production" >/dev/null

echo "== Perf-login token (staging only)"
if ! gcloud secrets describe solveki-staging-perf-token >/dev/null 2>&1; then
  python -c "import secrets; print(secrets.token_urlsafe(32), end='')" |
    gcloud secrets create solveki-staging-perf-token --data-file=- --replication-policy automatic
fi
gcloud secrets add-iam-policy-binding solveki-staging-perf-token --quiet \
  --member "serviceAccount:$STAGING_RUNTIME" --role roles/secretmanager.secretAccessor >/dev/null
if ! gcloud run services describe "$STAGING_SERVICE" --region "$REGION" --format=json |
    grep -q '"PERF_LOGIN_TOKEN"'; then
  gcloud run services update "$STAGING_SERVICE" --region "$REGION" --quiet \
    --update-secrets PERF_LOGIN_TOKEN=solveki-staging-perf-token:latest
fi

echo "== GitHub repo settings"
"$GH" variable set GCP_WIF_PROVIDER --repo "$REPO" \
  --body "projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL/providers/$PROVIDER"
gcloud secrets versions access latest --secret solveki-staging-perf-token |
  "$GH" secret set PERF_LOGIN_TOKEN --repo "$REPO"

echo '{}' | "$GH" api -X PUT "repos/$REPO/environments/backend-staging" --input - >/dev/null
"$GH" variable set GCP_DEPLOY_SA --repo "$REPO" --env backend-staging --body "$STAGING_DEPLOYER"

echo '{"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}' |
  "$GH" api -X PUT "repos/$REPO/environments/backend-production" --input - >/dev/null
if ! "$GH" api "repos/$REPO/environments/backend-production/deployment-branch-policies" \
    --jq '.branch_policies[].name' | grep -qx staging; then
  "$GH" api -X POST "repos/$REPO/environments/backend-production/deployment-branch-policies" \
    -f name=staging -f type=branch >/dev/null
fi
"$GH" variable set GCP_DEPLOY_SA --repo "$REPO" --env backend-production --body "$PROD_DEPLOYER"

# Releases wait here for a person before production. Self-review is allowed:
# the reviewer is usually the one who pushed.
reviewer_id=$("$GH" api "users/$RELEASE_APPROVER" --jq .id)
cat <<JSON | "$GH" api -X PUT "repos/$REPO/environments/release-approval" --input - >/dev/null
{"reviewers": [{"type": "User", "id": $reviewer_id}], "prevent_self_review": false,
 "deployment_branch_policy": {"protected_branches": false, "custom_branch_policies": true}}
JSON
if ! "$GH" api "repos/$REPO/environments/release-approval/deployment-branch-policies" \
    --jq '.branch_policies[].name' | grep -qx staging; then
  "$GH" api -X POST "repos/$REPO/environments/release-approval/deployment-branch-policies" \
    -f name=staging -f type=branch >/dev/null
fi

# The repo-level GCP_DEPLOY_SA predates the environments. Remove it so a job
# missing its environment's variable fails instead of falling back to it.
"$GH" variable delete GCP_DEPLOY_SA --repo "$REPO" >/dev/null 2>&1 || true

"$GH" api -X PUT "repos/$REPO/actions/permissions/workflow" \
  -f default_workflow_permissions=read -F can_approve_pull_request_reviews=true

echo "Done. Push to staging (or run the Release workflow on staging) to release."

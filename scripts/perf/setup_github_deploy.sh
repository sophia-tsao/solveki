#!/usr/bin/env bash
# One-time setup so .github/workflows/staging-deploy.yml can deploy the staging
# backend and sign in to it for the performance check. Safe to re-run: steps
# that already exist are skipped or are idempotent.
#
# Creates:
#   - service account github-staging-deployer, allowed to source-deploy to
#     Cloud Run, act as the staging runtime and build service accounts, and read
#     the staging database URL (for migrations)
#   - workload identity pool "github" + provider "github-actions": GitHub's OIDC
#     tokens are accepted only from this repo's staging branch, so no key file
#     exists anywhere
#   - Secret Manager secret solveki-staging-perf-token, mounted on the staging
#     service as PERF_LOGIN_TOKEN (turns on auth/perf-login/ there only)
#   - GitHub repo variables GCP_WIF_PROVIDER, GCP_DEPLOY_SA and secret
#     PERF_LOGIN_TOKEN
#
# Needs: gcloud signed in as a project owner, and gh signed in to the repo.
set -euo pipefail

PROJECT=solveki
PROJECT_NUMBER=889079853058
REGION=us-central1
REPO=sophia-tsao/solveki
SERVICE=solveki-backend-staging
DEPLOYER=github-staging-deployer@$PROJECT.iam.gserviceaccount.com
STAGING_RUNTIME=solveki-staging@$PROJECT.iam.gserviceaccount.com
BUILD_SA=$PROJECT_NUMBER-compute@developer.gserviceaccount.com
POOL=github
PROVIDER=github-actions
GH=${GH:-gh}

gcloud config set project "$PROJECT" >/dev/null

echo "== Deploy service account"
gcloud iam service-accounts describe "$DEPLOYER" >/dev/null 2>&1 ||
  gcloud iam service-accounts create github-staging-deployer \
    --display-name "GitHub Actions: staging deploys"
for role in roles/run.sourceDeveloper roles/serviceusage.serviceUsageConsumer roles/logging.viewer; do
  gcloud projects add-iam-policy-binding "$PROJECT" --condition=None --quiet \
    --member "serviceAccount:$DEPLOYER" --role "$role" >/dev/null
done
for sa in "$STAGING_RUNTIME" "$BUILD_SA"; do
  gcloud iam service-accounts add-iam-policy-binding "$sa" --quiet \
    --member "serviceAccount:$DEPLOYER" --role roles/iam.serviceAccountUser >/dev/null
done
gcloud secrets add-iam-policy-binding solveki-staging-database-url --quiet \
  --member "serviceAccount:$DEPLOYER" --role roles/secretmanager.secretAccessor >/dev/null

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
gcloud iam service-accounts add-iam-policy-binding "$DEPLOYER" --quiet \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL/attribute.repository/$REPO" >/dev/null

echo "== Perf-login token"
if ! gcloud secrets describe solveki-staging-perf-token >/dev/null 2>&1; then
  python -c "import secrets; print(secrets.token_urlsafe(32), end='')" |
    gcloud secrets create solveki-staging-perf-token --data-file=- --replication-policy automatic
fi
gcloud secrets add-iam-policy-binding solveki-staging-perf-token --quiet \
  --member "serviceAccount:$STAGING_RUNTIME" --role roles/secretmanager.secretAccessor >/dev/null
gcloud run services update "$SERVICE" --region "$REGION" --quiet \
  --update-secrets PERF_LOGIN_TOKEN=solveki-staging-perf-token:latest

echo "== GitHub repo settings"
"$GH" variable set GCP_WIF_PROVIDER --repo "$REPO" \
  --body "projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL/providers/$PROVIDER"
"$GH" variable set GCP_DEPLOY_SA --repo "$REPO" --body "$DEPLOYER"
gcloud secrets versions access latest --secret solveki-staging-perf-token |
  "$GH" secret set PERF_LOGIN_TOKEN --repo "$REPO"

echo "Done. Push to staging (or run the workflow by hand) to deploy and measure."

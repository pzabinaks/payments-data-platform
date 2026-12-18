#local variables
locals {
  github_repo = "pzabinaks/payments-data-platform"
  ci_datasets = toset(["dbt_ci", "dbt_ci_staging", "dbt_ci_intermediate", "dbt_ci_marts", "dbt_ci_snapshots", ])
}

# Services for access
resource "google_project_service" "ci_apis" {
  for_each = toset([
    "iam",
    "iamcredentials",
    "sts",
  ])

  service            = "${each.key}.googleapis.com"
  disable_on_destroy = false
}

# New account
resource "google_service_account" "pdp_ci" {
  account_id   = "pdp-ci"
  display_name = "Payments Data Platform CI/CD"
  description  = "Service account impersonated by GitHub Actions via Workload Identity Federation"

  depends_on = [google_project_service.ci_apis]
}

# a# Project-level: may run BigQuery jobs only. Data access comes from dataset-level grants
resource "google_project_iam_member" "pdp_ci_bq_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.pdp_ci.email}"
}

# set expire 
resource "google_bigquery_dataset" "ci_datasets" {
  for_each = local.ci_datasets

  dataset_id                  = each.value
  location                    = var.location
  default_table_expiration_ms = 86400000
  delete_contents_on_destroy  = true
}

#  Grant pdp-ci dataEditor access to all five CI datasets
resource "google_bigquery_dataset_iam_member" "pdp_ci_editor" {
  for_each = google_bigquery_dataset.ci_datasets

  project    = var.project_id
  dataset_id = each.value.dataset_id
  role       = "roles/bigquery.dataEditor"
  member     = "serviceAccount:${google_service_account.pdp_ci.email}"
}

# Dataset-level role: grants read-only access strictly to the 'raw' dataset
resource "google_bigquery_dataset_iam_member" "pdp_ci_raw_reader" {
  project    = var.project_id
  dataset_id = google_bigquery_dataset.raw.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.pdp_ci.email}"
}


resource "google_data_catalog_taxonomy_iam_member" "pdp_ci_taxonomy_viewer" {
  taxonomy = google_data_catalog_taxonomy.pii_taxonomy.id
  role     = "roles/datacatalog.viewer"
  member   = "serviceAccount:${google_service_account.pdp_ci.email}"
}

# Workload Identity Pool
resource "google_iam_workload_identity_pool" "github_pool" {
  project                   = var.project_id
  workload_identity_pool_id = "github-actions-pool"
  display_name              = "GitHub Actions Pool"
  description               = "Workload Identity Pool for GitHub Actions CI/CD"

  depends_on = [google_project_service.ci_apis]
}

# GitHub OIDC Provider
resource "google_iam_workload_identity_pool_provider" "github_provider" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github_pool.workload_identity_pool_id
  workload_identity_pool_provider_id = "github-provider"
  display_name                       = "GitHub OIDC Provider"

  # Map GitHub OIDC token claims to Google attributes
  attribute_mapping = {
    "google.subject"       = "assertion.sub"
    "attribute.actor"      = "assertion.actor"
    "attribute.repository" = "assertion.repository"
    "attribute.ref"        = "assertion.ref"
  }

  # Restrict token exchange strictly to your GitHub repository (or org)
  attribute_condition = "assertion.repository == '${local.github_repo}'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

# Allow tokens from your GitHub repo to impersonate the pdp-ci service account
resource "google_service_account_iam_member" "pdp_ci_wif_user" {
  service_account_id = google_service_account.pdp_ci.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github_pool.name}/attribute.repository/${local.github_repo}"
}


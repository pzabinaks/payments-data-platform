output "gcs_bucket_name" {
  value       = google_storage_bucket.my_bucket.name
  description = "The globally unique name of the created Cloud Storage bucket."
}

output "bigquery_dataset_raw" {
  value       = google_bigquery_dataset.raw.dataset_id
  description = "The unique ID of the created BigQuery dataset"
}


output "bigquery_dataset_staging" {
  value       = google_bigquery_dataset.staging.dataset_id
  description = "The unique ID of the created BigQuery dataset"
}

output "bigquery_dataset_marts" {
  value       = google_bigquery_dataset.marts.dataset_id
  description = "The unique ID of the created BigQuery dataset"
}

# Outputs from ci_wif
output "workload_identity_provider" {
  value = google_iam_workload_identity_pool_provider.github_provider.name
}

output "service_account_email" {
  value = google_service_account.pdp_ci.email
}
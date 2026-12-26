terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.0"
    }
  }
}

# 1. Access variables inside a provider block
provider "google" {
  project = var.project_id
  region  = var.region
}

# 2. Create a Cloud Storage Bucket
resource "google_storage_bucket" "my_bucket" {
  name          = "${var.project_id}-raw" # Globally unique bucket name
  location      = var.location            # Multi-region or single region (e.g., US-CENTRAL1)
  storage_class = "STANDARD"

  # Force delete of bucket and contents
  force_destroy = true

  public_access_prevention    = "enforced"
  uniform_bucket_level_access = true
}

# 3. Grant Read Rights using an IAM Member resource
resource "google_storage_bucket_iam_member" "pdp_loader_objects" {

  bucket = google_storage_bucket.my_bucket.name

  role = "roles/storage.objectUser"

  member = "serviceAccount:${var.loader_sa_email}"
}


# Create a BigQuery Dataset for raw data
resource "google_bigquery_dataset" "raw" {
  dataset_id                 = "raw"
  location                   = var.location
  delete_contents_on_destroy = true
}


# 4. Grant BigQuery Data Editor Rights to pdp-loader
resource "google_bigquery_dataset_iam_member" "pdp_loader_editor" {
  # References the local name of your dataset resource
  dataset_id = google_bigquery_dataset.raw.dataset_id

  # The exact role for editing dataset data (tables, views, etc.)
  role = "roles/bigquery.dataEditor"

  member = "serviceAccount:${var.loader_sa_email}"
}

# There will be separate grant on following datasets later (transforming job)

# Create a BigQuery Dataset for staging data
resource "google_bigquery_dataset" "staging" {
  dataset_id                 = "staging"
  location                   = var.location
  delete_contents_on_destroy = true
}

# Create a BigQuery Dataset for marts data
resource "google_bigquery_dataset" "marts" {
  dataset_id                 = "marts"
  location                   = var.location
  delete_contents_on_destroy = true
}

# PII part -------------------------------------

# 1. Enable Data Catalog and BigQuery Data Policy APIs
resource "google_project_service" "masking_apis" {
  for_each = toset([
    "datacatalog",
    "bigquerydatapolicy",
  ])

  project            = var.project_id
  service            = "${each.key}.googleapis.com"
  disable_on_destroy = false
}

# 2. Create the PII Taxonomy (must match your BigQuery dataset location: eu)
resource "google_data_catalog_taxonomy" "pii_taxonomy" {
  project                = var.project_id
  region                 = "eu"
  display_name           = "PII Classification"
  description            = "Taxonomy for confidential PII columns in payments-data-platform"
  activated_policy_types = ["FINE_GRAINED_ACCESS_CONTROL"]

  depends_on = [google_project_service.masking_apis]
}

# 3. Policy Tag 1: Default Masking (for customer name)
resource "google_data_catalog_policy_tag" "pii_default_mask" {
  taxonomy     = google_data_catalog_taxonomy.pii_taxonomy.id
  display_name = "Confidential - Default Mask"
  description  = "Masks string values empty string"
}

# 4. Policy Tag 2: SHA256 Masking (for customer email)
resource "google_data_catalog_policy_tag" "pii_sha256_mask" {
  taxonomy     = google_data_catalog_taxonomy.pii_taxonomy.id
  display_name = "Confidential - SHA256 Mask"
  description  = "Hashes string values with SHA256 for Masked Readers"
}

# 5. Data Policy 1: Attach DEFAULT_MASKING_VALUE rule to Tag 1
resource "google_bigquery_datapolicy_data_policy" "default_mask_policy" {
  project          = var.project_id
  location         = "eu"
  data_policy_id   = "pii_default_mask_policy"
  policy_tag       = google_data_catalog_policy_tag.pii_default_mask.name
  data_policy_type = "DATA_MASKING_POLICY"

  data_masking_policy {
    predefined_expression = "DEFAULT_MASKING_VALUE"
  }
}

# 6. Data Policy 2: Attach SHA256 rule to Tag 2
resource "google_bigquery_datapolicy_data_policy" "sha256_mask_policy" {
  project          = var.project_id
  location         = "eu"
  data_policy_id   = "pii_sha256_mask_policy"
  policy_tag       = google_data_catalog_policy_tag.pii_sha256_mask.name
  data_policy_type = "DATA_MASKING_POLICY"

  data_masking_policy {
    predefined_expression = "SHA256"
  }
}

#7. Grant reader to masked values
resource "google_bigquery_datapolicy_data_policy_iam_member" "pdp_loader_masked_reader" {
for_each = {
  default = google_bigquery_datapolicy_data_policy.default_mask_policy.data_policy_id
  sha256  = google_bigquery_datapolicy_data_policy.sha256_mask_policy.data_policy_id
}

  project        = var.project_id
  location       = "eu"
  data_policy_id = each.value
  role           = "roles/bigquerydatapolicy.maskedReader"
  member         = "serviceAccount:${var.loader_sa_email}"
}

# 8. Raw (unmasked) PII access, granted on the policy tags (only if raw_pii_reader is set)
resource "google_data_catalog_policy_tag_iam_member" "raw_pii_reader" {
  for_each = var.raw_pii_reader == null ? {} : {
    default = google_data_catalog_policy_tag.pii_default_mask.name
    sha256  = google_data_catalog_policy_tag.pii_sha256_mask.name
  }

  policy_tag = each.value
  role       = "roles/datacatalog.categoryFineGrainedReader"
  member     = var.raw_pii_reader
}
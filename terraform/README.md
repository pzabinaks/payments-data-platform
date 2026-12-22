# Terraform — GCP Infrastructure & Governance

Provisions the Google Cloud resources for **Payments Data Platform**, including:
- **Storage & Warehouse:** GCS raw landing bucket and BigQuery datasets (`raw`, `staging`, `marts`, plus auto-expiring `dbt_ci*` datasets).
- **Least-Privilege IAM & WIF:** `pdp-loader` and `pdp-ci` service accounts, plus keyless Workload Identity Federation (OIDC) for GitHub Actions.
- **Data Governance:** Data Catalog PII taxonomy, policy tags, and BigQuery dynamic data masking policies (`DEFAULT_MASKING_VALUE` and `SHA256`).

## Prerequisites

- [Terraform](https://developer.hashicorp.com/terraform/instal)
- [Google Cloud SDK (`gcloud`)](https://docs.cloud.google.com/sdk/docs/install-sdk)
  ```bash
  gcloud auth application-default login
  ```
- A local `terraform.tfvars` file defining required variables (`project_id`, `region`, `location`, `loader_sa_email`, `github_repo`).

## How to Apply

```bash
cd terraform

# 1. Initialize providers and modules
terraform init

# 2. Preview planned changes
terraform plan

# 3. Apply infrastructure changes
terraform apply
```

### Reading Unmasked PII (`TF_VAR_raw_pii_reader`)

By default, `raw_pii_reader` defaults to `null` (so `for_each` evaluates to an empty map `{}`) and PII columns (`name`, `email`) remain masked (`""` and `SHA256` hashes) for `Masked Reader` principals—even for project owners.

To temporarily grant your user account unmasked read access (`roles/datacatalog.categoryFineGrainedReader`) for verification:

```bash
export TF_VAR_raw_pii_reader="user:$(gcloud config get-value account)"
terraform apply
```

To revoke unmasked access after testing (falls back to `default = null` and destroys the IAM bindings):

```bash
unset TF_VAR_raw_pii_reader
terraform apply
```
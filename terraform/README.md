# Terraform — GCP Infrastructure & Governance

Provisions the Google Cloud resources for **Payments Data Platform**, including:
- **Storage & Warehouse:** GCS raw landing bucket and BigQuery datasets (`raw`, `staging`, `marts`, plus auto-expiring `dbt_ci*` datasets).
- **Least-Privilege IAM & WIF:** creates the `pdp-ci` service account (for GitHub Actions, via keyless
  Workload Identity Federation / OIDC) and grants least-privilege roles to both `pdp-ci` and the
  existing `pdp-loader` (created outside Terraform with `gcloud`).
- **Data Governance:** Data Catalog PII taxonomy, policy tags, and BigQuery dynamic data masking policies (`DEFAULT_MASKING_VALUE` and `SHA256`).

## Prerequisites

- [Terraform](https://developer.hashicorp.com/terraform/install)
- [Google Cloud SDK (`gcloud`)](https://docs.cloud.google.com/sdk/docs/install-sdk)
  ```bash
  gcloud auth application-default login
  ```
- Terraform.tfvars (committed; IDs and names only, no secrets) sets project_id, region, location and loader_sa_email. The optional raw_pii_reader is never committed (see below).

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
State is local (terraform.tfstate, gitignored). If it's lost, Terraform no longer knows what it manages. Existing resources can be adopted again with terraform import (done once for the dbt_ci_* datasets).



### Who sees PII (`name`, `email`)

The PII columns carry policy tags with fine-grained access control enforced. What a query returns
depends only on the caller's grants, and **project ownership does not override them**:

| Caller's grant | `SELECT name, email` returns | Granted to |
|---|---|---|
| none | **Access Denied** (owners included) | everyone by default |
| `roles/bigquerydatapolicy.maskedReader` on the data policies | `''` for name, SHA-256 hash for email | `pdp-loader` (stands in for an analyst) |
| `roles/datacatalog.categoryFineGrainedReader` on the policy tags | real values | `var.raw_pii_reader`, only when set |

`pdp-ci` can *attach* the tags during `dbt build` (taxonomy viewer) but cannot read the protected columns.

### Granting and revoking raw access (`TF_VAR_raw_pii_reader`)

`raw_pii_reader` defaults to `null`, which means no raw-access grant is created. The value is never
committed: set it from your shell for the current session.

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
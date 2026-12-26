variable "project_id" {
  type        = string
  description = "The ID of the Google Cloud project"
}

variable "region" {
  type        = string
  description = "Name of the region"
}

variable "location" {
  type        = string
  description = "Location"
}


variable "loader_sa_email" {
  type        = string
  description = "Loader email"
}

variable "raw_pii_reader" {
  type        = string
  description = "IAM member allowed to read raw (unmasked) PII, e.g. user:..., group:... Set via TF_VAR_raw_pii_reader; never committed."
  default = null
}
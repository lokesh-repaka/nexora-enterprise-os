# ==============================================================================
# NEXORA Multi-Cloud Terraform Root — GCP (P14-5)
# Enforces remote state locking via GCS object versioning & lock files.
# ==============================================================================

terraform {
  required_version = ">= 1.9.0"

  backend "gcs" {
    bucket = "nexora-terraform-state-prod"
    prefix = "gcp/platform"
  }

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.10"
    }
  }
}

variable "environment" {
  type        = string
  default     = "production"
  description = "Deployment environment name."
}

variable "image_tag" {
  type        = string
  default     = "latest"
  description = "Container image tag deployed to Cloud Run."
}

output "cloud_provider" {
  value = "gcp"
}

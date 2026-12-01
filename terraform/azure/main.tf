# ==============================================================================
# NEXORA Multi-Cloud Terraform Root — Azure (P14-5)
# Enforces remote state locking via Azure Blob Storage lease.
# ==============================================================================

terraform {
  required_version = ">= 1.9.0"

  backend "azurerm" {
    resource_group_name  = "nexora-tfstate-rg"
    storage_account_name = "nexoratfstateprod"
    container_name       = "tfstate"
    key                  = "azure/platform/terraform.tfstate"
  }

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.10"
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
  description = "Container image tag deployed to Azure Container Apps."
}

output "cloud_provider" {
  value = "azure"
}

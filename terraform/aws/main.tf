# ==============================================================================
# NEXORA Multi-Cloud Terraform Root — AWS (P14-5)
# Enforces remote state locking via S3 + DynamoDB.
# ==============================================================================

terraform {
  required_version = ">= 1.9.0"

  backend "s3" {
    bucket         = "nexora-terraform-state-prod"
    key            = "aws/platform/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "nexora-terraform-locks"
    encrypt        = true
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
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
  description = "Container image tag deployed to ECS/Fargate."
}

output "cloud_provider" {
  value = "aws"
}

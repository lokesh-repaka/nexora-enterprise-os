---
trigger: glob
globs: "**/terraform/**, **/deploy/**, **/.github/**, **/Dockerfile*"
---
# Infrastructure & Multi-Cloud Guidelines (TechOps Corp)
- Reusable Terraform modules must maintain equivalent architectural parity across AWS, Azure, and GCP.
- Remote state locking must be enabled (S3 / Azure Blob / GCS) for staging and production workspaces.
- Never hardcode secrets or credentials in .tf files or Dockerfiles; use Secrets Manager / Key Vault / Secret Manager.
- The Autonomous Deployment Agent operates under strict read-only/recommendation privileges; production apply requires human click-through.

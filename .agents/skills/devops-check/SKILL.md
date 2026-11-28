---
name: devops-check
description: Validate Terraform plans (AWS/Azure/GCP), Docker multi-stage configurations, and CI workflow files.
---

# DevOps & Infrastructure Check Workflow

Use this skill when altering Terraform configurations, Dockerfiles, or GitHub Actions pipelines.

## Procedure

1. **Validate Terraform Modules**:
   - Verify syntax and provider blocks across cloud platforms:
     `terraform fmt -check && terraform validate`
   - Check state backend locking and cross-cloud parity (AWS/Azure/GCP).

2. **Audit Docker Configurations**:
   - Check multi-stage build definitions, non-root user execution, and secret isolation.

3. **Inspect CI/CD Workflows**:
   - Validate `.github/workflows/` files for offline test gates and deployment privileges.

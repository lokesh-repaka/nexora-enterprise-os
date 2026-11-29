# SOC-2 Compliance Summary

## Scope
TechOps Corp undergoes an annual independent SOC-2 Type II audit conducted by an AICPA-accredited CPA firm. The audit scope evaluates the design and operating effectiveness of controls relevant to the Trust Services Criteria of Security, Availability, and Confidentiality. The audit covers all cloud multi-tenant infrastructure, production VPCs, CI/CD deployment pipelines, and our Autonomous Operations Agent runtime.

## Controls
All TechOps Corp production environments implement the following mandatory controls:
1. Multi-factor authentication (MFA) with FIDO2/WebAuthn hardware tokens for all operational access.
2. End-to-end data encryption using AES-256 at rest and TLS 1.3 in transit.
3. Automated continuous vulnerability scanning and static code analysis on all build pipelines.
4. Immutable append-only audit logging for all human approvals and autonomous agent actions.

## Okta SCIM
TechOps Corp provides native Okta SCIM 2.0 integration for enterprise identity lifecycle management. User provisioning, role-based access control (RBAC) synchronization, and immediate de-provisioning are enforced in real time across the platform. Supported SAML 2.0 and OIDC single sign-on (SSO) providers include Okta, Microsoft Entra ID, Google Workspace, and Ping Identity.

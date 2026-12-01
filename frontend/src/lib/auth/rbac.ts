/**
 * Client-side RBAC helpers mirroring backend/app/core/security.py (F20).
 *
 * NOTE: Client-side UI guards improve operator UX only. Authoritative RBAC is
 * always enforced server-side via JWT verification and require_role() guards.
 */

import type { UserRole } from "@/lib/api";

export function canApproveHitl(role: UserRole | null | undefined): boolean {
  return role === "operator" || role === "admin";
}

export function canManageKnowledge(role: UserRole | null | undefined): boolean {
  return role === "admin";
}

export function canViewOperations(role: UserRole | null | undefined): boolean {
  return (
    role === "viewer" ||
    role === "sdr" ||
    role === "operator" ||
    role === "admin"
  );
}

export const ROLE_LABELS: Record<UserRole, string> = {
  viewer: "Viewer (Read-Only)",
  sdr: "SDR (Sales)",
  operator: "Operator (HITL)",
  admin: "Admin (Full)",
};

export const ROLE_BADGE_CLASSES: Record<UserRole, string> = {
  viewer: "border-slate-500/30 bg-slate-500/15 text-slate-300",
  sdr: "border-nexora-accent/30 bg-nexora-accent/15 text-nexora-accent",
  operator: "border-nexora-amber/30 bg-nexora-amber/15 text-nexora-amber",
  admin: "border-nexora-emerald/30 bg-nexora-emerald/15 text-nexora-emerald",
};

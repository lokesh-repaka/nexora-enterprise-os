"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Lock } from "lucide-react";
import { useAuth } from "@/lib/auth/AuthContext";
import { canApproveHitl, canManageKnowledge } from "@/lib/auth/rbac";

interface RoleGuardProps {
  require: "approve" | "admin";
  fallback?: ReactNode;
  children: ReactNode;
}

export function RoleGuard({ require, fallback = null, children }: RoleGuardProps) {
  const { user } = useAuth();
  const allowed =
    require === "approve"
      ? canApproveHitl(user?.role)
      : canManageKnowledge(user?.role);

  if (!allowed) {
    return <>{fallback}</>;
  }
  return <>{children}</>;
}

interface ApproveActionButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "approve" | "reject" | "modify";
  children: ReactNode;
}

const VARIANT_STYLES: Record<"approve" | "reject" | "modify", string> = {
  approve:
    "bg-nexora-emerald text-slate-950 hover:bg-emerald-400 disabled:bg-nexora-elevated disabled:text-nexora-muted",
  reject:
    "bg-nexora-rose text-white hover:bg-rose-400 disabled:bg-nexora-elevated disabled:text-nexora-muted",
  modify:
    "bg-nexora-amber text-slate-950 hover:bg-amber-400 disabled:bg-nexora-elevated disabled:text-nexora-muted",
};

/**
 * Role-aware HITL governance action button (F20).
 * Automatically disabled for `viewer` and `sdr` roles with clear operator tooltip.
 */
export function ApproveActionButton({
  variant = "approve",
  disabled,
  className = "",
  title,
  children,
  ...rest
}: ApproveActionButtonProps) {
  const { user } = useAuth();
  const permitted = canApproveHitl(user?.role);
  const isDisabled = Boolean(disabled || !permitted);

  const tooltip = !permitted
    ? `Requires operator or admin role (current role: ${user?.role ?? "unauthenticated"})`
    : title;

  return (
    <button
      type="button"
      disabled={isDisabled}
      aria-disabled={isDisabled}
      title={tooltip}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-60 ${VARIANT_STYLES[variant]} ${className}`}
      {...rest}
    >
      {!permitted ? <Lock className="h-3.5 w-3.5" /> : null}
      <span>{children}</span>
    </button>
  );
}

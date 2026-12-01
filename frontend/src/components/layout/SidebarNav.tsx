"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BookOpen,
  Building2,
  LayoutDashboard,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

const OPERATIONS_NAV: NavItem[] = [
  { label: "Overview", href: "/", icon: LayoutDashboard },
  { label: "Workflows", href: "/workflows", icon: Activity },
  { label: "HITL Approvals", href: "/approvals", icon: ShieldCheck, badge: "Gate" },
];

const INTELLIGENCE_NAV: NavItem[] = [
  { label: "Accounts & CRM", href: "/accounts", icon: Building2 },
  { label: "Knowledge Base", href: "/knowledge", icon: BookOpen },
];

function NavSection({ title, items }: { title: string; items: NavItem[] }) {
  const pathname = usePathname();

  return (
    <div className="space-y-1">
      <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-nexora-muted/70">
        {title}
      </p>
      <ul className="space-y-1">
        {items.map((item) => {
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;

          return (
            <li key={item.href}>
              <Link
                href={item.href}
                className={`flex items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-nexora-accent/15 text-nexora-accent ring-1 ring-inset ring-nexora-accent/30"
                    : "text-nexora-muted hover:bg-nexora-elevated hover:text-nexora-text"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </span>
                {item.badge ? (
                  <span className="rounded bg-nexora-amber/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-nexora-amber">
                    {item.badge}
                  </span>
                ) : null}
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function SidebarNav() {
  return (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r border-nexora-border bg-nexora-surface">
      <div className="flex h-16 items-center gap-3 border-b border-nexora-border px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-nexora-accent to-nexora-indigo text-slate-950 shadow-sm">
          <Sparkles className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-bold tracking-wider text-nexora-text">
            NEXORA
          </p>
          <p className="truncate text-[11px] text-nexora-muted">
            Operations Control Center
          </p>
        </div>
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
        <NavSection title="Operations" items={OPERATIONS_NAV} />
        <NavSection title="Enterprise Intelligence" items={INTELLIGENCE_NAV} />
      </nav>

      <div className="border-t border-nexora-border p-4">
        <div className="rounded-lg bg-nexora-elevated/80 p-3">
          <div className="flex items-center gap-2 text-xs font-medium text-nexora-text">
            <span className="h-2 w-2 rounded-full bg-nexora-emerald" />
            <span>Autonomous Engine Online</span>
          </div>
          <p className="mt-1 font-mono text-[11px] text-nexora-muted">
            12-Node LangGraph · HITL Active
          </p>
        </div>
      </div>
    </aside>
  );
}

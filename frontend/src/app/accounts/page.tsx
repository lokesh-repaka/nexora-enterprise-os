"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Building2,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  Search,
} from "lucide-react";
import { apiClient, NexoraApiError, type AccountSummary } from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthContext";
import { IcpTierBadge } from "@/components/ui/StatusBadge";

const TIER_FILTERS = [
  { label: "All Tiers", value: "" },
  { label: "Tier 1 Enterprise", value: "TIER_1_ENTERPRISE" },
  { label: "Tier 2 Mid-Market", value: "TIER_2_MIDMARKET" },
  { label: "Tier 3 Self-Serve", value: "TIER_3_SELFSERVE" },
];

export default function AccountsPage() {
  const { isAuthenticated, isLoading: authLoading } = useAuth();
  const [accounts, setAccounts] = useState<AccountSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [tier, setTier] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAccounts = useCallback(async () => {
    if (!isAuthenticated) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.accounts.list({
        page,
        size: 12,
        tier: tier || undefined,
        search: search.trim() || undefined,
      });
      setAccounts(res.items);
      setTotal(res.total);
      setPages(res.pages);
    } catch (err) {
      setError(
        err instanceof NexoraApiError
          ? err.detail
          : "Failed to load enterprise accounts."
      );
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, page, tier, search]);

  useEffect(() => {
    void loadAccounts();
  }, [loadAccounts]);

  if (!authLoading && !isAuthenticated) {
    return (
      <div className="occ-panel mx-auto max-w-xl p-8 text-center">
        <Building2 className="mx-auto h-8 w-8 text-nexora-accent" />
        <h2 className="mt-3 text-lg font-semibold text-nexora-text">
          Sign in to Browse Enterprise Accounts
        </h2>
        <p className="mt-1 text-sm text-nexora-muted">
          Account dossiers require an authenticated OCC session.
        </p>
        <Link
          href="/login"
          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-nexora-accent px-4 py-2 text-sm font-semibold text-slate-950"
        >
          <span>Sign In</span>
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="occ-panel flex flex-wrap items-center justify-between gap-4 p-4">
        <div className="relative min-w-[260px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-nexora-muted" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search by account name or corporate domain..."
            className="w-full rounded-lg border border-nexora-border bg-nexora-elevated py-2 pl-9 pr-3 text-sm text-nexora-text outline-none focus:border-nexora-accent"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {TIER_FILTERS.map((opt) => (
            <button
              key={opt.value || "ALL"}
              type="button"
              onClick={() => {
                setPage(1);
                setTier(opt.value);
              }}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                tier === opt.value
                  ? "border-nexora-accent bg-nexora-accent/15 text-nexora-accent"
                  : "border-nexora-border bg-nexora-elevated text-nexora-muted hover:text-nexora-text"
              }`}
            >
              {opt.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => void loadAccounts()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-1.5 text-xs font-medium text-nexora-text hover:border-nexora-accent/50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error ? (
        <div className="flex items-center gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-3 text-xs text-nexora-rose">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <div className="occ-panel overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-nexora-border bg-nexora-elevated/60 text-xs uppercase tracking-wider text-nexora-muted">
                <th className="px-4 py-3 font-semibold">Account</th>
                <th className="px-4 py-3 font-semibold">Domain</th>
                <th className="px-4 py-3 font-semibold">Industry</th>
                <th className="px-4 py-3 font-semibold">Seats</th>
                <th className="px-4 py-3 font-semibold">ICP Tier</th>
                <th className="px-4 py-3 font-semibold text-right">Dossier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexora-border">
              {loading && accounts.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-nexora-muted">
                    Loading enterprise accounts...
                  </td>
                </tr>
              ) : accounts.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-nexora-muted">
                    No accounts match your current filter.
                  </td>
                </tr>
              ) : (
                accounts.map((acc) => (
                  <tr
                    key={acc.id}
                    className="transition hover:bg-nexora-elevated/40"
                  >
                    <td className="px-4 py-3 font-medium text-nexora-text">
                      {acc.name}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-nexora-muted">
                      {acc.domain}
                    </td>
                    <td className="px-4 py-3 text-xs text-nexora-muted">
                      {acc.industry ?? "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-nexora-text">
                      {acc.employee_count ?? "—"}
                    </td>
                    <td className="px-4 py-3">
                      <IcpTierBadge tier={acc.tier} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        href={`/accounts/${acc.id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-nexora-accent hover:underline"
                      >
                        <span>View Dossier</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-nexora-border px-4 py-3 text-xs text-nexora-muted">
          <span>
            Showing {accounts.length} of {total} accounts (Page {page} of {pages})
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded border border-nexora-border px-2.5 py-1 text-nexora-text disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              <span>Prev</span>
            </button>
            <button
              type="button"
              disabled={page >= pages}
              onClick={() => setPage((p) => Math.min(pages, p + 1))}
              className="inline-flex items-center gap-1 rounded border border-nexora-border px-2.5 py-1 text-nexora-text disabled:opacity-40"
            >
              <span>Next</span>
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

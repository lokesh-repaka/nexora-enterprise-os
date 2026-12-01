"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Building2,
  Globe,
  Mail,
  Phone,
  Star,
  Users,
} from "lucide-react";
import {
  apiClient,
  NexoraApiError,
  type AccountDetail,
  type ContactRecord,
} from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthContext";
import { IcpTierBadge } from "@/components/ui/StatusBadge";

export default function AccountDossierPage() {
  const params = useParams<{ id: string }>();
  const accountId = params?.id;
  const { isAuthenticated } = useAuth();
  const [account, setAccount] = useState<AccountDetail | null>(null);
  const [contacts, setContacts] = useState<ContactRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated || !accountId) {
      setLoading(false);
      return;
    }

    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [detail, contactList] = await Promise.all([
          apiClient.accounts.get(accountId),
          apiClient.accounts.listContacts(accountId),
        ]);
        if (!cancelled) {
          setAccount(detail);
          setContacts(contactList.length > 0 ? contactList : detail.contacts ?? []);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof NexoraApiError
              ? err.detail
              : "Failed to load account dossier."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [accountId, isAuthenticated]);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <Link
        href="/accounts"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-nexora-muted hover:text-nexora-accent"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        <span>Back to Accounts</span>
      </Link>

      {error ? (
        <div className="flex items-center gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-4 text-sm text-nexora-rose">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      {loading ? (
        <div className="occ-panel p-8 text-center text-sm text-nexora-muted">
          Loading account dossier...
        </div>
      ) : account ? (
        <>
          <section className="occ-panel p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-nexora-elevated text-nexora-accent">
                  <Building2 className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-xl font-bold text-nexora-text">
                    {account.name}
                  </h2>
                  <p className="mt-0.5 flex items-center gap-1.5 font-mono text-xs text-nexora-muted">
                    <Globe className="h-3.5 w-3.5" />
                    <span>{account.domain}</span>
                  </p>
                </div>
              </div>
              <IcpTierBadge tier={account.tier} />
            </div>

            <div className="mt-6 grid gap-4 sm:grid-cols-3">
              <div className="rounded-lg border border-nexora-border bg-nexora-elevated/50 p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-nexora-muted">
                  Industry
                </p>
                <p className="mt-1 text-sm font-semibold text-nexora-text">
                  {account.industry ?? "Unspecified"}
                </p>
              </div>
              <div className="rounded-lg border border-nexora-border bg-nexora-elevated/50 p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-nexora-muted">
                  Headcount
                </p>
                <p className="mt-1 font-mono text-sm font-semibold text-nexora-text">
                  {account.employee_count
                    ? `${account.employee_count.toLocaleString()} employees`
                    : "—"}
                </p>
              </div>
              <div className="rounded-lg border border-nexora-border bg-nexora-elevated/50 p-3.5">
                <p className="text-[11px] uppercase tracking-wider text-nexora-muted">
                  Annual Revenue
                </p>
                <p className="mt-1 font-mono text-sm font-semibold text-nexora-emerald">
                  {account.annual_revenue ? `$${account.annual_revenue}` : "—"}
                </p>
              </div>
            </div>
          </section>

          <section className="occ-panel overflow-hidden">
            <div className="flex items-center justify-between border-b border-nexora-border px-6 py-4">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-nexora-accent" />
                <h3 className="text-sm font-semibold text-nexora-text">
                  Stakeholder & Contact Dossier ({contacts.length})
                </h3>
              </div>
            </div>

            <div className="divide-y divide-nexora-border">
              {contacts.length === 0 ? (
                <p className="px-6 py-8 text-center text-sm text-nexora-muted">
                  No contacts associated with this account yet.
                </p>
              ) : (
                contacts.map((contact) => (
                  <div
                    key={contact.id}
                    className="flex flex-wrap items-center justify-between gap-4 px-6 py-4"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="text-sm font-semibold text-nexora-text">
                          {contact.full_name ?? contact.email}
                        </p>
                        {contact.is_primary ? (
                          <span className="occ-badge border-nexora-amber/40 bg-nexora-amber/15 text-[10px] text-nexora-amber">
                            <Star className="h-3 w-3" />
                            <span>Primary</span>
                          </span>
                        ) : null}
                      </div>
                      <p className="mt-0.5 text-xs text-nexora-muted">
                        {contact.title ?? "Stakeholder"}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-4 font-mono text-xs text-nexora-muted">
                      <span className="inline-flex items-center gap-1.5">
                        <Mail className="h-3.5 w-3.5 text-nexora-accent" />
                        <span>{contact.email}</span>
                      </span>
                      {contact.phone ? (
                        <span className="inline-flex items-center gap-1.5">
                          <Phone className="h-3.5 w-3.5 text-nexora-emerald" />
                          <span>{contact.phone}</span>
                        </span>
                      ) : null}
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}

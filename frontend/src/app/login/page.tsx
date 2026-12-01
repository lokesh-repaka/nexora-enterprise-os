"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ShieldCheck, Sparkles } from "lucide-react";
import { NexoraApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth/AuthContext";

const DEMO_PERSONAS = [
  { label: "Admin", email: "admin@techopscorp.com", note: "Full access + Knowledge" },
  { label: "Operator", email: "operator@techopscorp.com", note: "HITL Approvals" },
  { label: "SDR", email: "sdr@techopscorp.com", note: "Sales (No HITL Approve)" },
  { label: "Viewer", email: "viewer@techopscorp.com", note: "Read-Only" },
];

export default function LoginPage() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState("operator@techopscorp.com");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      router.push("/");
    } catch (err) {
      if (err instanceof NexoraApiError) {
        setError(err.detail);
      } else {
        setError("Unable to reach authentication service. Verify backend is running on :8000.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-nexora-bg px-4 py-12">
      <div className="occ-panel w-full max-w-md p-8">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gradient-to-br from-nexora-accent to-nexora-indigo text-slate-950">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-wider text-nexora-text">
              NEXORA OCC
            </h1>
            <p className="text-xs text-nexora-muted">
              TechOps Corp Operations Control Center
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="email"
              className="block text-xs font-medium text-nexora-muted"
            >
              Work Email
            </label>
            <input
              id="email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="operator@techopscorp.com"
              className="mt-1.5 w-full rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-2 text-sm text-nexora-text outline-none focus:border-nexora-accent"
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="block text-xs font-medium text-nexora-muted"
            >
              Password
            </label>
            <input
              id="password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter demo password"
              className="mt-1.5 w-full rounded-lg border border-nexora-border bg-nexora-elevated px-3 py-2 text-sm text-nexora-text outline-none focus:border-nexora-accent"
            />
          </div>

          {error ? (
            <div className="flex items-start gap-2 rounded-lg border border-nexora-rose/40 bg-nexora-rose/10 p-3 text-xs text-nexora-rose">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          ) : null}

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-nexora-accent px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-300 disabled:opacity-60"
          >
            <ShieldCheck className="h-4 w-4" />
            <span>{submitting ? "Signing in..." : "Sign In to OCC"}</span>
          </button>
        </form>

        <div className="mt-6 border-t border-nexora-border pt-5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-nexora-muted">
            Demo RBAC Personas (Quick Fill Email)
          </p>
          <div className="mt-2.5 grid grid-cols-2 gap-2">
            {DEMO_PERSONAS.map((persona) => (
              <button
                key={persona.email}
                type="button"
                onClick={() => setEmail(persona.email)}
                className="rounded-lg border border-nexora-border bg-nexora-elevated/60 p-2 text-left transition hover:border-nexora-accent/50"
              >
                <p className="text-xs font-semibold text-nexora-text">
                  {persona.label}
                </p>
                <p className="truncate font-mono text-[10px] text-nexora-muted">
                  {persona.note}
                </p>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

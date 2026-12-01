export default function AccountsPage() {
  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div className="occ-panel p-6">
        <h2 className="text-lg font-semibold text-nexora-text">
          Enterprise Accounts & Contact Dossiers
        </h2>
        <p className="mt-1 text-sm text-nexora-muted">
          Connected to <code className="font-mono text-nexora-accent">GET /api/v1/accounts</code>{" "}
          with ICP tier filtering and contact dossiers (wired in P12-4).
        </p>
      </div>
    </div>
  );
}

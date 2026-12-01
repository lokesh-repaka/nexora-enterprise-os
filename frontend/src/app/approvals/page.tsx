export default function ApprovalsPage() {
  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div className="occ-panel p-6">
        <h2 className="text-lg font-semibold text-nexora-text">
          HITL Governance Approval Queue
        </h2>
        <p className="mt-1 text-sm text-nexora-muted">
          RBAC-gated to <code className="font-mono text-nexora-amber">operator</code> and{" "}
          <code className="font-mono text-nexora-amber">admin</code> roles.
          Split-pane inquiry dossier and editable draft review UI is wired in
          P13-3.
        </p>
      </div>
    </div>
  );
}

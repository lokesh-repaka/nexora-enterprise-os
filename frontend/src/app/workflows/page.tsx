export default function WorkflowsPage() {
  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <div className="occ-panel p-6">
        <h2 className="text-lg font-semibold text-nexora-text">
          Workflow Execution Sessions
        </h2>
        <p className="mt-1 text-sm text-nexora-muted">
          Connected to <code className="font-mono text-nexora-accent">GET /api/v1/workflows</code>{" "}
          and real-time SSE streams. Session table and live trace views are
          wired in P12-4 and Phase 13.
        </p>
      </div>
    </div>
  );
}

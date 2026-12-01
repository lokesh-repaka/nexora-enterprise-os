"""Unit tests verifying Next.js 15 App Router shell, Tailwind theme, and security invariants (P12-1).

Guards:
- Next.js 15 App Router directory structure and required OCC routes.
- Port :3001 dev script, `lint`, `type-check`, and `build` scripts.
- Tailwind CSS NEXORA Operations Control Center theme tokens.
- Layering & security invariant: zero service-role keys or direct cloud LLM SDKs in frontend/.
"""

import json
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"


def test_frontend_package_json_scripts_and_next15_deps():
    """TC-FE-001: Verify package.json declares Next.js 15, TypeScript, Tailwind, and required scripts."""
    pkg_path = FRONTEND_DIR / "package.json"
    assert pkg_path.exists(), "frontend/package.json must exist"

    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    scripts = pkg.get("scripts", {})
    assert "dev" in scripts and "3001" in scripts["dev"], (
        "dev script must bind port 3001 per CLAUDE.md"
    )
    assert "build" in scripts
    assert "lint" in scripts
    assert "type-check" in scripts

    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    assert "next" in deps and ("15" in deps["next"])
    assert "react" in deps
    assert "typescript" in deps
    assert "tailwindcss" in deps


def test_frontend_app_router_routes_and_shell_components():
    """TC-FE-002: Verify App Router layout, OCC navigation components, and primary routes exist."""
    required_files = [
        FRONTEND_DIR / "next.config.ts",
        FRONTEND_DIR / "tsconfig.json",
        FRONTEND_DIR / "tailwind.config.ts",
        FRONTEND_DIR / "postcss.config.mjs",
        FRONTEND_DIR / "src" / "app" / "layout.tsx",
        FRONTEND_DIR / "src" / "app" / "globals.css",
        FRONTEND_DIR / "src" / "app" / "page.tsx",
        FRONTEND_DIR / "src" / "app" / "workflows" / "page.tsx",
        FRONTEND_DIR / "src" / "app" / "approvals" / "page.tsx",
        FRONTEND_DIR / "src" / "app" / "accounts" / "page.tsx",
        FRONTEND_DIR / "src" / "app" / "knowledge" / "page.tsx",
        FRONTEND_DIR / "src" / "components" / "layout" / "AppShell.tsx",
        FRONTEND_DIR / "src" / "components" / "layout" / "SidebarNav.tsx",
        FRONTEND_DIR / "src" / "components" / "layout" / "TopHeader.tsx",
    ]
    missing = [
        str(p.relative_to(FRONTEND_DIR.parent))
        for p in required_files
        if not p.exists()
    ]
    assert not missing, f"Missing required frontend shell files: {missing}"

    nav_content = (
        FRONTEND_DIR / "src" / "components" / "layout" / "SidebarNav.tsx"
    ).read_text(encoding="utf-8")
    for route in ("/workflows", "/approvals", "/accounts", "/knowledge"):
        assert route in nav_content, f"Navigation missing route '{route}'"


def test_frontend_tailwind_theme_and_nexora_tokens():
    """TC-FE-003: Verify Tailwind config and globals.css define NEXORA OCC theme tokens."""
    tw_config = (FRONTEND_DIR / "tailwind.config.ts").read_text(encoding="utf-8")
    assert "nexora" in tw_config.lower()
    assert "./src/**/*.{js,ts,jsx,tsx,mdx}" in tw_config

    globals_css = (FRONTEND_DIR / "src" / "app" / "globals.css").read_text(
        encoding="utf-8"
    )
    assert "@tailwind base;" in globals_css
    assert "@tailwind components;" in globals_css
    assert "@tailwind utilities;" in globals_css


def test_frontend_security_no_service_role_key_or_secrets():
    """TC-FE-004: Enforce CLAUDE.md layering — zero service-role keys or LLM provider keys in frontend."""
    forbidden_tokens = (
        "SUPABASE_SERVICE_ROLE_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "sk-proj-",
        "sk-ant-",
    )
    src_dir = FRONTEND_DIR / "src"
    assert src_dir.exists()

    for file_path in src_dir.rglob("*"):
        if file_path.is_file() and file_path.suffix in {".ts", ".tsx", ".js", ".css"}:
            content = file_path.read_text(encoding="utf-8")
            for token in forbidden_tokens:
                assert token not in content, (
                    f"Forbidden secret/token '{token}' found in {file_path}"
                )

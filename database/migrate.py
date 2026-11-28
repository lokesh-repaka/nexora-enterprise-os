"""Database migration CLI runner for TechOps Corp platform."""

import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config


def get_alembic_config() -> Config:
    """Load alembic.ini configuration."""
    root_dir = Path(__file__).resolve().parent.parent
    ini_path = root_dir / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("script_location", str(root_dir / "database" / "migrations"))
    return cfg


def run_upgrade(revision: str = "head") -> None:
    """Run migrations up to the target revision."""
    cfg = get_alembic_config()
    command.upgrade(cfg, revision)


def run_downgrade(revision: str = "-1") -> None:
    """Roll back migrations to the target revision."""
    cfg = get_alembic_config()
    command.downgrade(cfg, revision)


def run_check() -> None:
    """Check current revision against head."""
    cfg = get_alembic_config()
    command.current(cfg)


def main() -> None:
    """Parse CLI arguments and run database migration commands."""
    parser = argparse.ArgumentParser(description="Database migration manager")
    subparsers = parser.add_subparsers(dest="action", required=True)

    up_parser = subparsers.add_parser("up", help="Upgrade database to revision")
    up_parser.add_argument(
        "--revision", default="head", help="Target revision (default: head)"
    )

    down_parser = subparsers.add_parser("down", help="Downgrade database")
    down_parser.add_argument(
        "--revision", default="-1", help="Target revision (default: -1)"
    )

    subparsers.add_parser("check", help="Show current migration status")

    args = parser.parse_args()

    if args.action == "up":
        run_upgrade(args.revision)
    elif args.action == "down":
        run_downgrade(args.revision)
    elif args.action == "check":
        run_check()


if __name__ == "__main__":
    main()

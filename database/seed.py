"""Sample data seed script for TechOps Corp platform.

Loads:
- sample_data/accounts.json (20 accounts)
- sample_data/contacts.json (40 contacts)
- sample_data/org_facts.json (corporate facts)

Ensures idempotent seeding without duplicate record insertion.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.db import get_engine, init_db
from backend.app.core.logging import get_logger
from backend.app.models.account import Account, Contact
from backend.app.repositories.account import AccountRepository, ContactRepository

logger = get_logger(__name__)
REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DATA_DIR = REPO_ROOT / "sample_data"


def load_sample_data() -> tuple[
    list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]
]:
    """Load accounts, contacts, and org_facts from sample_data/ JSON files."""
    accounts_file = SAMPLE_DATA_DIR / "accounts.json"
    contacts_file = SAMPLE_DATA_DIR / "contacts.json"
    org_facts_file = SAMPLE_DATA_DIR / "org_facts.json"

    if not accounts_file.exists():
        raise FileNotFoundError(f"Missing sample data file: {accounts_file}")
    if not contacts_file.exists():
        raise FileNotFoundError(f"Missing sample data file: {contacts_file}")
    if not org_facts_file.exists():
        raise FileNotFoundError(f"Missing sample data file: {org_facts_file}")

    accounts_data: list[dict[str, Any]] = json.loads(
        accounts_file.read_text(encoding="utf-8")
    )
    contacts_data: list[dict[str, Any]] = json.loads(
        contacts_file.read_text(encoding="utf-8")
    )
    org_facts_data: dict[str, Any] = json.loads(
        org_facts_file.read_text(encoding="utf-8")
    )

    return accounts_data, contacts_data, org_facts_data


async def seed_database(session: AsyncSession) -> dict[str, int]:
    """Seed accounts and contacts into database idempotently."""
    account_repo = AccountRepository(session)
    contact_repo = ContactRepository(session)

    accounts_data, contacts_data, _ = load_sample_data()

    accounts_created = 0
    contacts_created = 0

    # Domain -> Account mapping for linking contacts
    domain_to_account: dict[str, Account] = {}

    # 1. Seed Accounts
    for acc_dict in accounts_data:
        domain = acc_dict["domain"].strip().lower()
        existing = await account_repo.get_by_domain(domain)
        if existing is None:
            account = Account(
                domain=domain,
                company_name=acc_dict["company_name"],
                industry=acc_dict.get("industry"),
                headcount_range=acc_dict.get("headcount_range"),
                headquarters=acc_dict.get("headquarters"),
                tier=acc_dict.get("tier", "TIER_3_SELFSERVE"),
                assigned_ae_id=acc_dict.get("assigned_ae_id"),
                account_dossier=acc_dict.get("account_dossier", {}),
            )
            created = await account_repo.create(account)
            domain_to_account[domain] = created
            accounts_created += 1
            logger.info("Seeded account: %s", domain)
        else:
            domain_to_account[domain] = existing

    # 2. Seed Contacts
    for con_dict in contacts_data:
        email = con_dict["email"].strip().lower()
        domain = con_dict["account_domain"].strip().lower()
        parent_account = domain_to_account.get(domain)

        if parent_account is None:
            parent_account = await account_repo.get_by_domain(domain)
            if parent_account is not None:
                domain_to_account[domain] = parent_account

        account_id = parent_account.id if parent_account else None

        existing_contact = await contact_repo.get_by_email(email)
        if existing_contact is None:
            contact = Contact(
                account_id=account_id,
                email=email,
                name=con_dict["name"],
                role=con_dict.get("role"),
                phone=con_dict.get("phone"),
                is_primary=con_dict.get("is_primary", False),
            )
            await contact_repo.create(contact)
            contacts_created += 1
            logger.info("Seeded contact: %s", email)

    total_accounts = await account_repo.count()
    total_contacts = await contact_repo.count()

    return {
        "accounts_created": accounts_created,
        "contacts_created": contacts_created,
        "total_accounts": total_accounts,
        "total_contacts": total_contacts,
    }


async def main() -> None:
    """CLI runner to initialize and seed database."""
    engine = get_engine()
    await init_db(engine)

    from sqlalchemy.ext.asyncio import async_sessionmaker

    sessionmaker = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with sessionmaker() as session:
        result = await seed_database(session)
        print(f"Seeding completed successfully: {result}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

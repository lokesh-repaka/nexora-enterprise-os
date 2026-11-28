"""Unit tests for sample data bootstrap and database seeding (P2-4, F5).

Tests cover:
1. Exact count verification for sample_data/ JSON files (20 accounts, 40 contacts, org_facts).
2. Database seeding execution into SQLite and relationship verification.
3. Idempotent seeding execution (zero duplicate accounts or contacts on re-seed).
4. Verification of net-new isolation for canonical scenario prospect ('techcorp.com').
"""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.repositories.account import AccountRepository, ContactRepository
from database.seed import load_sample_data, seed_database


def test_load_sample_data_integrity():
    """Verify sample data files exist and have correct schema and counts."""
    accounts, contacts, org_facts = load_sample_data()

    # Exact count requirements
    assert len(accounts) == 20, f"Expected 20 accounts, found {len(accounts)}"
    assert len(contacts) == 40, f"Expected 40 contacts, found {len(contacts)}"

    # Org facts structure
    assert org_facts["company"]["name"] == "TechOps Corp"
    assert "products" in org_facts
    assert "compliance_and_security" in org_facts
    assert "pricing_and_commercials" in org_facts

    # Account integrity
    account_domains = {a["domain"] for a in accounts}
    assert len(account_domains) == 20, "Account domains must all be unique"

    # Contact integrity: each contact domain must match an account
    contact_emails = {c["email"] for c in contacts}
    assert len(contact_emails) == 40, "Contact emails must all be unique"
    for contact in contacts:
        assert contact["account_domain"] in account_domains, (
            f"Contact {contact['email']} has orphan domain {contact['account_domain']}"
        )


def test_canonical_prospect_isolation():
    """Ensure canonical scenario prospect 'techcorp.com' is net-new in CRM."""
    accounts, contacts, _ = load_sample_data()
    account_domains = {a["domain"] for a in accounts}
    contact_domains = {c["account_domain"] for c in contacts}

    assert "techcorp.com" not in account_domains, (
        "Canonical prospect 'techcorp.com' must not exist in seed CRM accounts"
    )
    assert "techcorp.com" not in contact_domains, (
        "Canonical prospect 'techcorp.com' must not exist in seed CRM contacts"
    )


@pytest.mark.asyncio
async def test_seed_database_lifecycle_and_idempotency(sqlite_session: AsyncSession):
    """Verify seed_database inserts 20 accounts, 40 contacts, and is idempotent."""
    account_repo = AccountRepository(sqlite_session)
    contact_repo = ContactRepository(sqlite_session)

    # Initial seed
    res1 = await seed_database(sqlite_session)
    assert res1["accounts_created"] == 20
    assert res1["contacts_created"] == 40
    assert res1["total_accounts"] == 20
    assert res1["total_contacts"] == 40

    # Verify counts in repository
    assert await account_repo.count() == 20
    assert await contact_repo.count() == 40

    # Verify relationship for a sample account
    acme = await account_repo.get_by_domain("acme-corp.com")
    assert acme is not None
    assert acme.company_name == "Acme Corporation"
    assert acme.tier == "TIER_1_ENTERPRISE"

    acme_contacts = await contact_repo.list_by_account(acme.id)
    assert len(acme_contacts) == 2
    primary = await contact_repo.get_primary_for_account(acme.id)
    assert primary is not None
    assert primary.email == "dmiller@acme-corp.com"

    # Secondary seed (Idempotency check)
    res2 = await seed_database(sqlite_session)
    assert res2["accounts_created"] == 0
    assert res2["contacts_created"] == 0
    assert res2["total_accounts"] == 20
    assert res2["total_contacts"] == 40

    # Ensure no duplicates created in database
    assert await account_repo.count() == 20
    assert await contact_repo.count() == 40

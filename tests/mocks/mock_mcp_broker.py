"""Mock adapters for external enterprise tools and MCP broker (N1, N3)."""

from typing import Any


class MockSalesforceAdapter:
    """Mock Salesforce CRM adapter providing simulated contact/account data."""

    def __init__(self) -> None:
        self.leads: list[dict[str, Any]] = []

    def query_contact(self, email: str) -> dict[str, Any]:
        """Query contact by email or return mock net-new lead."""
        return {
            "id": "contact_mock_001",
            "email": email,
            "first_name": "Valued",
            "last_name": "Prospect",
            "account_id": "acc_mock_800",
            "company": "Enterprise Tech Corp",
            "is_existing": False,
        }

    def create_lead(self, data: dict[str, Any]) -> dict[str, Any]:
        """Simulate creating a net-new lead."""
        lead_record = {
            **data,
            "id": f"lead_{len(self.leads) + 1}",
            "status": "Open - Not Contacted",
        }
        self.leads.append(lead_record)
        return lead_record


class MockCalendarAdapter:
    """Mock Google Calendar adapter for free/busy checking and event creation."""

    def get_available_slots(self, timezone: str = "America/New_York") -> list[str]:
        """Return simulated available meeting slots."""
        return [
            "2026-12-01T14:00:00Z",
            "2026-12-01T16:00:00Z",
            "2026-12-02T10:00:00Z",
            "2026-12-02T15:00:00Z",
        ]

    def create_event(
        self,
        title: str,
        start_time: str,
        attendees: list[str],
        description: str = "",
    ) -> dict[str, Any]:
        """Simulate calendar booking with video conference link."""
        return {
            "id": "event_mock_12345",
            "title": title,
            "start_time": start_time,
            "attendees": attendees,
            "meet_link": "https://meet.google.com/mock-meet-link",
            "status": "confirmed",
        }


class MockTavilyAdapter:
    """Mock Tavily search adapter for firmographic research."""

    def search_firmographics(self, domain: str) -> dict[str, Any]:
        """Return firmographic dossier for enterprise prospect."""
        return {
            "domain": domain,
            "company_name": domain.split(".")[0].capitalize(),
            "employee_count": 800,
            "industry": "Enterprise Software",
            "headquarters": "San Francisco, CA",
            "estimated_annual_revenue": "$120M",
            "technologies": ["Okta", "Salesforce", "AWS", "Kubernetes"],
        }


class MockEmailAdapter:
    """Mock Email Gateway adapter for simulated message dispatch."""

    def __init__(self) -> None:
        self.outbox: list[dict[str, Any]] = []

    def send_email(self, to: str, subject: str, body: str) -> dict[str, Any]:
        """Simulate email transmission."""
        msg = {
            "id": f"msg_mock_{len(self.outbox) + 1}",
            "to": to,
            "subject": subject,
            "body": body,
            "status": "sent",
        }
        self.outbox.append(msg)
        return msg


def get_mock_mcp_broker() -> dict[str, Any]:
    """Factory returning mock adapters for all external enterprise integrations."""
    return {
        "salesforce": MockSalesforceAdapter(),
        "calendar": MockCalendarAdapter(),
        "tavily": MockTavilyAdapter(),
        "email": MockEmailAdapter(),
    }

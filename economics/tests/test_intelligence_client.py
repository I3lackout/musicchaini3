import json
import unittest
from unittest.mock import patch

from musicchain.economics import intelligence_client


class IntelligenceClientTests(unittest.TestCase):
    def setUp(self):
        self.token = "test-token-" + "x" * 32
        self.preview = {
            "evaluation_type": "read_only_synthetic_snapshot",
            "financial_write_access": False,
            "transaction_executed": False,
        }
        self.transport = self.enterContext(
            patch.object(intelligence_client, "HTTPConnection", autospec=True)
        )
        self.connection = self.transport.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.headers.get_content_type.return_value = "application/json"
        self.response.read.return_value = json.dumps(self.preview).encode()

    def test_fetches_authenticated_preview(self):
        result = intelligence_client.fetch_synthetic_preview(8765, self.token)

        self.assertEqual(result, self.preview)
        self.transport.assert_called_once_with("127.0.0.1", 8765, timeout=5)
        self.connection.request.assert_called_once_with(
            "GET",
            "/api/v1/integration/economics/synthetic-preview",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
            },
        )
        self.connection.close.assert_called_once_with()

    def test_rejects_unauthorized_token(self):
        self.response.status = 401

        with self.assertRaisesRegex(
            intelligence_client.EconomicsIntelligenceError, "rejected the integration token"
        ):
            intelligence_client.fetch_synthetic_preview(8765, self.token)

        self.response.read.assert_not_called()
        self.connection.close.assert_called_once_with()

    def test_reports_stopped_lab(self):
        self.connection.request.side_effect = ConnectionRefusedError

        with self.assertRaisesRegex(
            intelligence_client.EconomicsIntelligenceError, "Could not read the local lab response"
        ):
            intelligence_client.fetch_synthetic_preview(8765, self.token)

        self.connection.getresponse.assert_not_called()
        self.connection.close.assert_called_once_with()

    def test_sends_no_member_data_and_opens_no_database_connection(self):
        with patch(
            "sqlalchemy.engine.Engine.raw_connection",
            side_effect=AssertionError("Unexpected platform database access"),
        ) as database:
            intelligence_client.fetch_synthetic_preview(8765, self.token)

        database.assert_not_called()
        self.connection.request.assert_called_once()
        request = self.connection.request.call_args
        self.assertEqual(
            request.args, ("GET", "/api/v1/integration/economics/synthetic-preview")
        )
        self.assertEqual(set(request.kwargs), {"headers"})
        self.assertEqual(set(request.kwargs["headers"]), {"Authorization", "Accept"})

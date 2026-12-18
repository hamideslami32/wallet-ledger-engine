"""End-to-end tests through the HTTP API."""
import json

from django.test import TestCase


class TestApi(TestCase):
    def post(self, url, data=None, actor="tester"):
        return self.client.post(
            url,
            data=json.dumps(data or {}),
            content_type="application/json",
            HTTP_X_ACTOR=actor,
        )

    def new_wallet(self, owner):
        res = self.post("/wallets/", {"owner": owner})
        self.assertEqual(res.status_code, 201)
        return res.json()["id"]

    def test_full_flow_charge_transfer_undo_statement(self):
        alice, bob = self.new_wallet("alice"), self.new_wallet("bob")

        res = self.post(f"/wallets/{alice}/charge/", {"amount": "100.00"})
        self.assertEqual(res.status_code, 201)

        res = self.post("/transfers/", {"source": alice, "target": bob, "amount": "40.00"})
        self.assertEqual(res.status_code, 201)
        tx = res.json()["id"]
        self.assertEqual(self.client.get(f"/wallets/{bob}/").json()["balance"], "40.00")

        res = self.post(f"/transactions/{tx}/undo/", actor="admin")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "REVERSED")
        self.assertEqual(self.client.get(f"/wallets/{alice}/").json()["balance"], "100.00")
        self.assertEqual(self.client.get(f"/wallets/{bob}/").json()["balance"], "0.00")

        st = self.client.get(f"/wallets/{alice}/statement/").json()
        self.assertEqual([l["balance_after"] for l in st["lines"]], ["100.00", "60.00", "100.00"])

        detail = self.client.get(f"/transactions/{tx}/").json()
        self.assertEqual(len(detail["entries"]), 4)

        events = self.client.get(f"/audit/?transaction={tx}").json()["events"]
        self.assertEqual(
            [(e["action"], e["actor"]) for e in events],
            [("COMMAND_EXECUTED", "tester"), ("TRANSACTION_REVERSED", "admin")],
        )

    def test_error_statuses(self):
        alice, bob = self.new_wallet("alice"), self.new_wallet("bob")
        self.assertEqual(self.post(f"/wallets/{alice}/charge/", {"amount": "-1"}).status_code, 400)
        self.assertEqual(self.post(f"/wallets/{alice}/charge/", {}).status_code, 400)
        self.assertEqual(
            self.post("/transfers/", {"source": alice, "target": alice, "amount": "1"}).status_code,
            400,
        )
        missing = "00000000-0000-0000-0000-000000000000"
        self.assertEqual(self.client.get(f"/wallets/{missing}/").status_code, 404)
        self.assertEqual(self.post(f"/transactions/{missing}/undo/").status_code, 404)

        res = self.post("/transfers/", {"source": alice, "target": bob, "amount": "5"})
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"], "insufficient_funds")

        self.post(f"/wallets/{alice}/charge/", {"amount": "10"})
        tx = self.post("/transfers/", {"source": alice, "target": bob, "amount": "5"}).json()["id"]
        self.assertEqual(self.post(f"/transactions/{tx}/undo/").status_code, 200)
        res = self.post(f"/transactions/{tx}/undo/")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"], "transaction_already_reversed")

    def test_invalid_json_is_400(self):
        res = self.client.post("/wallets/", data="{not json", content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"], "invalid_payload")

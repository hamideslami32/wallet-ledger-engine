"""End-to-end tests through the web pages (forms post, then redirect back)."""
import re

from django.test import TestCase


class TestWebUi(TestCase):
    def open_wallet(self, owner):
        res = self.client.post("/app/wallets/", {"owner": owner})
        self.assertEqual(res.status_code, 302)
        return re.search(r"wallet=([0-9a-f-]{36})", res["Location"]).group(1)

    def test_pages_load(self):
        for url in ["/", "/app/register/", "/app/panel/", "/app/manage/", "/app/audit/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_charge_transfer_undo_through_forms(self):
        alice, bob = self.open_wallet("alice"), self.open_wallet("bob")

        res = self.client.post("/app/charge/", {"wallet": alice, "amount": "1,000,000"})
        self.assertIn("ok=charged", res["Location"])
        res = self.client.post(
            "/app/transfer/", {"source": alice, "target": bob, "amount": "۴۰۰,۰۰۰"}
        )
        self.assertIn("ok=transferred", res["Location"])
        self.assertContains(self.client.get(f"/app/panel/?wallet={alice}"), "600,000 ریال")

        manage = self.client.get("/app/manage/").content.decode()
        newest = re.search(r"/app/transactions/([0-9a-f-]{36})/undo/", manage).group(1)
        res = self.client.post(f"/app/transactions/{newest}/undo/")
        self.assertIn("ok=undone", res["Location"])
        self.assertContains(self.client.get(f"/app/panel/?wallet={alice}"), "1,000,000 ریال")

        res = self.client.post(f"/app/transactions/{newest}/undo/")
        self.assertIn("error=transaction_already_reversed", res["Location"])
        self.assertEqual(self.client.get(f"/app/transactions/{newest}/").status_code, 200)
        self.assertEqual(self.client.get(f"/app/wallets/{alice}/statement/").status_code, 200)

    def test_rejected_requests_show_a_message(self):
        alice, bob = self.open_wallet("alice"), self.open_wallet("bob")
        res = self.client.post("/app/transfer/", {"source": alice, "target": bob, "amount": "5"})
        self.assertIn("error=insufficient_funds", res["Location"])
        self.assertContains(self.client.get(res["Location"]), "موجودی کافی نیست.")
        res = self.client.post("/app/charge/", {"wallet": alice, "amount": "-1"})
        self.assertIn("error=invalid_amount", res["Location"])
        res = self.client.post("/app/wallets/", {"owner": ""})
        self.assertIn("error=invalid_payload", res["Location"])

    def test_unknown_error_code_is_not_echoed(self):
        res = self.client.get("/app/panel/?error=Pay+to+account+X")
        self.assertNotContains(res, "Pay to account X")
        self.assertContains(res, "درخواست انجام نشد.")

    def test_transfer_hides_own_wallet_and_needs_another_account(self):
        alice = self.open_wallet("alice")
        alone = self.client.get(f"/app/panel/?wallet={alice}")
        self.assertNotContains(alone, f'<option value="{alice}">alice</option>')
        self.assertContains(alone, "برای انتقال به حساب دیگری نیاز دارید.")
        self.assertContains(alone, "یک حساب بسازید")
        self.assertContains(alone, "disabled")

        bob = self.open_wallet("bob")
        ready = self.client.get(f"/app/panel/?wallet={alice}")
        self.assertNotContains(ready, f'<option value="{alice}">alice</option>')
        self.assertContains(ready, f'<option value="{bob}">bob</option>')
        self.assertNotContains(ready, "برای انتقال به حساب دیگری نیاز دارید.")

    def test_forms_require_csrf_token(self):
        from django.test import Client

        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post("/app/wallets/", {"owner": "x"}).status_code, 403)

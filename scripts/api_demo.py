"""آزمایش دستی API روی سرور در حال اجرا (بدون هیچ وابستگی اضافه).

ابتدا در یک ترمینال:   python manage.py runserver
سپس در ترمینال دیگر:   python scripts/api_demo.py
درگاه دیگر:             python scripts/api_demo.py http://127.0.0.1:8080
"""
import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")


def call(method, path, body=None, actor=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if actor:
        request.add_header("X-Actor", actor)
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def step(title, result, *fields):
    status, body = result
    summary = ", ".join(f"{name}={body.get(name)}" for name in fields)
    print(f"{title:<42} HTTP {status}  {summary}")
    return body


def main():
    alice = step("1. create wallet: alice", call("POST", "/wallets/", {"owner": "alice"}), "id", "balance")
    bob = step("2. create wallet: bob", call("POST", "/wallets/", {"owner": "bob"}), "id", "balance")

    step(
        "3. charge alice 100.00",
        call("POST", f"/wallets/{alice['id']}/charge/", {"amount": "100.00"}, actor="alice"),
        "type", "status",
    )
    transfer = step(
        "4. transfer alice -> bob 40.00",
        call(
            "POST",
            "/transfers/",
            {"source": alice["id"], "target": bob["id"], "amount": "40.00"},
            actor="alice",
        ),
        "type", "status",
    )
    step("5. undo the transfer", call("POST", f"/transactions/{transfer['id']}/undo/", actor="admin"), "status")
    step("6. undo again (must be rejected)", call("POST", f"/transactions/{transfer['id']}/undo/", actor="admin"), "error")
    step(
        "7. transfer 500.00 (must be rejected)",
        call(
            "POST",
            "/transfers/",
            {"source": alice["id"], "target": bob["id"], "amount": "500.00"},
            actor="alice",
        ),
        "error",
    )

    status, statement = call("GET", f"/wallets/{alice['id']}/statement/")
    print(f"\nalice statement (HTTP {status}) - final balance: {statement['balance']}")
    for line in statement["lines"]:
        print(f"  {line['type']:<9} {line['kind']:<9} {line['delta']:>8}   balance={line['balance_after']}")

    status, audit = call("GET", f"/audit/?transaction={transfer['id']}")
    print(f"\naudit trail of the transfer (HTTP {status}):")
    for event in audit["events"]:
        print(f"  {event['action']:<22} by {event['actor']}")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError:
        sys.exit(f"Cannot connect to {BASE}. Start the server first: python manage.py runserver")

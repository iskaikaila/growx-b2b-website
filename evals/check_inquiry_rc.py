"""Exercise the inquiry RC against a running local demo with an isolated database."""
import argparse
import json
import os
import uuid
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def check(origin, product, token):
    def call(path, status, data=None, merchant=False):
        headers = {}
        if data is not None:
            headers.update({"Origin": origin, "Content-Type": "application/json"})
        if merchant:
            headers["Authorization"] = "Bearer " + token
        body = None if data is None else json.dumps(data).encode()
        request = Request(origin + path, data=body, headers=headers)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            if response.status != status:
                raise AssertionError(f"{path} expected {status}, got {response.status}")
            return json.load(response)

    admin_path = "/api/admin/inquiries"
    call(admin_path, 403)
    for selected in ("", product):
        reference = str(uuid.uuid4())
        payload = dict(id=reference, name="Synthetic buyer", email="buyer@example.invalid",
                       product=selected, message="Contract validation")
        for expected in (201, 200):
            receipt = call("/api/inquiries", expected, payload)
            assert receipt["id"] == reference
        call("/api/inquiries", 409, dict(payload, message="Different intent"))
        for expected_read in (0, 1):
            records = call(admin_path, 200, merchant=True)
            matching = [r for r in records if r["id"] == reference]
            assert len(matching) == 1
            row = matching[0]
            assert row["product"] == selected and row["is_read"] == expected_read
            if expected_read == 0:
                for _ in range(2):
                    assert call("/api/admin/read", 200, {"id": reference}, merchant=True)["id"] == reference
    call("/api/inquiries", 400, dict(payload, id=str(uuid.uuid4()), product=str(uuid.uuid4())))
    print("Passed general and product inquiries, retry, conflict, permissions and read state.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--product", required=True)
    args = parser.parse_args()
    origin = args.origin.rstrip("/")
    if urlsplit(origin).hostname not in {"localhost", "127.0.0.1", "::1"}:
        parser.error("Use an isolated local test instance.")
    check(origin, args.product, os.environ["GROWX_ADMIN_TOKEN"])

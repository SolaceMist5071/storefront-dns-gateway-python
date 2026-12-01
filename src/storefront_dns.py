"""Publish the DNS records a storefront needs through one gateway."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class StorefrontDomain:
    domain: str
    checkout_host: str
    checkout_target: str
    verification: str


class InfraiDnsClient:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, *, query: dict[str, str] | None = None,
                body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url += "?" + urlencode(query)
        payload = json.dumps(body).encode() if body is not None else None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Idempotency-Key": str(uuid.uuid4()),
        }
        for attempt in range(4):
            request = Request(url, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=15) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
            except URLError as error:
                raise RuntimeError(f"transport error: {error.reason}") from error
            envelope = json.loads(raw.decode())
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status == 429 and attempt < 3:
                retry_after = int(response.headers.get("Retry-After", "0")) if "response" in locals() else 0
                time.sleep(retry_after or 2 ** attempt)
                continue
            if status >= 500:
                raise RuntimeError(f"gateway response: {status}")
            return envelope
        raise RuntimeError("request retries exhausted")

    def add_domain(self, domain: str) -> dict[str, Any]:
        # Canonical request: POST /v1/dns/domain/add
        return self.request("POST", "/v1/dns/domain/add", body={"domain": domain})

    def list_records(self, zone_id: str) -> dict[str, Any]:
        return self.request("GET", "/v1/dns/record/list", query={"zone_id": zone_id})

    def upsert_record(self, zone_id: str, record_type: str, name: str, content: str,
                      *, ttl: int = 300, proxied: bool = False) -> dict[str, Any]:
        body = {"zone_id": zone_id, "record_type": record_type, "name": name,
                "content": content, "ttl": ttl, "proxied": proxied}
        return self.request("PUT", "/v1/dns/record/upsert", body=body)


def publish_storefront_dns(client: InfraiDnsClient, storefront: StorefrontDomain) -> dict[str, Any]:
    """Create the zone, then publish checkout and domain-verification records."""
    added = client.add_domain(storefront.domain)
    zone_id = added["data"]["zone_id"]
    client.upsert_record(zone_id, "CNAME", storefront.checkout_host, storefront.checkout_target)
    client.upsert_record(zone_id, "TXT", "_storefront", storefront.verification)
    records = client.list_records(zone_id)
    return {"domain": storefront.domain, "zone_id": zone_id, "records": records["data"]}


def main() -> None:
    domain = os.environ["STOREFRONT_DOMAIN"]
    result = publish_storefront_dns(
        InfraiDnsClient(),
        StorefrontDomain(domain, "checkout", "checkout.example.net", "storefront-verification=ready"),
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

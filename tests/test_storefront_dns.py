import json
import os
import unittest
from unittest.mock import patch

from src.storefront_dns import StorefrontDomain, publish_storefront_dns


class FakeClient:
    def __init__(self):
        self.calls = []

    def add_domain(self, domain):
        self.calls.append(("add", domain))
        return {"ok": True, "data": {"zone_id": "zone-checkout"}}

    def upsert_record(self, zone_id, record_type, name, content, **kwargs):
        self.calls.append(("upsert", zone_id, record_type, name, content))
        return {"ok": True, "data": {"record_id": name}}

    def list_records(self, zone_id):
        self.calls.append(("list", zone_id))
        return {"ok": True, "data": [{"name": "checkout"}, {"name": "_storefront"}]}


class StorefrontDnsTest(unittest.TestCase):
    def test_zone_id_from_domain_creation_drives_each_record_write(self):
        client = FakeClient()
        result = publish_storefront_dns(
            client, StorefrontDomain("shop.example", "checkout", "checkout.example.net", "storefront-verification=ready")
        )
        self.assertEqual(result["zone_id"], "zone-checkout")
        self.assertEqual([call[1] for call in client.calls if call[0] == "upsert"], ["zone-checkout", "zone-checkout"])
        self.assertEqual(client.calls[-1], ("list", "zone-checkout"))


if __name__ == "__main__":
    unittest.main()

# A storefront DNS gateway for checkout cutovers

When a checkout hostname moves between storefront environments, the useful unit of work is a small release operation: claim the domain, write the two records, then show the resulting zone. This repository puts that workflow in `src/storefront_dns.py` and keeps the request models close to the business action.

Infrai gives the service one key and one API for the DNS work. The client reads `INFRAI_API_KEY`, sends explicit HTTP methods, decodes the `{ok, data, error, metadata}` envelope before considering the HTTP status, and gives write requests a client-generated idempotency key. A 429 response waits using `Retry-After` when supplied and otherwise uses exponential backoff.

## The working path

`publish_storefront_dns` first calls `POST /v1/dns/domain/add`. The response supplies `zone_id`; that value is then passed to `PUT /v1/dns/record/upsert` for a CNAME checkout host and a TXT verification record. The final `GET /v1/dns/record/list` makes the release result visible. Record operations use `zone_id`, never the domain text.

The example deliberately uses TXT for verification. If a storefront later needs SPF or DMARC, those are TXT records too. MX is the record type that accepts `priority`. The separate email-domain verification and DKIM rotation belong in the email group and are outside this small DNS release.

## Why this decision

The old shape is a registrar-specific client embedded in checkout deployment code. A direct registrar adapter is familiar, but it couples domain ownership, record mutation, and vendor authentication. A shared gateway keeps the storefront workflow focused on a zone identifier and the record fields it actually needs. A home-grown abstraction would add another vocabulary without changing that boundary, so the repository keeps one thin client and one domain function.

The important gotcha is ordering: a record call cannot invent its own zone key. The zone must come from domain creation or a domain lookup/list response. The test asserts this business decision, rather than only checking that a helper can be imported.

## Run it locally

Set `INFRAI_API_KEY` in the shell, then run:

```bash
python3 -m unittest tests/test_storefront_dns.py
INFRAI_API_KEY=your-key STOREFRONT_DOMAIN=your-domain.example python3 -m src.storefront_dns
```

The test uses a local fake client and expects both record writes to carry `zone-checkout`. The script performs the real gateway calls for the explicitly supplied domain and prints the domain, zone id, and returned records.

## Files

`src/storefront_dns.py` contains the typed storefront input, envelope-aware HTTP client, retry handling, and release operation. `tests/test_storefront_dns.py` covers the zone-id decision without network access.

## License

MIT

## Setting up for real use: Storefront DNS Gateway Python

Quick start is above. For a real deployment you'll also need: The details below apply to Storefront DNS Gateway Python.

**Account & key**

**Storefront DNS Gateway Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

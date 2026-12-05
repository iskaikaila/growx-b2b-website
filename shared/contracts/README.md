# Contracts v0.1 (draft)

The JSON Schema defines CompanyProfile, ProductCatalog, WebsiteBlueprint, WebsiteManifest, AuditReport, AnalyticsEvent and OperationResult. It is a reviewable draft, not a frozen interface or a deployed API.

- Input: company/product facts; unknown values use null and missing-field references.
- Planning output: WebsiteBlueprint.
- Generation output: WebsiteManifest, with a stable site ID and revision.
- Quality output: AuditReport, referencing the same site ID and revision.
- Analytics: identifier-only events, no inquiry text or contact details.

Use the synthetic blueprint in `examples/blueprint.synthetic.json` for integration testing only. Do not deploy it as a real business website. No credentials, tokens or customer data belong in the contracts or fixtures.

Run from the repository root: `python -m pip install -r evals/requirements.txt` then `python -m unittest discover -s evals -p 'test_*.py'`.

Review field constraints, error semantics and cross-record references before freezing v0.1. Publication requires explicit authorization and server-side ownership checks; schema validation alone is not authorization.

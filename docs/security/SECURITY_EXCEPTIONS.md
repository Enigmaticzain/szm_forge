# Security exceptions

A control may be temporarily waived. It may not be silently deleted.

## Where exceptions live

| Location | For |
| --- | --- |
| `security/exceptions.json` | anything: dependency rule, scanner rule, process waiver |
| `security/security-policy.json` → `workflow_exceptions` | per-workflow gate waivers |
| `security/secret-allowlist.json` | synthetic credential fixtures only |
| `security/security-policy.json` → `dependency_lifecycle_allowlist` | approved install-script packages |

## Required fields

```json
{
  "id": "EXC-2027-001",
  "path": "new ui/package-lock.json",
  "rule": "NPM004",
  "summary": "what is waived",
  "reason": "why it is acceptable, and what compensating control exists",
  "owner": "@Enigmaticzain",
  "review_by": "2027-03-31"
}
```

The gate fails when:

- `review_by` has passed (`EXC001`);
- the entry has no owner or no reason (`EXC002`);
- the register is not valid JSON (`EXC003`).

## Rules

1. An exception is scoped to a path and a rule; never "all rules everywhere".
2. It states the compensating control (isolation, `--ignore-scripts`, network
   restriction, manual review).
3. It expires. Renewal is a new reviewed change, not an edit of the date in place
   without review.
4. Real credentials are never allowlisted — they are rotated and removed.
5. Exceptions appear in `docs/security/SECURITY_DASHBOARD.md` so they are visible
   to the owner without reading the JSON.

## Current exceptions

| ID | Rule | Scope | Why | Expires |
| --- | --- | --- | --- | --- |
| EXC-2027-001 | NPM004 | puppeteer install script in `new ui` | dev-only screenshot tooling; CI sets `PUPPETEER_SKIP_DOWNLOAD=1` in an isolated job | 2027-03-31 |
| (policy) | WF005 | `repository-governance.yml` | governance job declares its write scopes per job | 2027-06-30 |

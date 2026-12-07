# Security and vulnerability reporting

When reporting a vulnerability, use synthetic records and omit credentials,
personal information, private schema and other contexts' dataset metadata.
Use the repository's private security advisory form under Security → Advisories
→ Report a vulnerability when private reporting is available.

For safe operation, configure authenticated principals, field permissions and
resource limits in the trusted host. Use process isolation and additional OS or
container restrictions as appropriate. See [safe hosting](docs/security-review.md).

Security fixes are distributed as new package versions. Install a supported
current version and review its public SDK and query contracts before deployment.

# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |

## Report a vulnerability

Use GitHub's private vulnerability reporting for this repository. Include:

- the affected LootLint version and operating system;
- the smallest sanitized specification or receipt that reproduces the issue;
- the command, observed result, and expected result;
- whether untrusted input, file disclosure, code execution, or resource exhaustion is involved.

Do not open a public issue for an undisclosed vulnerability. You should receive an initial response
within seven days. A confirmed report will be coordinated through a security advisory and a
patched release.

## Security model

LootLint parses TOML or JSON files of at most 5 MiB. It does not evaluate expressions, load
third-party plug-ins, call a network service, or execute content from a specification. HTML
reports contain no JavaScript or remote assets, and source-controlled strings are escaped.

Simulation work is explicitly capped in the CLI. Counterexample receipts may reveal internal item
and table identifiers, so review them before sharing.

# FalhaViva: exploited vulnerabilities (CVEs) dashboard

[Português (Brasil)](README.md) · **English**

![Python](https://img.shields.io/badge/Python-3.15+-3776AB?logo=python&logoColor=white)
[![CI](https://img.shields.io/github/actions/workflow/status/ryanvmorais/falhaviva/ci.yml?label=CI&logo=githubactions&logoColor=white)](https://github.com/ryanvmorais/falhaviva/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache%202.0-blue?logo=apache&logoColor=white)

**FalhaViva is a dashboard of the vulnerabilities that are already being exploited and affect people who write software**, explained in Portuguese and in English, built from public data.

> **Status:** under construction. The repository holds the project's foundation; the dashboard is not online.

## Where the data comes from

| Source                                                                             | What it tells                             | License                                                  |
| ---------------------------------------------------------------------------------- | ----------------------------------------- | -------------------------------------------------------- |
| [CISA's KEV catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Which vulnerabilities have been exploited | [CC0](https://github.com/cisagov/kev-data)               |
| [GitHub Advisory Database](https://github.com/advisories)                          | Which packages each vulnerability affects | [CC BY 4.0](https://github.com/github/advisory-database) |
| [CVE Program](https://www.cve.org/)                                                | The identifier of each vulnerability      | [Terms of use](https://www.cve.org/Legal/TermsOfUse)     |

The project is not affiliated with CISA, GitHub or MITRE. It only reads public sources: it does not scan systems and does not publish exploit code. CVE is a trademark of MITRE.

## Development

The project uses Python 3.15 and [uv](https://docs.astral.sh/uv/). The quality gate runs before every commit through a versioned hook:

```bash
# Create the environment from uv.lock
uv sync

# Enable the pre-commit hook once per clone
git config core.hooksPath .githooks

# Lint (the hook and the CI run the same four steps, in this order)
uv run ruff check .

# Check the formatting
uv run black --check .

# Check the types (strict mode)
uv run mypy

# Run the tests with coverage
uv run pytest --cov
```

Each technology in the stack, and why it was chosen, is in [docs/stack.md](docs/stack.md). Anything non-trivial is specified in [specs/](specs/) before it is built. The code and the documentation are in Portuguese.

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). To report a vulnerability in FalhaViva itself, use the private channel described in [SECURITY.md](SECURITY.md), never a public issue.

## License

Code under [Apache-2.0](LICENSE). The data follows each source's license, in the table above.

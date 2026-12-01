# FalhaViva: exploited vulnerabilities (CVEs) dashboard

[Português (Brasil)](README.md) · **English**

![Python](https://img.shields.io/badge/Python-3.15+-3776AB?logo=python&logoColor=white)
[![CI](https://img.shields.io/github/actions/workflow/status/ryanvmorais/falhaviva/ci.yml?label=CI&logo=githubactions&logoColor=white)](https://github.com/ryanvmorais/falhaviva/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache%202.0-blue?logo=apache&logoColor=white)

**FalhaViva is a dashboard of the vulnerabilities that are already being exploited and affect people who write software**, explained in Portuguese and in English, built from public data.

> **Status:** under construction. The repository collects, classifies and explains the data and generates the pages; the dashboard is not online.

## Where the data comes from

| Source                                                                             | What it tells                             | License                                                  |
| ---------------------------------------------------------------------------------- | ----------------------------------------- | -------------------------------------------------------- |
| [CISA's KEV catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Which vulnerabilities have been exploited | [CC0](https://github.com/cisagov/kev-data)               |
| [GitHub Advisory Database](https://github.com/advisories)                          | Which packages each vulnerability affects | [CC BY 4.0](https://github.com/github/advisory-database) |
| [CVE Program](https://www.cve.org/)                                                | The identifier of each vulnerability      | [Terms of use](https://www.cve.org/Legal/TermsOfUse)     |

The project is not affiliated with CISA, GitHub or MITRE. It only reads public sources: it does not scan systems and does not publish exploit code. CVE and CWE are trademarks of MITRE.

## Collecting the data

The `coletar` (collect) command downloads the KEV catalog, queries the GitHub Advisory Database once per vulnerability, classifies each one, explains those that affect people who write software and writes a JSON file. It covers what entered the catalog since December 1, 2025, and the collection takes a few minutes.

It needs a GitHub token in the `GITHUB_TOKEN` variable. A [fine-grained access token](https://github.com/settings/personal-access-tokens/new) with no permissions is enough: every token can already read public repositories.

```bash
# Read the token without showing it on screen or saving it to the history
read -rs GITHUB_TOKEN && export GITHUB_TOKEN

# Create the destination folder: the command writes the file but does not create the folder
mkdir -p dados

# Collect, classify and write the model
uv run python -m falhaviva coletar --saida dados/modelo.json
```

At the end, the command shows the counts per technology and what needs checking in the vendor map and in the texts. If a step fails, nothing is written, and the file that already existed stays as it was.

| Exit code | What it means                                                                  |
| --------- | ------------------------------------------------------------------------------ |
| `0`       | The model was written, even with items to check or to explain                  |
| `1`       | A step failed; the message says which, and the previous file is left untouched |
| `2`       | Wrong command-line argument                                                    |

## What the model explains

Each vulnerability that affects people who write software brings, besides the data from the sources, four fields:

| Field                       | What it holds                                                                                             |
| --------------------------- | --------------------------------------------------------------------------------------------------------- |
| `tipos` (types)             | The types of the flaw, the main one first; empty when the source gives no CWE that the glossary explains  |
| `resumo` (summary)          | What the flaw allows, in Portuguese; empty without a summary written for the source's current description |
| `acao` (action)             | What to do, as one of the four codes in the next table                                                    |
| `sem_suporte` (unsupported) | Whether the source warns that the product may be out of support                                           |

| Action                  | What it means                                                                                  |
| ----------------------- | ---------------------------------------------------------------------------------------------- |
| `conter` (contain)      | Remove the malicious version, rotate the exposed credentials and only then update              |
| `atualizar` (update)    | Update the package to the fixed version                                                        |
| `sem-correcao` (no fix) | Check the advisory: the GitHub Advisory Database records no fix for the package                |
| `aviso` (advisory)      | Look for the fixed versions, if any, in the advisory the source points to: there is no package |

The file also holds the `glossario` (glossary), with one entry for each type of flaw in use: what it is, what it allows an attacker to do and how to avoid it in code.

The summaries and the glossary entries are written in Portuguese for the project and reviewed before they go in; nothing is generated or translated during the collection. To propose or fix one, see [the contribution guide](CONTRIBUTING.md#propondo-um-resumo-ou-um-verbete).

## Generating the site

The `gerar` (generate) command reads the file that `coletar` wrote and writes the whole site to a folder, in about one second and without using the network. The pages are ready to serve: any file server can publish them.

```bash
# Generate the pages from the model
uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site

# Serve the folder and open http://127.0.0.1:8000 in the browser
uv run python -m http.server 8000 --bind 127.0.0.1 -d site
```

The pages need a server, even on your own machine: opened with a double click, they have no style and no script, because the addresses start at the root of the site.

The whole site is built in memory and checked before it is written: links, anchors, outside resources, content security policy and weight. If something does not pass, the command says what, exits with code `1`, and the previous folder stays as it was; the exit codes are the same as those of `coletar`. The output folder is only replaced if it is empty or comes from a previous generation.

| Language   | Address | When it is generated                                                                                  |
| ---------- | ------- | ----------------------------------------------------------------------------------------------------- |
| Portuguese | `/`     | Always                                                                                                |
| English    | `/en/`  | When every glossary entry in use has a text in English; otherwise, the command lists the missing ones |

The choice of technologies stays only in the browser of whoever made it. Without the `GA_MEASUREMENT_ID` variable, the pages have no analytics and no banner. With a Google Analytics 4 identifier in it, the pages ask for consent, and Google's script is only loaded after it is given.

To fix a text in the pages, see [the contribution guide](CONTRIBUTING.md#propondo-um-texto-da-interface).

## Development

The project uses Python 3.15, [uv](https://docs.astral.sh/uv/) and, for the page script tests, [Node](https://nodejs.org/) 26, with no package to install. The quality gate runs before every commit through a versioned hook:

```bash
# Create the environment from uv.lock
uv sync

# Enable the pre-commit hook once per clone
git config core.hooksPath .githooks

# Lint (the hook and the CI run the same five steps, in this order)
uv run ruff check .

# Check the formatting
uv run black --check .

# Check the types (strict mode)
uv run mypy

# Run the tests with coverage
uv run pytest --cov

# Run the script tests
node --test "tests/js/*.test.js"
```

Each technology in the stack, and why it was chosen, is in [docs/stack.md](docs/stack.md). Anything non-trivial is specified in [specs/](specs/) before it is built. The code and the documentation are in Portuguese.

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). To report a vulnerability in FalhaViva itself, use the private channel described in [SECURITY.md](SECURITY.md), never a public issue.

## License

The project's code and texts are under [Apache-2.0](LICENSE). The data follows each source's license, in the table under [Where the data comes from](#where-the-data-comes-from).

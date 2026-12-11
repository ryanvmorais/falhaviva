# <img align="absmiddle" alt="FalhaViva logo: a tremor on the record" src="docs/imagens/falhaviva-exploited-cve-dashboard-logo.svg" width="30"> FalhaViva

[Português (Brasil)](README.md) · **English**

![Python](https://img.shields.io/badge/Python-3.15+-3776AB?logo=python&logoColor=white)
[![CI](https://img.shields.io/github/actions/workflow/status/ryanvmorais/falhaviva/ci.yml?label=CI&logo=githubactions&logoColor=white)](https://github.com/ryanvmorais/falhaviva/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache%202.0-blue?logo=apache&logoColor=white)

**FalhaViva is a dashboard of the vulnerabilities (CVEs) that are already being exploited and affect people who write software: you pick the technology you use and see, week by week, what is being attacked in it, with what each flaw allows and what to do, in Portuguese or in English.**

**Use it now:** [falhaviva.ryanmorais.com.br/en/](https://falhaviva.ryanmorais.com.br/en/), in English, and [falhaviva.ryanmorais.com.br](https://falhaviva.ryanmorais.com.br/), in Portuguese. Nothing to install and no account to create.

![FalhaViva on desktop and on a phone: on desktop, the title "The vulnerabilities already being exploited that affect developers" and the "Pick what you use" panel, with PHP and CMS and Java picked and their lines in pink; on the phone, the page of a Drupal Core flaw, with what it allows and the PHP and CMS record](docs/imagens/falhaviva-exploited-cve-dashboard-hero-en.webp)

_FalhaViva online, with the data checked on December 11, 2026: on desktop, the home page with PHP and CMS and Java picked; on the phone, the page of a Drupal flaw._

<details>
<summary>See the whole page</summary>

![The whole FalhaViva page with PHP and CMS and Java picked: the panel with both lines in pink and, below, only the flaws in those technologies over three weeks, each one with the product, the CVE, what the flaw allows, the type and what to do](docs/imagens/falhaviva-exploited-cve-dashboard-full-page-en.png)

</details>

CISA's catalog of known exploited vulnerabilities (KEV) is the most cited list of flaws that are already being used in attacks. It is in English, it covers products from any vendor and, in each item, the required action is usually "apply mitigations in accordance with vendor instructions". Most of the flaws that enter it are not in a technology developers use. Finding those few, understanding what each one allows and deciding what to do takes time every week; FalhaViva does that sorting and explains each one.

It is made for people who write and maintain systems: a Drupal or TYPO3 site, an API in Python, Java or .NET, a Linux server, the team's CI. You do not need to know security: each type of flaw has a glossary entry with what it is, what it allows an attacker to do and how to avoid it in code.

> **Status:** live. The data is collected and the site is published twice a day, at 5:17 and 17:17 Brasília time, and on every change to what goes online. If the data online gets older than 13 hours, a backup trigger outside GitHub requests the publication. If the updates stop, every page warns the reader 48 hours after the last collection.

## What it shows

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/imagens/falhaviva-exploited-cve-dashboard-filter-still-en.png">
  <img alt="Four steps in the &quot;Pick what you use&quot; panel: the record with nothing picked, PHP and CMS picked with its line in pink, Java picked too and the list with only the flaws in those two technologies, each one with what to do" src="docs/imagens/falhaviva-exploited-cve-dashboard-filter-demo-en.gif">
</picture>

_Real screenshots of the site online, with the data checked on December 11, 2026._

- **The week:** how many flaws entered the exploited catalog and how many are in a technology developers use.
- **Pick what you use:** nine groups (PHP and CMS, Python and AI, JavaScript, Java, .NET, Repositories and CI, Linux, Databases and Other languages), each one with the record of the last 26 weeks. Your choice stays in your browser only.
- **Each flaw:** the product, the CVE, what it allows in plain language (in English, the source's description), the type of flaw and what to do. Its page has the vendor's advisory, the NVD record, the source's original description and the other flaws of the same product.
- **What to do**, always one of four answers: contain (malicious version: remove it, rotate the exposed credentials and only then update), update to the fixed version, check the advisory when no fix is recorded, or look for the fix in the advisory when the flaw is not in a package.
- **All since December 2025**, month by month. Those that do not affect developers are in a table in each month, with the link to the NVD record.
- **Glossary:** one entry for each type of flaw on the dashboard, from the most seen to the least seen.
- **RSS**, to follow without opening the page.

### What you can rely on

- **Public data only.** It reads the KEV catalog, the GitHub Advisory Database and the CVE Program. It does not scan anyone's systems and asks nothing about yours.
- **No exploit code.** The advisories' external references, which can point to attack code, do not enter the model or the pages.
- **Written and reviewed text.** The summaries and the glossary entries are written for the project and reviewed before they go in; nothing is generated or translated during the collection. If the source's description changes, the summary comes out until it is reread, and the page keeps showing the original description.
- **Malformed data does not go online.** A source field outside the expected format stops the whole collection, and the site online stays the previous one.
- **It warns when it stalls.** If the collection stops, every page warns the reader 48 hours after the last one and points to the KEV catalog.

## Where the data comes from

| Source                                                                             | What it tells                             | License                                                  |
| ---------------------------------------------------------------------------------- | ----------------------------------------- | -------------------------------------------------------- |
| [CISA's KEV catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Which vulnerabilities have been exploited | [CC0](https://github.com/cisagov/kev-data)               |
| [GitHub Advisory Database](https://github.com/advisories)                          | Which packages each vulnerability affects | [CC BY 4.0](https://github.com/github/advisory-database) |
| [CVE Program](https://www.cve.org/)                                                | The identifier of each vulnerability      | [Terms of use](https://www.cve.org/Legal/TermsOfUse)     |

The project is not affiliated with CISA, GitHub or MITRE. CVE and CWE are trademarks of MITRE.

## Running it on your machine

To generate the dashboard from your own collection, or to check a change before proposing it, there are two steps. You need Python 3.15 and [uv](https://docs.astral.sh/uv/).

1. **Collect the data.** The `coletar` (collect) command downloads the KEV catalog, queries the GitHub Advisory Database once per vulnerability, classifies and explains each one and writes a JSON file. It covers what entered the catalog since December 1, 2025, and takes a few minutes. It needs a GitHub token in the `GITHUB_TOKEN` variable: a [fine-grained access token](https://github.com/settings/personal-access-tokens/new) with no permissions is enough, because every token can already read public repositories.

   ```bash
   # Read the token without showing it on screen or saving it to the history
   read -rs GITHUB_TOKEN && export GITHUB_TOKEN

   # Create the destination folder: the command writes the file but does not create the folder
   mkdir -p dados

   # Collect, classify and write the model
   uv run python -m falhaviva coletar --saida dados/modelo.json
   ```

   At the end, the command shows the counts per technology and what needs checking in the vendor map and in the texts. If a step fails, nothing is written, and the file that already existed stays as it was.

2. **Generate and serve the site.** The `gerar` (generate) command reads the model and writes the whole site to a folder, in about one second and without using the network.

   ```bash
   # Generate the pages from the model
   uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site

   # Serve the folder and open http://127.0.0.1:8000 in the browser
   uv run python -m http.server 8000 --bind 127.0.0.1 -d site
   ```

   The pages need a server, even on your own machine: opened with a double click, they have no style and no script, because the addresses start at the root of the site.

### Exit codes

The same for both commands.

| Code | What it means                                                                     |
| ---- | --------------------------------------------------------------------------------- |
| `0`  | The file or the site was written, even with items to check or to explain          |
| `1`  | A step failed; the message says which, and what already existed is left untouched |
| `2`  | Wrong command-line argument                                                       |

### What the generation checks

The whole site is built in memory and checked before it is written: links, anchors, outside resources, content security policy and weight. The output folder is only replaced if it is empty or comes from a previous generation.

| Language   | Address | When it is generated                                                                                  |
| ---------- | ------- | ----------------------------------------------------------------------------------------------------- |
| Portuguese | `/`     | Always                                                                                                |
| English    | `/en/`  | When every glossary entry in use has a text in English; otherwise, the command lists the missing ones |

Without the `GA_MEASUREMENT_ID` variable, the pages have no analytics and no banner. With a Google Analytics 4 identifier in it, the pages ask for consent, and Google's script is only loaded after it is given.

<details>
<summary>The data model</summary>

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

</details>

## Publishing the site

The [`publicar.yml`](.github/workflows/publicar.yml) workflow puts the site online, on Cloudflare: it collects, generates, compares with what is online, uploads, checks the real address and measures the pages with Lighthouse. A publication that would take more than 5 pages offline stops before the upload, and a failure in any step before the upload does not change what is online. What triggers each run, what each step checks, how to publish a fork on another domain and how to roll back are in [docs/publicacao.md](docs/publicacao.md) (in Portuguese).

## FalhaViva and other sources

|                       | FalhaViva                                                                                                           | [CISA's KEV catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | [Dependabot alerts](https://docs.github.com/en/code-security/dependabot/dependabot-alerts/about-dependabot-alerts) |
| --------------------- | ------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| What goes in          | The KEV catalog flaws that affect developers, since December 2025                                                   | Every vulnerability with evidence of exploitation, from any vendor                 | The GitHub Advisory Database advisories that affect the repository's dependencies, exploited or not                |
| How to narrow it down | Nine technology groups, picked by the reader                                                                        | Filter by vendor or project                                                        | Filter by package, ecosystem or manifest                                                                           |
| Explanation           | What the flaw allows, in plain language (in Portuguese), and a glossary entry per type with how to avoid it in code | The source's short description, in English                                         | The GitHub Advisory Database advisory                                                                              |
| What to do            | One of four answers: contain, update, check the advisory or look for the fix in it                                  | The required action, such as applying the vendor's mitigations                     | A pull request that updates to the minimum fixed version, when it can                                              |
| Checks your version   | No                                                                                                                  | No                                                                                 | Yes, through the manifest and the lockfile                                                                         |
| Formats               | Pages, glossary and RSS                                                                                             | Page, CSV and JSON                                                                 | Alerts and pull requests in the repository                                                                         |

_Comparison checked on the official CISA and GitHub pages in December 2026._

Use Dependabot alerts to know whether the version your project uses is vulnerable: FalhaViva does not know what you installed. Use the KEV catalog to see every product, including those that are not developers', and the remediation deadlines. Use FalhaViva to follow, week by week, what is being exploited in the technology you use and to understand each flaw.

## Scope and limitations

FalhaViva is a reading dashboard: it shows and explains what the public sources say. For each limit, what to use instead.

- **It does not know what you installed.** It does not read your project or check versions. _Instead:_ turn on Dependabot alerts or run your ecosystem's auditor (`pip-audit`, `npm audit`).
- **Only what is in the KEV catalog goes in.** An exploited flaw that CISA has not cataloged yet does not show up. _Instead:_ follow the security advisories of the projects you use.
- **Coverage starts on December 1, 2025.** The date is fixed. _Instead:_ for earlier flaws, look them up in the KEV catalog.
- **A product without a package depends on the project's map.** A flaw that the GitHub Advisory Database does not link to a package only goes in if the vendor is in the map; one from a new vendor stays in the month's table of the others until it gets a rule. _Instead:_ check that table, or [propose the rule](CONTRIBUTING.md#propondo-uma-regra-do-mapa).
- **It updates twice a day, not instantly.** _Instead:_ to know right away, subscribe to the KEV catalog's email updates.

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
uv run ruff format --check .

# Check the types (strict mode)
uv run mypy

# Run the tests with coverage
uv run pytest --cov

# Run the script tests
node --test "tests/js/*.test.js"
```

Each technology in the stack, and why it was chosen, is in [docs/stack.md](docs/stack.md); what each file does, in [docs/referencia/arquitetura.md](docs/referencia/arquitetura.md). Every new feature is specified in [specs/](specs/) before it is built. The code and the documentation are in Portuguese.

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md), which explains how to propose a map rule, a summary, a glossary entry or an interface text. To report a vulnerability in FalhaViva itself, use the private channel described in [SECURITY.md](SECURITY.md), never a public issue.

## License

The project's code and texts are under [Apache-2.0](LICENSE). The data follows each source's license, in the table under [Where the data comes from](#where-the-data-comes-from).

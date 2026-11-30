# FalhaViva: painel de vulnerabilidades (CVEs) exploradas

**Português (Brasil)** · [English](README.en.md)

![Python](https://img.shields.io/badge/Python-3.15+-3776AB?logo=python&logoColor=white)
[![CI](https://img.shields.io/github/actions/workflow/status/ryanvmorais/falhaviva/ci.yml?label=CI&logo=githubactions&logoColor=white)](https://github.com/ryanvmorais/falhaviva/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache%202.0-blue?logo=apache&logoColor=white)

**O FalhaViva é um painel das vulnerabilidades que já estão sendo exploradas e atingem quem programa**, com explicação em português e em inglês, a partir de dados públicos.

> **Status:** em construção. O repositório tem a fundação do projeto; o painel não está no ar.

## De onde vêm os dados

| Fonte                                                                                 | O que ela diz                              | Licença                                                  |
| ------------------------------------------------------------------------------------- | ------------------------------------------ | -------------------------------------------------------- |
| [Catálogo KEV, da CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Quais vulnerabilidades já foram exploradas | [CC0](https://github.com/cisagov/kev-data)               |
| [GitHub Advisory Database](https://github.com/advisories)                             | Quais pacotes cada vulnerabilidade atinge  | [CC BY 4.0](https://github.com/github/advisory-database) |
| [Programa CVE](https://www.cve.org/)                                                  | O identificador de cada vulnerabilidade    | [Termos de uso](https://www.cve.org/Legal/TermsOfUse)    |

O projeto não tem vínculo com a CISA, o GitHub nem a MITRE. Ele só lê fontes públicas: não escaneia sistemas e não publica código de exploração. CVE é marca da MITRE.

## Desenvolvimento

O projeto usa Python 3.15 e [uv](https://docs.astral.sh/uv/). O portão de qualidade roda antes de cada commit por um hook versionado:

```bash
# Crie o ambiente a partir do uv.lock
uv sync

# Ative o hook de pre-commit uma vez por clone
git config core.hooksPath .githooks

# Lint (o hook e o CI rodam os mesmos quatro passos, nesta ordem)
uv run ruff check .

# Confira a formatação
uv run black --check .

# Confira os tipos (modo estrito)
uv run mypy

# Rode os testes com cobertura
uv run pytest --cov
```

Cada tecnologia da stack, e o motivo da escolha, está em [docs/stack.md](docs/stack.md). O que não é trivial é especificado em [specs/](specs/) antes de ser construído. O código e a documentação são em português.

Contribuições são bem-vindas: veja o [CONTRIBUTING.md](CONTRIBUTING.md). Para relatar uma vulnerabilidade no próprio FalhaViva, use o canal privado descrito no [SECURITY.md](SECURITY.md), nunca uma issue pública.

## Licença

Código sob [Apache-2.0](LICENSE). Os dados seguem a licença de cada fonte, na tabela acima.

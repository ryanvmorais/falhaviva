---
feature: Fundação do projeto, com o portão de qualidade e a cadeia de suprimentos
status: concluído
date: 2026-11-30
related: []
origin: engenharia reversa
---

# 000 — Fundação — tarefas

Registro feito depois da construção. A fundação entrou num commit só, o do PR #1, e as etapas abaixo a organizam por assunto, não pela ordem em que foi escrita. Por isso o portão de cada etapa traz o resultado do conjunto, e não o de um momento intermediário.

O portão eram quatro comandos, nesta ordem:

```bash
uv run ruff check .
uv run black --check .
uv run mypy
uv run pytest --cov
```

## Etapa 1 — Ambiente, portão local e pacote

Bloqueada por: nenhuma.

- [x] `pyproject.toml`: metadados sem dependência de runtime, grupo `dev` só com piso e a configuração de ruff, black, mypy, coverage e pytest. — RF-02, RNF-04, RNF-05, ADR-1, ADR-2, ADR-4
- [x] `pyproject.toml` (`[tool.uv]`) e `uv.lock`: `package = false`, espera de 7 dias e piso do uv. — RF-02, RNF-02, ADR-3, ADR-5
- [x] `.python-version`, `.gitattributes` (LF em todo texto) e `.gitignore`. — RF-02, RNF-05
- [x] `.githooks/pre-commit`: os quatro passos, em modo de conferência. — RF-01
- [x] `falhaviva/identificador.py`: `eh_identificador_cve`. — RF-09, ADR-10
- [x] `tests/test_identificador.py`: as duas pontas da sequência, o que sobra antes e depois, e dígitos de outro alfabeto; vistos falhando com 7 quebras. — RF-09, RF-14
- [x] Portão de qualidade. — no conjunto do PR #1: 59 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 2 — CI e cadeia de suprimentos

Bloqueada por: etapa 1.

- [x] `.github/workflows/ci.yml`: jobs `qualidade`, `seguranca` e `workflows`. — RF-03, RF-04, RF-06, ADR-8, ADR-9
- [x] `.github/workflows/pip-audit.yml`: a auditoria semanal do lock. — RF-04, ADR-8
- [x] `.github/workflows/codeql.yml`: `actions` e `python`, sem build. — RF-06, ADR-6
- [x] `.github/workflows/dependency-review.yml`: severidade alta, nos três escopos. — RF-05, ADR-7
- [x] `.github/dependabot.yml`: `uv` e `github-actions`, semanais, com a espera de 7 dias. — RF-07, RNF-02, ADR-5
- [x] Todos os workflows: Actions por SHA, permissões mínimas, prazo, concorrência e runner fixo. — RNF-01, RNF-03
- [x] `tests/test_workflows.py`: versão do uv, escopos da revisão de dependências e cancelamento; vistos falhando com 3 quebras. — RF-05, RF-14, RNF-02, RNF-03
- [x] Portão de qualidade. — no conjunto do PR #1: 59 passed; ruff/black/mypy verdes; pip-audit e zizmor sem achado

## Etapa 3 — Comunidade e documentação

Bloqueada por: etapa 1.

- [x] `SECURITY.md`, `CODE_OF_CONDUCT.md` e `CONTRIBUTING.md`, com "Mudando um workflow". — RF-10, RNF-01
- [x] `.github/ISSUE_TEMPLATE/` e `.github/pull_request_template.md`. — RF-10
- [x] `README.md` e `README.en.md`. — RF-11, RNF-06
- [x] `docs/stack.md`, `CLAUDE.md` e `specs/README.md`. — RF-12
- [x] `tests/test_readmes.py`: títulos, tabelas, link de troca e links relativos; vistos falhando com 3 quebras. — RF-11, RF-14, ADR-11
- [x] `tests/test_impessoalidade.py`: nome, comandos e caminhos, com os testes dos próprios padrões; vistos falhando com 3 quebras. — RF-13, RF-14, ADR-11
- [x] Portão de qualidade. — no conjunto do PR #1: 59 passed; ruff/black/mypy verdes

## Etapa 4 — Configuração do repositório e primeiro CI

Bloqueada por: etapas 2 e 3.

- [x] Regra `proteger-main`: pull request, histórico linear, check `Qualidade`, sem push forçado nem exclusão. — RF-08
- [x] Relato privado, alertas e correções do Dependabot, secret scanning e push protection. — RF-08
- [x] Actions só por SHA completo, token só de leitura e sem aprovar pull request; merge só por squash. — RF-08, RNF-01
- [x] Portão da etapa: o primeiro CI e a configuração lida pela API do GitHub. — os 7 checks do PR #1 verdes; CI e CodeQL verdes no commit do merge; configuração conferida em 17/12/2026

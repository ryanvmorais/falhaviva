# A stack, e por quê

Cada tecnologia que sustenta o FalhaViva: o que faz, por que foi escolhida no lugar da alternativa e os conceitos que valem estudar primeiro. O grafo de versões está no `uv.lock`, e as decisões de cada funcionalidade ficam nos blocos `### ADR-N` de `specs/*/design.md`.

```text
Código (falhaviva/ + tests/)
  └─► portão local (.githooks/pre-commit): ruff · black · mypy · pytest
        └─► o mesmo portão no CI (ci.yml)
              └─► segurança: CodeQL · dependency-review · pip-audit · zizmor
                    └─► Dependabot, com 7 dias de espera
```

---

## Linguagem e ambiente

### Python 3.15

A linguagem do projeto, numa versão só.

**Por que esta:** ninguém instala o FalhaViva como pacote; ele roda no CI do próprio projeto, então um piso mais antigo só limitaria a sintaxe.

**Estudar:** anotações de tipo, `re`, `pathlib` e `json` da biblioteca-padrão.

**Docs:** <https://docs.python.org/3.15/>

### uv

Gerenciador de pacotes e de ambientes virtuais. O `exclude-newer = "7 days"` só aceita versão publicada há pelo menos uma semana.

**Por que este:** Poetry, PDM e `pip` puro foram as alternativas. O uv usa o `pyproject.toml` padrão (PEP 621), com lockfile e sem plugin.

**Estudar:** `uv sync`, `uv run`, `uv lock` e `[dependency-groups]`.

**Docs:** <https://docs.astral.sh/uv/>

---

## Qualidade

### ruff e black

O ruff faz o lint (com as regras de segurança do flake8-bandit e as de docstring); o black formata.

**Por que estes:** flake8, isort e bandit separados dariam o mesmo resultado com mais configuração. O black é um formatador estável, com poucas opções a decidir.

**Estudar:** o `select` do ruff e o que cada família de regras pega.

**Docs:** <https://docs.astral.sh/ruff/> e <https://black.readthedocs.io/>

### mypy (strict)

Confere os tipos do pacote e dos testes.

**Por que este:** o modo `strict` impede função sem anotação, o que importa em código que lê JSON de fora.

**Estudar:** `TypedDict`, `object` contra `Any` e estreitamento de tipo.

**Docs:** <https://mypy.readthedocs.io/>

### pytest e pytest-cov

Rodam os testes e medem a cobertura, com ramos e sem meta numérica.

**Por que estes:** `unittest` pediria mais código para o mesmo teste parametrizado.

**Estudar:** `parametrize`, `fixture` e `monkeypatch`.

**Docs:** <https://docs.pytest.org/>

---

## CI e segurança

### GitHub Actions

Roda o portão em todo pull request e em todo push na `main`, com Actions fixadas por SHA e token só de leitura.

**Por que esta:** é gratuita para repositório público e fica onde o código está.

**Estudar:** `permissions`, `concurrency` e fixação por SHA.

**Docs:** <https://docs.github.com/actions>

### CodeQL, dependency-review, pip-audit e zizmor

O CodeQL analisa o código e os workflows; o dependency-review barra a dependência vulnerável que um PR acrescenta; o pip-audit confere o `uv.lock` inteiro no CI e toda semana; o zizmor audita os workflows.

**Por que estes:** cada um cobre uma porta que o outro não vê, e todos são gratuitos em repositório público.

**Estudar:** SARIF, CVE contra GHSA e injeção de expressão em workflow.

**Docs:** <https://codeql.github.com/docs/>, <https://github.com/pypa/pip-audit> e <https://docs.zizmor.sh/>

### Dependabot

Propõe atualizações semanais de `uv` e de Actions, com 7 dias de espera e agrupadas por minor e patch.

**Por que este:** já vem no GitHub e entende o `uv.lock`.

**Estudar:** `cooldown`, `groups` e a diferença entre atualização de versão e de segurança.

**Docs:** <https://docs.github.com/code-security/dependabot>

---

## O que não está na stack

- **Dependência de runtime:** o pacote usa só a biblioteca-padrão.
- **NVD, EPSS e OSV:** as fontes são o KEV e o GitHub Advisory Database; as outras acrescentariam pouco ao recorte do projeto.
- **Banco de dados:** os dados são públicos e cabem em arquivos.

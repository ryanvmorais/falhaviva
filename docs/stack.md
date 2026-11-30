# A stack, e por quê

Cada tecnologia que sustenta o FalhaViva: o que faz, por que foi escolhida no lugar da alternativa e os conceitos que valem estudar primeiro. O grafo de versões está no `uv.lock`, e as decisões de cada funcionalidade ficam nos blocos `### ADR-N` de `specs/*/design.md`.

```text
Fontes públicas (KEV e GHSA, pela API do GitHub)
  └─► coleta (urllib) ─► classificação (mapa.py) ─► explicação ─► modelo em JSON
                                                        ▲
Textos do projeto (textos/*.toml, por tomllib) ─────────┘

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

## Coleta e dados

### urllib.request

O cliente HTTPS da coleta, da biblioteca-padrão. O `OpenerDirector` é montado à mão, só com o tratador de HTTPS e os de erro.

**Por que este:** o `urlopen` comum segue redirecionamento, proxy e `file:`; o que não é posto no abridor não existe. Requests e httpx seriam dependências de runtime para dois endereços fixos (ADR-6 da spec 001).

**Estudar:** `OpenerDirector`, `HTTPSHandler`, `ssl.create_default_context` e `urllib.parse.urlencode`.

**Docs:** <https://docs.python.org/3.15/library/urllib.request.html>

### API REST do GitHub

Entrega as duas fontes da coleta: o arquivo do catálogo KEV, guardado num repositório oficial da CISA, e os avisos do GHSA de cada CVE. Um token só vale para as duas, e a cota do token do GitHub Actions é de 1.000 consultas por hora e por repositório.

**Por que esta:** o espelho oficial do KEV tem os mesmos bytes do arquivo de cisa.gov, e a coleta fala com um endereço só, autenticada; em troca, o espelho atrasa algumas horas (ADR-1 da spec 001).

**Estudar:** tokens fine-grained, cabeçalhos de cota, `Retry-After` e versão da API por cabeçalho.

**Docs:** <https://docs.github.com/rest>

### Catálogo KEV

A lista da CISA de vulnerabilidades com exploração confirmada. Diz o que entra no modelo.

**Por que este:** é público, em CC0, e só lista o que já foi explorado; o NVD lista tudo, e o EPSS estima uma probabilidade.

**Estudar:** os campos `vendorProject`, `product`, `cwes` e `notes`, e a diferença entre CVE e CWE.

**Docs:** <https://www.cisa.gov/known-exploited-vulnerabilities-catalog>

### GitHub Advisory Database (GHSA)

Os avisos revisados que ligam uma CVE a um pacote, com as faixas de versões afetadas. O que não é publicado num registro de pacotes fica com o mapa de fabricantes (`mapa.py`).

**Por que este:** identifica o pacote com precisão, em CC BY 4.0. O OSV acrescentaria 22 itens em 344, quase todos já cobertos pelo mapa.

**Estudar:** aviso revisado, não revisado e retirado; ecossistema; faixa de versões.

**Docs:** <https://docs.github.com/rest/security-advisories/global-advisories>

---

## Textos e explicação

### tomllib

Lê o glossário e os resumos, dois arquivos TOML versionados. É da biblioteca-padrão e já recusa a tabela repetida.

**Por que este:** os textos são prosa. Num módulo Python, cada frase seria quebrada em pedaços de 100 colunas; em JSON, não haveria comentário. No TOML, a frase cabe numa linha, e quem contribui não edita código (ADR-1 da spec 002).

**Estudar:** tabela, array de tabelas (`[[verbete]]`) e leitura contra escrita de TOML (o `tomllib` só lê).

**Docs:** <https://docs.python.org/3.15/library/tomllib.html>

### CWE

A lista da MITRE de tipos de fraqueza de software. O KEV dá os códigos CWE de cada item, e o glossário do projeto reúne os que são o mesmo erro para quem programa.

**Por que este:** é o código que a fonte já traz. O projeto cita só o código e escreve os próprios textos, porque os termos de uso pedem o copyright e a licença em cada cópia e não tratam de tradução (RNF-02 e ADR-3 da spec 002).

**Estudar:** CVE contra CWE, e os níveis da lista (categoria, classe, base e variante).

**Docs:** <https://cwe.mitre.org/>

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
- **Banco de dados:** os dados são públicos e cabem em arquivos; cada coleta parte do zero, sem cache (ADR-8 da spec 001).

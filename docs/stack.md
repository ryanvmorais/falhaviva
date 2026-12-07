# A stack, e por quê

Cada tecnologia que sustenta o FalhaViva: o que faz, por que foi escolhida no lugar da alternativa e os conceitos que valem estudar primeiro. O grafo de versões está no `uv.lock`, e as decisões de cada funcionalidade ficam nos blocos `### ADR-N` de `specs/*/design.md`.

```text
Fontes públicas (KEV e GHSA, pela API do GitHub)
  └─► coleta (urllib) ─► classificação (mapa.py) ─► explicação ─► modelo em JSON
                                                        ▲               │
Textos do projeto (textos/*.toml, por tomllib) ─────────┤               ▼
                                                        └────────► páginas (t-strings)
Estáticos (CSS, JavaScript e fontes) ────────────────────────────►      │
                                                                        ▼
                                                           conferência ─► site/
                                                                        │
publicar.yml (duas vezes por dia e a cada push) ─► wrangler ─► Cloudflare ─► conferência no ar
                                                                                  └─► Lighthouse CI
Disparo de reserva (Worker, de hora em hora) ─► coleta no ar com mais de 13 h? ─► publicar.yml

Código (falhaviva/ + tests/)
  └─► portão local (.githooks/pre-commit): ruff check · ruff format · mypy · pytest · node --test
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

## Páginas

### t-strings

As páginas são funções que devolvem t-strings (PEP 750). O `marcacao.py` recebe o texto fixo e os valores separados, confere o texto fixo contra uma gramática pequena e escapa todo valor.

**Por que estas:** com f-string ou `str.format`, o escape depende de alguém lembrar dele. O Jinja2 seria dependência de runtime, e o mypy não confere os nomes de um template em arquivo (ADR-1 da spec 003).

**Estudar:** `Template` e `Interpolation`, e escape por contexto (texto contra atributo).

**Docs:** <https://docs.python.org/3.15/library/string.templatelib.html>

### JavaScript sem compilação

Cinco arquivos servidos como estão, com os tipos em JSDoc. A lógica fica em dois núcleos sem DOM; os outros a ligam à página.

**Por que assim:** são poucos e pequenos. O TypeScript ou um empacotador traria outro gerenciador de pacotes, outro lock e uma etapa entre o código e o que vai ao ar (ADR-2 da spec 003).

**Estudar:** módulos ES, `blocking="render"`, `localStorage` com o evento `storage`, e `pageshow`.

**Docs:** <https://developer.mozilla.org/docs/Web/JavaScript/Guide/Modules>

### CSS sem framework

Uma folha só, com os dois temas, o alto contraste e o movimento reduzido. É ela que aplica a escolha de tecnologias, por um atributo do `<html>`.

**Por que este:** o que é pintado primeiro já é o certo, e sem script a página mostra tudo (ADR-3 da spec 003).

**Estudar:** `@layer`, `revert-layer`, `prefers-color-scheme`, `forced-colors` e deslocamento de leiaute (CLS).

**Docs:** <https://developer.mozilla.org/docs/Web/CSS>

### Archivo e Spline Sans Mono

As fontes do texto e dos códigos, em woff2 reduzido, dentro do repositório e com a OFL 1.1 ao lado.

**Por que estas:** têm licença livre e, servidas pelo próprio site, não geram pedido a terceiros. A redução entrega só os caracteres e os pesos que as páginas usam.

**Estudar:** fonte variável, redução com o fontTools, `preload` e `font-display: optional`.

**Docs:** <https://fonttools.readthedocs.io/en/latest/subset/>

### Google Analytics 4 e Consent Mode

A medição de visitas, opcional: só existe com o identificador no ambiente, e o script do Google só é pedido depois do aceite.

**Por que estes:** são gratuitos, e a escolha fica num cookie que vale em todo o domínio-pai, para não ser pedida duas vezes. O Consent Mode sozinho não cala um script já carregado; por isso, toda recusa liga também a chave `ga-disable-<identificador>`.

**Estudar:** os campos do Consent Mode, atributos de cookie (`Domain`, `SameSite`, `Secure`) e política de segurança de conteúdo.

**Docs:** <https://developers.google.com/tag-platform/security/guides/consent>

---

## Publicação

### Cloudflare Workers Static Assets

A hospedagem: serve a pasta gerada no domínio do projeto, com os cabeçalhos do `_headers`, sem código no servidor e sem registro de acesso.

**Por que esta:** aceita os cabeçalhos que o site precisa, como a política de segurança de conteúdo, que o GitHub Pages não deixa definir, e cabe no plano gratuito (RNF-04 da spec 004). A hospedagem guarda as versões anteriores, e voltar a uma delas não pede uma publicação nova.

**Estudar:** o arquivo `_headers`, o `.assetsignore`, domínio próprio de um Worker e versões contra implantações.

**Docs:** <https://developers.cloudflare.com/workers/static-assets/>

### Cloudflare Workers Cron Triggers

O relógio do disparo de reserva: um segundo Worker, sem endereço, que roda de hora em hora, lê o momento da coleta no site e, quando ele passou de 13 horas, pede uma publicação pela API de Actions do GitHub. O código fica em `hospedagem/reserva/`, em JavaScript sem pacote, e o token do GitHub é um segredo gravado no Worker.

**Por que este:** o disparo não pode depender do agendador que ele cobre, e a conta da hospedagem já existe; um Worker sem endereço guarda o token onde nenhum pedido chega. Outra janela no agendamento do GitHub falharia junto, e um serviço de agendamento de terceiros seria mais uma conta com o token (ADR-1 da spec 006).

**Estudar:** o tratador `scheduled`, a sintaxe do cron (em UTC), os segredos de um Worker, o registro da hospedagem (Workers Logs) e o `workflow_dispatch` pela API.

**Docs:** <https://developers.cloudflare.com/workers/configuration/cron-triggers/>

### wrangler

A ferramenta de linha de comando da Cloudflare que envia a pasta e o disparo de reserva. Fica em `hospedagem/`, com versão exata, lock próprio e instalação sem script, e só os dois passos que enviam recebem a credencial.

**Por que este:** a API de envio tem sessões e lotes, e seria código a manter; a Action oficial instala o wrangler por conta própria, fora do lock (ADR-3 da spec 004).

**Estudar:** `wrangler deploy`, `wrangler rollback`, `npm ci --ignore-scripts` e o `.npmrc` com espera mínima.

**Docs:** <https://developers.cloudflare.com/workers/wrangler/>

### Lighthouse CI

Mede o endereço real depois de cada publicação, no celular e no computador, três vezes por página, e guarda o relatório na execução.

**Por que este:** mede o que o leitor recebe, com os cabeçalhos da hospedagem, e reprova a execução quando um limite cai; o PageSpeed Insights mede o mesmo endereço, mas só dá a nota, sem portão. Reprova só o que é estável, como acessibilidade, deslocamento e erros de console; a nota de desempenho, que varia com a máquina, é aviso (ADR-8 da spec 004).

**Estudar:** `assert` com `minScore` e `maxNumericValue`, `aggregationMethod` e o que cada categoria mede.

**Docs:** <https://github.com/GoogleChrome/lighthouse-ci>

---

## Qualidade

### ruff

O ruff faz o lint (com as regras de segurança do flake8-bandit e as de docstring) e a formatação (`ruff format`).

**Por que este:** flake8, isort, bandit e um formatador separados dariam o mesmo resultado com mais configuração. Com o ruff, uma ferramenta e uma configuração no `pyproject.toml` cobrem lint e formato: há menos dependências de dev, e o hook e o CI ficam mais rápidos. O Markdown fica fora da formatação (`exclude = ["*.md"]`), porque os blocos de código dos `.md` são esboços de leitura, e não código a normalizar.

**Estudar:** o `select` do ruff e o que cada família de regras pega; o que o formatador muda e o que deixa como está.

**Docs:** <https://docs.astral.sh/ruff/> e <https://docs.astral.sh/ruff/formatter/>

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

### node --test

Roda os testes dos scripts, com armazenamento, cookie e medição injetados.

**Por que este:** vem com o Node, sem `package.json` nem pacote a instalar; o Vitest e o Jest trariam um lock à parte (ADR-2 da spec 003).

**Estudar:** `node:test`, `node:assert/strict` e `node:vm`.

**Docs:** <https://nodejs.org/api/test.html>

---

## CI e segurança

### GitHub Actions

Roda o portão em todo pull request e em todo push na `main`, com Actions fixadas por SHA e token só de leitura.

**Por que esta:** é gratuita para repositório público e fica onde o código está.

**Estudar:** `permissions`, `concurrency` e fixação por SHA.

**Docs:** <https://docs.github.com/actions>

### CodeQL, dependency-review, pip-audit e zizmor

O CodeQL analisa o código e os workflows; o dependency-review barra a dependência vulnerável que um PR acrescenta; o pip-audit confere o `uv.lock` inteiro no CI e toda semana, e o filtro `scripts/auditoria_severidade.py` só o deixa reprovar em severidade alta, crítica ou desconhecida (busca a severidade no OSV); o zizmor audita os workflows.

**Por que estes:** cada um cobre uma porta que o outro não vê, e todos são gratuitos em repositório público.

**Estudar:** SARIF, CVE contra GHSA e injeção de expressão em workflow.

**Docs:** <https://codeql.github.com/docs/>, <https://github.com/pypa/pip-audit> e <https://docs.zizmor.sh/>

### Dependabot

Propõe atualizações semanais de `uv` e de Actions e mensais do wrangler, em `hospedagem/`, com 7 dias de espera e agrupadas por minor e patch.

**Por que este:** já vem no GitHub e entende o `uv.lock`.

**Estudar:** `cooldown`, `groups` e a diferença entre atualização de versão e de segurança.

**Docs:** <https://docs.github.com/code-security/dependabot>

---

## O que não está na stack

- **Dependência de runtime:** o pacote usa só a biblioteca-padrão.
- **Motor de templates, framework de front-end e empacotador:** o HTML sai de t-strings, e os scripts vão ao ar como estão (ADR-1 e ADR-2 da spec 003).
- **Servidor de aplicação:** o site é uma pasta de arquivos prontos.
- **NVD, EPSS e OSV:** as fontes são o KEV e o GitHub Advisory Database; as outras acrescentariam pouco ao recorte do projeto.
- **Banco de dados:** os dados são públicos e cabem em arquivos; cada coleta parte do zero, sem cache (ADR-8 da spec 001).

---
feature: Fundação do projeto, com o portão de qualidade e a cadeia de suprimentos
status: concluído
date: 2026-11-30
related: []
origin: engenharia reversa
---

# 000 — Fundação — design

## Visão geral da abordagem

O centro é um **portão único**, com quatro passos (ruff, black, mypy e pytest), que roda sempre por `uv run`, com as versões do `uv.lock`: no hook de pre-commit, no job `Qualidade` do CI e à mão. (Hoje são cinco: o `ruff format` no lugar do black, PR #72, e o `node --test` no fim, PR #22.) Em volta dele, cada workflow de segurança cobre uma porta que os outros não veem: o que já está no lock, o que um pull request acrescenta, o código e os próprios workflows. O Dependabot propõe as subidas, e a `main` só aceita pull request com o portão verde.

O pacote nasce com uma função só, a que reconhece um identificador CVE. Ela dá ao portão código de verdade para conferir, e a coleta da spec 001 depende dela.

Como na spec de requisitos, o texto descreve a fundação como nasceu, no PR #1, e anota entre parênteses o que mudou depois.

## Layout de módulos e componentes

```text
.gitattributes                  fim de linha LF em todo texto
.gitignore
.python-version                 3.15
.githooks/pre-commit            o portão, em modo de conferência
.github/
  dependabot.yml                uv e github-actions
  workflows/
    ci.yml                      qualidade, seguranca (pip-audit) e workflows (zizmor)
    codeql.yml                  actions e python
    dependency-review.yml       a dependência que o PR acrescenta
    pip-audit.yml               a auditoria semanal do lock
  ISSUE_TEMPLATE/               bug_report.yml, feature_request.yml e config.yml
  pull_request_template.md
pyproject.toml                  metadados, grupo dev e configuração das ferramentas
uv.lock
falhaviva/
  __init__.py
  identificador.py              reconhece um identificador CVE
tests/
  test_identificador.py
  test_impessoalidade.py
  test_readmes.py
  test_workflows.py
docs/stack.md
specs/README.md
README.md, README.en.md, CLAUDE.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, LICENSE
```

## Modelo de dados

Nenhum: o modelo de dados nasce na spec 001.

## Componentes

### `falhaviva/identificador.py`

`eh_identificador_cve(texto: str) -> bool` compara o texto inteiro (`fullmatch`) com `CVE-[0-9]{4}-[0-9]{4,19}`. A classe `[0-9]` é explícita porque `\d` aceitaria dígitos de outros alfabetos (RF-09, ADR-10).

### `pyproject.toml` e `uv.lock`

- **Metadados (PEP 621):** `dependencies` vazia, `requires-python = ">=3.15"` e `version = "0.0.0"`, que só existe porque a norma a exige (RNF-04, RNF-05, ADR-1, ADR-2).
- **uv:** `package = false`, porque o projeto é importado da raiz e não instalado; `exclude-newer = "7 days"`; e `required-version = ">=0.13"`, para um uv antigo falhar com mensagem clara em vez de resolver sem a espera (RF-02, RNF-02, ADR-5).
- **ruff:** 100 colunas e as regras `E F I UP B SIM C4 RUF D D213 S`, que incluem as de segurança do flake8-bandit e as de docstring, no estilo Google.
- **mypy:** `strict`, com `warn_unreachable` e mais quatro códigos de erro, no pacote e nos testes. (Hoje também em `scripts/`, PR #68.)
- **pytest:** `strict`, `filterwarnings = ["error"]` e os 15 testes mais lentos no fim de cada rodada.
- **coverage:** mede linhas e ramos, sem meta numérica.

### `.githooks/pre-commit`

Script Bash com `set -euo pipefail` e uma função `passo`, que anuncia e roda cada verificação. Só confere: a formatação acontece durante a edição. É ligado uma vez por clone, com `core.hooksPath` (RF-01).

### `ci.yml`

Três jobs independentes, em pull request, em push na `main` e à mão:

- **`qualidade`:** `uv sync --locked` e os passos do hook, na mesma ordem (RF-03);
- **`seguranca`:** exporta o `uv.lock` com `uv export` e o audita com o `pip-audit`, por `uvx` (RF-04, ADR-8);
- **`workflows`:** roda o zizmor, por `uvx`, sobre `.github/workflows` (RF-06, ADR-9).

### `pip-audit.yml`

A mesma auditoria do job `seguranca`, às segundas-feiras, 9h em São Paulo, e à mão (RF-04, ADR-8).

### `codeql.yml`

Um job por linguagem, `actions` e `python`, sem build e com categoria própria, em pull request, em push na `main`, aos domingos e à mão. É o único job da fundação com uma permissão de escrita, `security-events`, para enviar os resultados (RF-06, RNF-01, ADR-6).

### `dependency-review.yml`

Em pull request para a `main`, falha com severidade alta ou crítica nos três escopos do grafo. O padrão da Action é só `runtime`, e as ferramentas de desenvolvimento também rodam no CI (RF-05, ADR-7).

### `dependabot.yml`

Dois blocos, `uv` e `github-actions`, aos domingos, 9h em São Paulo: espera de 7 dias, um pull request para as subidas de minor e patch, uma major por pull request e limite de 5 abertos. As correções de segurança são do próprio repositório e ignoram a espera (RF-07, RNF-02).

### Configuração do repositório

Fica fora dos arquivos, no GitHub (RF-08):

- **regra `proteger-main`**, na branch padrão: pull request obrigatório, histórico linear, check `Qualidade` obrigatório, sem push forçado nem exclusão;
- **segurança:** relato privado, alertas e correções do Dependabot, secret scanning e push protection;
- **Actions:** `sha_pinning_required` ligado, token só de leitura e sem aprovar pull request;
- **merge:** só por squash, com a branch apagada depois.

### Comunidade e documentação

- **`SECURITY.md`:** só a `main` recebe correção; relato privado, com confirmação em até 7 dias, primeira avaliação em até 14 e divulgação coordenada em até 90 (RF-10).
- **`CONTRIBUTING.md`:** as convenções e a seção "Mudando um workflow" (RF-10, RNF-01).
- **Formulários de issue:** bug e ideia. O relato de vulnerabilidade não tem link próprio, porque o GitHub já o mostra no seletor e ele apareceria duplicado (RF-10).
- **READMEs, `docs/stack.md`, `CLAUDE.md` e `specs/README.md`:** RF-11 e RF-12.

## Interfaces

- **Comandos de quem contribui:** `uv sync`, `git config core.hooksPath .githooks` e os do portão, no README e no `CLAUDE.md`.
- **Nome do check:** `Qualidade` é contrato com a regra da `main`. Renomear o job deixa todo pull request à espera de um check que não roda.
- **Função pública:** `eh_identificador_cve(texto: str) -> bool`.

## ADRs

### ADR-1 — Uma versão só de Python, a estável mais nova

**Decisão.** O projeto roda só no Python 3.15.
**Alternativas.** Um piso mais antigo, com uma matriz de versões no CI.
**Porquê.** É uma aplicação: ninguém a instala como pacote, e ela roda no CI do próprio projeto. Um piso mais antigo só limitaria a sintaxe.
**Trade-off.** Quem contribui precisa do 3.15, que o uv instala sozinho.

### ADR-2 — Projeto sem versão numerada

**Decisão.** Não há tag, release nem `CHANGELOG`; o `version` fica em `0.0.0`.
**Alternativas.** Versões numeradas, com tag e release.
**Porquê.** Nada é publicado como pacote nem como release, e a `main` é a única versão que recebe correção.
**Trade-off.** Um relato de problema cita o commit, e não uma versão.

### ADR-3 — uv para o ambiente e o lock

**Decisão.** O uv resolve, trava e roda tudo.
**Alternativas.** Poetry, PDM e `pip` puro.
**Porquê.** Usa o `pyproject.toml` padrão (PEP 621), com lockfile e sem plugin.
**Trade-off.** O uv é o único pré-requisito que quem contribui instala à parte.

### ADR-4 — ruff no lint e black na formatação

**Decisão.** O ruff faz o lint, com as regras de segurança e de docstring, e o black formata. (Hoje o ruff faz os dois, com o Markdown fora da formatação, PR #72: uma ferramenta e uma configuração em vez de duas.)
**Alternativas.** flake8, isort e bandit separados.
**Porquê.** As ferramentas separadas dariam o mesmo resultado com mais configuração, e o black é estável, com poucas opções a decidir.
**Trade-off.** Duas ferramentas com a largura de linha e a versão de Python declaradas em dobro, o que a troca posterior eliminou.

### ADR-5 — Versão nova espera 7 dias em toda porta de entrada

**Decisão.** A mesma espera vale no `uv lock`, nas ferramentas por `uvx` e no Dependabot, e o `setup-uv` instala com `version: latest-known`.
**Alternativas.** Aceitar a versão no dia em que sai; no `setup-uv`, o padrão, que é o uv mais novo do dia.
**Porquê.** Uma versão sequestrada costuma ser retirada antes de completar uma semana. Com `latest-known`, o uv é um que a Action fixada por SHA já conhece, com checksum, e sobe junto com ela.
**Trade-off.** Uma correção comum chega uma semana depois. A de segurança entra por `exclude-newer-package`, um pacote por vez.

### ADR-6 — CodeQL num workflow do repositório

**Decisão.** O CodeQL roda de um workflow versionado.
**Alternativas.** O "default setup" do GitHub, ligado nas configurações.
**Porquê.** O default setup roda num rótulo de runner que o repositório não controla, e os runs dele não podem ser reexecutados.
**Trade-off.** Um workflow a mais para manter.

### ADR-7 — Revisão de dependências fora dos checks obrigatórios

**Decisão.** O `dependency-review` roda em todo pull request para a `main`, mas não é obrigatório.
**Alternativas.** Exigi-lo, como o `Qualidade`.
**Porquê.** Uma CVE publicada depois de o pull request abrir não pode travar o pull request que a corrige.
**Trade-off.** Um pull request pode entrar com esse check vermelho, e quem revisa precisa olhá-lo.

### ADR-8 — Auditar o lock inteiro, no CI e toda semana

**Decisão.** O `pip-audit` confere o `uv.lock` exportado, com `--no-deps`, no CI e num workflow semanal.
**Alternativas.** Auditar só no CI; contar só com os pull requests de correção do Dependabot.
**Porquê.** O CI só roda em pull request e em push, e o Dependabot nem sempre abre a correção: uma CVE publicada depois do último pull request passaria despercebida. Sem `--no-deps`, o pip-audit resolveria de novo e auditaria um conjunto que não é o do lock.
**Trade-off.** O GitHub desliga um workflow agendado depois de 60 dias sem atividade no repositório. E, como nasceu, qualquer aviso reprovava, inclusive um baixo cuja correção ainda estivesse na espera de 7 dias; por isso a severidade passou a decidir (PR #68).

### ADR-9 — zizmor com o resultado no log

**Decisão.** Um achado de qualquer severidade reprova o job, e o resultado sai no log. O zizmor recebe o token de leitura do run.
**Alternativas.** Enviar os achados ao code scanning; rodar sem o token, no modo offline.
**Porquê.** O log não depende do code scanning e funciona também em repositório privado. O token liga as auditorias online, como a da Action com vulnerabilidade conhecida.
**Trade-off.** O achado não vira alerta na aba de segurança, e o job depende da API do GitHub.

### ADR-10 — Identificador externo recusado, nunca corrigido

**Decisão.** O que não tem por inteiro a forma de um CVE é recusado.
**Alternativas.** Limpar ou converter o texto (tirar espaços, passar a maiúsculas) antes de aceitar.
**Porquê.** O identificador vem de fonte externa e vira nome de arquivo, endereço de página e parâmetro de consulta.
**Trade-off.** Uma variação inofensiva da fonte, como um espaço sobrando, também é recusada.

### ADR-11 — Documentos conferidos por teste

**Decisão.** A paridade dos READMEs e a impessoalidade dos arquivos versionados são testes da suíte, dentro do portão.
**Alternativas.** Deixar a conferência para a revisão de cada pull request.
**Porquê.** Tradução deriva: uma seção que ninguém levou ao inglês deixa quem lê essa versão com um retrato antigo do projeto. E um comando ou um caminho que só existe na máquina do mantenedor não serve a quem clonou.
**Trade-off.** O teste compara a estrutura dos READMEs, nunca o texto: uma tradução errada com a mesma forma passa.

## Impacto no código existente

Nenhum: o repositório só tinha a licença e um README mínimo.

## Estratégia de testes

**Pontos de encaixe:**

| Onde o teste observa             | O que pega                                                                          | O que deixa passar                       |
| -------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------- |
| `eh_identificador_cve`           | forma aceita a mais ou a menos, nas duas pontas da sequência                        | um CVE bem formado que não existe        |
| o texto dos dois READMEs         | título, tabela, link de troca ou arquivo linkado que falta                          | tradução errada com a mesma estrutura    |
| os arquivos do `git ls-files`    | nome do mantenedor, comando ou caminho da máquina dele                              | uma forma que os padrões não conhecem    |
| o texto de `.github/workflows/`  | versão do uv, escopos da revisão de dependências e regra de cancelamento            | o comportamento do GitHub ao executá-los |

- **Isolamento:** nada fala com a rede. Os workflows são lidos como texto, sem biblioteca de YAML, e nenhum é executado.
- **Controle positivo:** todo teste que espera "nenhum achado" confere antes que a varredura encontrou o que percorrer. Os padrões da impessoalidade têm testes próprios, um caso por comando e por forma de caminho, e cada um também confere o que deve poupar.
- **Fora da suíte:** os pins e as permissões são conferidos pelo zizmor, no CI, e a configuração do repositório, por consulta à API do GitHub.

(Hoje `tests/test_workflows.py` confere também o runner e o prazo de cada job, a espera de 7 dias em todo lugar, PR #32, e o filtro de severidade, PR #68.)

## Notas de implementação

- **Suíte:** 59 testes em 0,55 s, com 100% de linhas e ramos do pacote: 17 do identificador, 33 da impessoalidade, 6 dos READMEs e 3 dos workflows. Números conferidos de novo num clone do commit do PR #1, com `uv sync --locked`.
- **Testes vistos falhando (16 quebras, desfeitas depois):** 7 no identificador (`match` no lugar de `fullmatch`, `\d` no ano e na sequência, e os limites da sequência), 3 nos READMEs, 3 nos workflows (versão do uv, escopos e concorrência) e 3 na impessoalidade.
- **Primeiro CI:** os 7 checks do PR #1 passaram, e também o CI e o CodeQL do commit do merge.
- **Auditoria semanal:** as execuções agendadas de 08/12/2026 e 15/12/2026 passaram.
- **Configuração do repositório:** conferida pela API do GitHub em 17/12/2026, com tudo o que o RF-08 descreve.

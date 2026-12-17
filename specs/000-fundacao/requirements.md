---
feature: Fundação do projeto, com o portão de qualidade e a cadeia de suprimentos
status: concluído
date: 2026-11-30
related: []
origin: engenharia reversa
---

# 000 — Fundação

## Contexto e problema

O FalhaViva lê dados de fontes externas e os transforma em páginas. Antes da primeira coleta, o repositório precisava de um lugar seguro para esse código entrar: um portão que rodasse igual na máquina e no CI, dependências travadas, workflows sem permissão de sobra e uma `main` que só mudasse por pull request verde.

A fundação entrou no [PR #1](https://github.com/ryanvmorais/falhaviva/pull/1), em 30/11/2026, antes da [spec 001](../001-coleta-e-classificacao/requirements.md). Esta spec foi escrita depois, a partir do código, dos testes e da configuração do repositório, e por isso leva o número 000. Ela descreve a fundação **como nasceu**; o que mudou desde então aparece ao lado, entre parênteses, com o número do PR.

## Objetivos

- Um portão de qualidade único, com a mesma sequência no hook de pre-commit e no CI.
- Um ambiente reproduzível, a partir de um lock versionado.
- A cadeia de suprimentos protegida desde o primeiro PR: Actions fixadas por SHA, permissões mínimas, espera de 7 dias para versão nova e auditorias de dependências, de código e de workflows.
- Uma `main` que só muda por pull request, com o portão verde.
- A conferência do identificador CVE pronta antes da coleta que depende dela.
- A documentação e os arquivos de comunidade no lugar, com testes que os conferem.

## Não-objetivos

- A coleta, a classificação e o modelo de dados, que são da spec 001.
- As páginas e a publicação do site, que são das specs 003 e 004.
- Pacote publicado, versão numerada e release: o projeto é uma aplicação.
- Suporte a mais de uma versão de Python.

## Personas

- **Quem contribui:** quero criar o ambiente e rodar o portão com poucos comandos, para saber antes do pull request se a mudança passa no CI.
- **Quem mantém o projeto:** quero que uma dependência, uma Action ou um workflow inseguro reprove sozinho, para não depender de alguém reparar nele na revisão.
- **Quem encontra um problema:** quero saber onde relatar um erro e onde relatar, em privado, uma vulnerabilidade.

## Requisitos funcionais

### Portão e ambiente

### RF-01 — Rodar o portão antes de cada commit

- **Given** um clone com o hook ligado (`git config core.hooksPath .githooks`)
  **When** um commit é feito
  **Then** rodam, nesta ordem, `ruff check`, `black --check`, `mypy` e `pytest` com cobertura, e o primeiro passo que falha aborta o commit. (Hoje a formatação é do `ruff format --check`, PR #72, e a sequência termina em `node --test`, PR #22.)
- **Given** um arquivo fora da formatação
  **When** o hook roda
  **Then** ele reprova e não altera o arquivo.

### RF-02 — Reproduzir o ambiente a partir do lock

- **Given** um clone novo, com o uv instalado
  **When** se roda `uv sync`
  **Then** o ambiente sai do `uv.lock`, com as ferramentas do grupo `dev` e a versão de Python do `.python-version`.
- **Given** um `uv.lock` que não corresponde ao `pyproject.toml`
  **When** o CI instala com `uv sync --locked`
  **Then** o job falha antes de qualquer verificação.

### RF-03 — Rodar o mesmo portão no CI

- **Given** um pull request, um push na `main` ou um disparo manual
  **When** o workflow de CI roda
  **Then** o job `Qualidade` executa a sequência do RF-01, na mesma ordem.

### Segurança

### RF-04 — Auditar as dependências travadas

- **Given** um pull request, um push na `main` ou um disparo manual
  **When** o CI roda
  **Then** o `uv.lock` inteiro, com as ferramentas de desenvolvimento, é conferido contra as vulnerabilidades conhecidas, e uma encontrada reprova o job. (Hoje só reprova a de severidade alta, crítica ou desconhecida; baixa e moderada saem no log, PR #68.)
- **Given** uma vulnerabilidade publicada quando não há pull request aberto
  **When** chega a segunda-feira
  **Then** a auditoria agendada confere o mesmo lock, com o mesmo critério.

### RF-05 — Barrar a dependência vulnerável que um pull request acrescenta

- **Given** um pull request que acrescenta ou sobe uma dependência com vulnerabilidade alta ou crítica, em qualquer escopo do grafo
  **When** a revisão de dependências roda
  **Then** o check falha.
- **Given** uma vulnerabilidade publicada depois de um pull request abrir
  **When** esse check falha
  **Then** ele não impede o merge, porque não é obrigatório na `main`.

### RF-06 — Analisar o código e os workflows

- **Given** um pull request para a `main`, um push nela, o domingo ou um disparo manual
  **When** o CodeQL roda
  **Then** os workflows e o Python são analisados, cada um na própria categoria, e os alertas vão para a aba de segurança. (Hoje também os scripts das páginas, PR #22.)
- **Given** um workflow com uma Action sem SHA, uma permissão a mais ou uma expressão injetável
  **When** o CI roda
  **Then** o zizmor aponta o achado e reprova o job.

### RF-07 — Manter as dependências e as Actions em dia

- **Given** o Dependabot ligado
  **When** chega o domingo
  **Then** ele propõe as subidas dos pacotes do `uv.lock` e das Actions, com as de minor e patch num pull request só por ecossistema e sem versão publicada há menos de 7 dias. (Hoje também as do npm, uma vez por mês, PR #32.)

### RF-08 — Proteger a `main`

- **Given** o repositório no GitHub
  **When** alguém tenta mudar a `main`
  **Then** a mudança só entra por pull request, com histórico linear e o check `Qualidade` verde, sem push forçado nem exclusão da branch.
- **Given** a configuração do repositório
  **When** ela é consultada
  **Then** estão ligados o relato privado de vulnerabilidade, os alertas e as correções de segurança do Dependabot, o secret scanning com push protection e a exigência de Actions por SHA completo; o token do Actions é só de leitura e não aprova pull request; e o merge é só por squash, com a branch apagada depois.

### Código e documentos

### RF-09 — Reconhecer um identificador CVE em forma fechada

- **Given** um texto que é, por inteiro, `CVE-`, quatro dígitos, hífen e de 4 a 19 dígitos
  **When** ele é conferido
  **Then** é aceito.
- **Given** um texto com minúsculas, com algo antes ou depois, com uma quantidade errada de dígitos ou com dígitos de outro alfabeto
  **When** ele é conferido
  **Then** é recusado, sem limpeza nem conversão.

(Hoje o módulo reconhece também os identificadores do GHSA e da CWE, PR #2, e o de medição, PR #18.)

### RF-10 — Oferecer os arquivos de comunidade

- **Given** alguém que quer relatar, propor ou contribuir
  **When** abre o repositório
  **Then** encontra a política de segurança (o que recebe correção, o relato privado, os prazos, a divulgação e o escopo), o Código de Conduta, o guia de contribuição com as regras para mudar um workflow, os formulários de bug e de ideia, sem issue em branco, e o modelo de pull request.

### RF-11 — Documentar nos dois idiomas, com a mesma estrutura

- **Given** o `README.md` e o `README.en.md`
  **When** a suíte roda
  **Then** os dois têm os títulos dos mesmos níveis na mesma ordem, as tabelas do mesmo tamanho, o link para o outro nas primeiras linhas e só links relativos para arquivos que existem.

### RF-12 — Explicar a stack e orientar quem edita

- **Given** quem chega ao código
  **When** procura o porquê de uma ferramenta ou uma regra do repositório
  **Then** encontra em `docs/stack.md` o que cada uma faz e por que foi escolhida, no `CLAUDE.md` os comandos, a arquitetura e o que não pode regredir, e em `specs/README.md` as convenções das specs.

### RF-13 — Escrever o que é versionado para quem clonou

- **Given** os arquivos versionados
  **When** a suíte roda num clone
  **Then** ela falha se algum citar o mantenedor pelo nome fora da autoria e da licença, se o `CLAUDE.md` ou uma spec depender de um comando que só existe na máquina dele, ou se algum trouxer um caminho dessa máquina. (Hoje também se apontar para uma nota que não está no repositório, PR #70.)
- **Given** um arquivo de código-fonte baixado sem o `.git`
  **When** a suíte roda
  **Then** as varreduras são puladas; dentro de um clone, um `git` que falha é falha, nunca pulo.

### Testes

### RF-14 — Manter uma suíte sem rede que guarde a fundação

- **Given** a suíte
  **When** ela roda
  **Then** nenhum teste fala com a rede nem espera de verdade, um aviso vira falha, e estão cobertos o identificador (RF-09), os READMEs (RF-11), a impessoalidade (RF-13) e o que os workflows prometem e o zizmor não confere (RF-05, RNF-02 e RNF-03).
- **Given** um teste novo ou mudado
  **When** ele entra no repositório
  **Then** ele foi visto falhando uma vez, e o pull request diz o que foi quebrado.

## Requisitos não funcionais

### RNF-01 — Workflows com o mínimo de poder

Todo `uses:` é fixado por SHA completo, com a versão num comentário; o `permissions:` do topo é só de leitura, e cada job declara só o que usa; o token do GitHub não fica no disco depois do checkout; todo job tem `timeout-minutes:` e todo workflow tem `concurrency:`; o runner é `ubuntu-26.04`, nunca `ubuntu-latest`. O zizmor do RF-06 passa sem achado.

### RNF-02 — Espera de 7 dias para versão nova

Uma versão publicada há menos de 7 dias não entra pelo `uv lock`, pelas ferramentas que o CI roda com `uvx` nem pelo Dependabot, e o uv do CI é um que a Action fixada já conhece, com checksum. Uma correção de segurança mais nova entra por exceção, só para o pacote dela.

### RNF-03 — Nenhum commit da `main` sem conferência

Um run do CI ou do CodeQL só é cancelado por outro do mesmo pull request.

### RNF-04 — Nenhuma dependência de runtime

O pacote usa só a biblioteca-padrão: `dependencies` é uma lista vazia.

### RNF-05 — Uma versão só de Python

O `.python-version`, o `requires-python`, o ruff, o black e o mypy apontam para a 3.15. (Hoje sem o black, PR #72.)

### RNF-06 — Português no código e nos documentos

Código, comentários, commits e documentação em português. São exceções as palavras da linguagem, os nomes impostos por ferramentas, os termos técnicos sem tradução natural, o `README.en.md` e o Código de Conduta, que é o texto original do Contributor Covenant 3.0.

## Perguntas em aberto

Nenhuma.

## Decisões resolvidas

1. A fundação é a spec 000, escrita depois das outras, que não mudam de número.
2. O texto descreve a fundação como ela nasceu, e cada mudança posterior é anotada ao lado, com o PR.
3. O código sai sob Apache-2.0, e os dados seguem a licença de cada fonte.

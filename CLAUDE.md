# CLAUDE.md

Orientação para o Claude Code (claude.ai/code) ao trabalhar neste repositório.

## Visão geral

O FalhaViva é um painel das vulnerabilidades (CVEs) que já estão sendo exploradas e atingem quem programa, em português e em inglês. O pacote `falhaviva/` cuida da coleta, da classificação e da explicação dos dados públicos e produz um modelo de dados independente da página; `falhaviva/paginas/` gera o site estático a partir dele, em português e em inglês. O workflow `publicar.yml` o põe no ar, na Cloudflare, duas vezes por dia e a cada mudança no que vai ao ar; `falhaviva/publicacao/` compara e confere o site no ar. O disparo de reserva, um Worker com relógio em `hospedagem/reserva/`, pede uma publicação quando a coleta no ar passa de 13 horas. O projeto não escaneia sistemas de ninguém.

## Comandos

```bash
# Cria ou atualiza o ambiente a partir do pyproject.toml + uv.lock (inclui o grupo dev)
uv sync

# Liga o hook de pre-commit versionado (uma vez por clone)
git config core.hooksPath .githooks

# O portão de qualidade, na mesma ordem do hook e do CI
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov
node --test "tests/js/*.test.js"

# Formata o que você mudou (o portão só confere)
uv run ruff format .

# Um arquivo de teste, depois um teste só
uv run pytest tests/test_identificador.py
uv run pytest tests/test_identificador.py::test_aceita_a_forma_oficial

# Coleta os dados e grava o modelo (precisa do GITHUB_TOKEN; a pasta tem de existir)
mkdir -p dados
uv run python -m falhaviva coletar --saida dados/modelo.json

# Gera o site a partir do modelo, sem rede (com GA_MEASUREMENT_ID, com medição)
uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site

# Serve o site gerado: os endereços partem da raiz, e abrir o arquivo direto não funciona
uv run python -m http.server 8000 --bind 127.0.0.1 -d site

# Compara o site gerado com o que está no ar (usa a rede, sem token)
uv run python -m falhaviva comparar --site site

# Confere se o que está no ar é o site gerado (usa a rede, sem token)
uv run python -m falhaviva conferir --site site

# Auditoria dos workflows, como o job `workflows` do CI
uvx --exclude-newer "7 days" zizmor .github/workflows

# Sobe um pacote no lock (o cooldown de 7 dias do [tool.uv] vale aqui também)
uv lock --upgrade-package <pacote>
```

A coleta lê uma variável de ambiente, `GITHUB_TOKEN`: um token de leitura do GitHub. Ela consulta a rede de verdade por alguns minutos e gasta uma consulta da cota por CVE do período; a suíte de testes não precisa dela nem do token. A geração lê `GA_MEASUREMENT_ID`, o identificador do Google Analytics 4: ausente ou vazia, o site sai sem medição e sem banner.

## Arquitetura

O que faz cada arquivo, um a um, está em [docs/referencia/arquitetura.md](docs/referencia/arquitetura.md).

```text
.githooks/          o portão local: a mesma sequência do job `qualidade` do CI
.github/            Dependabot, os limites do Lighthouse e os workflows (CI, CodeQL, publicação)
falhaviva/          coleta, classificação, explicação e o modelo de dados
  textos/           glossário, textos das páginas e resumos, em TOML
  paginas/          o site estático, gerado a partir do modelo
    estaticos/      estilos, scripts, ícone e fontes
  publicacao/       a comparação com o site no ar e a conferência dele
hospedagem/         o wrangler, com lock próprio, e a configuração do envio
  reserva/          o disparo de reserva: um Worker só com relógio, que pede a publicação
dados/              destino sugerido da coleta, fora do git (gerado)
site/               destino sugerido da geração, fora do git (gerado)
tests/              a suíte do pytest; em tests/js/, a do `node --test`
specs/              convenções e specs (requirements, design, tasks)
docs/               a publicação, a stack, a referência da arquitetura e as imagens do README
```

### Vai mexer em… leia antes

| Vai mexer em…                  | Leia antes                                                                                   |
| ------------------------------ | -------------------------------------------------------------------------------------------- |
| um workflow                    | a seção "Mudando um workflow" do [CONTRIBUTING.md](CONTRIBUTING.md)                          |
| a publicação ou a hospedagem   | [docs/publicacao.md](docs/publicacao.md)                                                     |
| uma ferramenta ou uma versão   | [docs/stack.md](docs/stack.md)                                                               |
| um texto sobre vulnerabilidade | a seção "Convenções" do [CONTRIBUTING.md](CONTRIBUTING.md)                                   |
| um módulo ou uma pasta         | [docs/referencia/arquitetura.md](docs/referencia/arquitetura.md)                             |
| uma regra do mapa              | a seção "Propondo uma regra do mapa" do [CONTRIBUTING.md](CONTRIBUTING.md)                   |
| a coleta ou a classificação    | o [design da spec 001](specs/001-coleta-e-classificacao/design.md), com os ADRs e os desvios |
| um resumo ou um verbete        | a seção "Propondo um resumo ou um verbete" do [CONTRIBUTING.md](CONTRIBUTING.md)             |
| a explicação ou a ação         | o [design da spec 002](specs/002-explicacoes/design.md), com os ADRs e os desvios            |
| um texto das páginas           | a seção "Propondo um texto da interface" do [CONTRIBUTING.md](CONTRIBUTING.md)               |
| uma página ou um script        | o [design da spec 003](specs/003-paginas/design.md), com os ADRs e os desvios                |
| o aviso de dado parado         | o [design da spec 004](specs/004-publicacao-agendada/design.md), com os ADRs e os desvios    |
| o disparo de reserva           | o [design da spec 006](specs/006-disparo-de-reserva/design.md), com os ADRs e os desvios     |
| as fontes das páginas          | o [LEIAME das fontes](falhaviva/paginas/estaticos/fontes/LEIAME.md)                          |

### Não regredir

- ⚠️ Dado de fonte externa que vira nome de arquivo, endereço ou consulta passa antes por conferência de forma fechada (`eh_identificador_cve`), sem limpeza nem conversão.
- ⚠️ Campo de fonte fora da forma é **recusado** e derruba a coleta: nunca cortar, limpar, pular o item nem gravar modelo parcial.
- ⚠️ A rede só sai por `rede.py`, com o abridor montado à mão: `urlopen` e `build_opener` seguem redirecionamento, proxy e `file:`. Cada saída tem o endereço fixo, e só o `Cliente` leva o token.
- ⚠️ O token fica fora do `repr`, das mensagens e do relatório, e a exceção da rede vira `ErroDeColeta` **sem encadear** a original.
- ⚠️ Referência externa de aviso do GHSA não entra no modelo: pode apontar para código de exploração.
- ⚠️ A data inicial da cobertura é fixa, nunca uma janela móvel.
- ⚠️ Os códigos de `tecnologias.py`, os de `Acao` e os dos verbetes são estáveis: renomear um quebra quem lê o modelo.
- ⚠️ Texto fora da forma derruba a coleta **antes da rede**; texto que falta é pendência do relatório e nunca a impede.
- ⚠️ Nenhum texto é gerado nem traduzido na coleta, e nenhum verbete copia ou traduz a lista CWE.
- ⚠️ Todo verbete tem o inglês: sem ele, o `/en/` inteiro sai do site, e a comparação para a publicação.
- ⚠️ A impressão de um resumo só muda depois de o resumo ser relido contra a descrição nova: é ela que descarta o que ficou em desacordo com a fonte.
- ⚠️ A marca `maliciosa` vale mesmo com o resumo descartado: sem ela, a ação de uma versão maliciosa viraria `atualizar` ou `aviso`.
- ⚠️ `falhaviva/textos/` não leva `__init__.py`: viraria um pacote e esconderia o módulo `textos.py`.
- ⚠️ HTML e XML só saem das t-strings de `marcacao.py`, que escapam todo valor e, no HTML, recusam atributo de evento, `style` e `srcdoc`: nunca montar marcação com `str`, nem pôr dado de fonte num `Marcado` à mão.
- ⚠️ Nada inline (script, `<style>`, `style=`, `on…=`) e nenhum recurso de fora: `conferencia.py` recusa o site inteiro.
- ⚠️ `preparo.js` é síncrono e repete a leitura de `escolha.js` de propósito: os dois mudam juntos, e um teste compara as respostas.
- ⚠️ `sem_palavra_sozinha` (`interface.py`) e `semPalavraSozinha` (`escolha.js`) são a mesma regra, para o texto da página e o que o script monta: mudam juntas, com os mesmos casos nos dois testes.
- ⚠️ O aviso de dado parado é calculado no navegador, do `data-coleta`: existe para quando a publicação parou, e não pode depender dela.
- ⚠️ A escolha é aplicada por CSS, com uma regra por tecnologia em `estilo.css`: sem script, a página mostra tudo.
- ⚠️ A frase que o leitor de tela anuncia muda dois quadros depois do filtro (`depoisDeFiltrar`): no mesmo quadro, o NVDA não a anuncia.
- ⚠️ Com o banner aberto, a página reserva no pé a altura dele: sem isso, o Tab leva o foco para trás do cartão.
- ⚠️ Os scripts não têm texto: ele vem da página, em `data-*`, já no idioma.
- ⚠️ O menu do celular é um `<details>`, que abre e fecha sem script, e o véu nasce do `<summary>`: `menu.js` só fecha, e ouve o clique no documento, nunca no `<details>` (o NVDA leria "clicável"). As regras do ícone ficam presas a `.menu-botao`, porque `traco` também é classe do registro.
- ⚠️ O `gerar` só substitui uma pasta vazia ou com `.falhaviva`: sem essa conferência, ele apagaria o que não é do projeto.
- ⚠️ Os estáticos ficam em `/estaticos/<impressão>/`: com um endereço fixo, uma página nova usaria um script velho.
- ⚠️ Mapa do site que não pôde ser lido, cortado ou sem nenhuma falha **para** a publicação: nunca é lido como um site vazio. Dele só sai o endereço conferido por inteiro.
- ⚠️ A conferência do site no ar nunca repete um corpo nem um cabeçalho recebido, e só um corpo diferente, um erro do servidor (500 ou mais), um 404 onde se esperava outro código (página nova que ainda não chegou) ou uma visita que falha é pedido de novo: outro código errado reprova na hora.
- ⚠️ A credencial da hospedagem só existe nos dois passos que enviam, o site e o disparo: nunca no `env:` de um job, nem num passo que instala.
- ⚠️ O disparo de reserva lê o momento da coleta só no `<head>`: no corpo há descrições das fontes, e uma com o texto da marca o pararia.
- ⚠️ O token do disparo (`TOKEN_DO_DISPARO`) é um segredo do Worker e não aparece em workflow nenhum: um teste confere.
- ⚠️ O pedido do disparo tem o corpo fixo, sem `inputs`: a comparação com o que está no ar nunca é pulada por ele.
- ⚠️ Os caminhos do filtro de `push` do `publicar.yml` e os do passo da ponta são a mesma lista, e o portão dele é o do CI, passo a passo: um teste confere.
- ⚠️ A linha `::warning` do `coletar --anotar` só leva textos fixos e contagens: é um comando do GitHub Actions, e um dado de fonte seria parte dele.
- ⚠️ O `gtag.js` só é pedido depois do aceite, e toda recusa liga a chave `ga-disable-<identificador>`: só com o consentimento negado, o script já carregado ainda envia.
- ⚠️ O cookie `cookies-accepted` e os valores dele valem em todo o domínio-pai: não renomear.
- ⚠️ Linha do relatório com dado de fonte passa por `_linha`: o log do GitHub Actions lê `::` e `##[` como comando.
- ⚠️ Toda Action fixada por **SHA completo** com `# vX.Y.Z`: o repositório exige (`sha_pinning_required`), e um `uses:` por tag faz o workflow falhar.
- ⚠️ Runner sempre `ubuntu-26.04`, nunca `ubuntu-latest`.
- ⚠️ `permissions:` de leitura no topo; cada job declara só o que usa.
- ⚠️ Todo `setup-uv` com `version: latest-known`: sem ele, a Action instala o uv mais novo do dia, fora da espera de 7 dias.
- ⚠️ O nome do job `Qualidade` é check obrigatório da `main`: renomeá-lo trava todo PR.
- ⚠️ O `dependency-review` **não** é check obrigatório, de propósito: uma CVE publicada depois de o PR abrir não pode travar o PR que a corrige.
- ⚠️ O `[tool.uv] exclude-newer = "7 days"` e o `--exclude-newer "7 days"` dos `uvx` são o cooldown contra versão sequestrada; não os tire para "pegar a versão de hoje" (correção de segurança entra por `exclude-newer-package`).

## Convenções

- **Idioma:** projeto educativo em português. Código, identificadores, comentários, docstrings, commits, branches e documentação em **português**. Exceções: keywords, nomes impostos por ferramenta (`test_` do pytest, dunders), termos técnicos sem tradução natural (API, CVE, CI, SHA, lock) e as seções das docstrings no padrão Google (`Args:`, `Returns:`, `Raises:`), que o ruff confere.
- **README bilíngue:** `README.md` em português e `README.en.md`, a tradução fiel, mudam no mesmo commit.
- **Formatação:** `ruff format`, 100 colunas (o Markdown fica fora). O hook e o CI só conferem.
- **Docstrings:** estilo Google, resumo na linha seguinte ao `"""` (D213).
- **Tipos:** mypy strict em `falhaviva/` e `tests/`; um `# type: ignore` só com o código do erro.
- **Commits:** Conventional Commits; os PRs entram por squash.
- **Versão:** o projeto não tem versão numerada nem tag; o `version` do `pyproject.toml` existe só porque a PEP 621 o exige.
- **Python:** uma versão só, a 3.15 (`.python-version`, `requires-python`, ruff e mypy andam juntos).

## Testes

- Todo teste novo ou mudado é **visto falhando uma vez** antes do commit: quebre a linha que ele protege, rode, desfaça. O PR diz o que foi quebrado.
- Teste negativo ("não acontece X") vem com o controle positivo e confere que o caminho rodou.
- Nenhum teste fala com a rede real, e nenhum espera de verdade (sleep, backoff, timeout).
- `filterwarnings = ["error"]`: um aviso vira falha; uma exceção pontual vem com o motivo.
- Cobertura é medida (com ramos), sem meta numérica.

## Specs

Funcionalidade nova nasce como spec em [specs/](specs/) (requirements → design → tasks) antes do código; as convenções estão em [specs/README.md](specs/README.md).

**Issue, PR ou spec, conforme o tamanho da mudança:**

- **Simples** (escopo evidente pelo diff, sem decisão a discutir: texto, docs, dependência, CI,
  correção pontual): direto num PR.
- **Complexa** (pede contexto, tem mais de uma solução, muda comportamento visível ou cabe em mais
  de um PR): uma issue antes, e o PR a fecha com `Closes #N`.
- **Grande** (funcionalidade nova, arquitetura, contrato público, migração): uma spec em `specs/`
  (requirements → design → tasks, cada fase aprovada antes da seguinte), acompanhada por uma issue.

Na dúvida, o nível de cima.

## Dependências

- Nenhuma dependência de runtime: só a biblioteca-padrão.
- As ferramentas ficam em `[dependency-groups] dev` só com piso (`>=`); o `uv.lock` trava o grafo.
- As ferramentas de linha de comando do CI (pip-audit, zizmor) rodam por `uvx`, fora do lock, com o mesmo cooldown. O relatório do pip-audit passa por `scripts/auditoria_severidade.py`, que só reprova em severidade alta, crítica ou desconhecida (a que justifica furar a espera de 7 dias); baixa e moderada saem no log.

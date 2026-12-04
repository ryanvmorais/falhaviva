# Como o site é publicado

O site é uma pasta de arquivos prontos, sem servidor, enviada à Cloudflare (Workers Static Assets) pelo workflow [`publicar.yml`](../.github/workflows/publicar.yml). Cada execução coleta os dados de novo: nada passa de uma para outra. O porquê de cada escolha está no [design da spec 004](../specs/004-publicacao-agendada/design.md).

## O que dispara

| Gatilho      | Quando                                                                                            |
| ------------ | ------------------------------------------------------------------------------------------------- |
| Agendamento  | 5h17 e 17h17 de Brasília; o agendador do GitHub pode atrasar                                      |
| Push na main | quando muda o que vai ao ar: `falhaviva/`, `hospedagem/`, `.python-version` ou o próprio workflow |
| À mão        | na `main`, com a opção `sem-comparacao` (desmarcada, por padrão)                                  |
| Reserva      | quando a coleta no ar passou de 13 horas; pedido pelo [disparo de reserva](#o-disparo-de-reserva) |

Só há uma publicação por vez, e nenhuma é interrompida. Das que esperam, o GitHub guarda a mais nova. Pull request, fork e outra branch não publicam.

O GitHub desliga o agendamento de um repositório público depois de 60 dias sem atividade. Quando a atualização para, cada página passa a avisar o leitor, 48 horas depois da última coleta. Com o Actions fora do ar, o site pode ser [publicado pela máquina](#publicar-pela-máquina).

## O que cada passo confere

| Passo                              | O que confere                                                                                   | Se falhar                                    |
| ---------------------------------- | ----------------------------------------------------------------------------------------------- | -------------------------------------------- |
| Portão de qualidade                | o mesmo do CI, no commit que vai ao ar                                                          | para antes de coletar                        |
| Confere o identificador da medição | que `GA_MEASUREMENT_ID` existe e tem a forma                                                    | para antes de coletar                        |
| Coleta                             | cada campo das fontes e cada texto do projeto; um texto que falta vira um aviso, e não a impede | o site no ar continua o de antes             |
| Gera o site                        | o site inteiro, antes de gravar                                                                 | o site no ar continua o de antes             |
| Compara com o que está no ar       | que no máximo 5 páginas de falha deixariam de existir                                           | o site no ar continua o de antes             |
| Confere a ponta da main            | que a `main` não mudou o que vai ao ar desde o começo da execução                               | não é falha: a execução mais nova cuida dele |
| Envia o site                       | o lock da ferramenta que envia, por hash                                                        | execução vermelha                            |
| Confere o que está no ar           | corpo, código e cabeçalhos no domínio real, pelos bytes gerados                                 | execução vermelha, e o envio fica            |
| Envia o disparo de reserva         | o lock da ferramenta que envia, por hash                                                        | execução vermelha, e o site enviado fica     |
| Medição (celular e computador)     | os limites de `.github/lighthouse/`, no endereço real                                           | execução vermelha, e o envio fica            |

A nota de desempenho e o peso só avisam: variam com a máquina da execução. O relatório de cada medição fica guardado na execução por 14 dias.

Os comandos `comparar` e `conferir` também rodam na máquina, sem credencial, contra uma pasta gerada.

## O que o ambiente precisa ter

Um ambiente `producao` no repositório, que só aceita a branch `main`:

| Nome                    | Tipo     | O que é                                                                        |
| ----------------------- | -------- | ------------------------------------------------------------------------------ |
| `CLOUDFLARE_API_TOKEN`  | segredo  | o token da Cloudflare, só deste repositório                                    |
| `CLOUDFLARE_ACCOUNT_ID` | segredo  | o identificador da conta da Cloudflare                                         |
| `GA_MEASUREMENT_ID`     | variável | o identificador do Google Analytics 4, na forma `G-` mais dez letras e números |

O token alcança uma conta e uma zona só, com permissão para editar Workers na conta e as rotas deles na zona. O primeiro envio cria o domínio, e um registro DNS que já exista com o mesmo nome o impede.

O ambiente precisa existir antes da primeira execução: o GitHub cria, sem nenhuma restrição de branch, o que um workflow cita e não existe.

A coleta usa o token que o GitHub dá à própria execução, só de leitura. A credencial da hospedagem só existe nos dois passos que enviam: o do site e o do disparo de reserva.

## O disparo de reserva

O agendador do GitHub atrasa e às vezes pula uma janela. O disparo de reserva é um segundo Worker na conta da hospedagem, `falhaviva-reserva`, em `hospedagem/reserva/`, que pede uma publicação quando o agendamento falha. Ele não tem endereço nem arquivos: só roda pelo relógio da hospedagem, aos 47 minutos de toda hora, em UTC.

A cada vez, ele:

1. Lê a página inicial do site, só até o fim do `<head>`, e dela o momento da coleta (`data-coleta`), o mesmo que o aviso de dado parado usa.
2. Com a coleta de 13 horas ou menos, registra "em dia" e termina, sem falar com o GitHub.
3. Senão, lê a execução mais recente deste workflow. Se ela ainda não terminou, ou foi criada há menos de 3 horas, não pede nada.
4. Senão, pede uma execução pelo disparo à mão, na `main` e sem opção nenhuma: a comparação com o que está no ar nunca é pulada por ele.

A execução pedida passa pelos mesmos portões das outras e aparece em nome de quem criou o token. O Worker registra uma linha por vez, com o resultado ou o motivo da falha; a hospedagem guarda esse registro por 7 dias, no plano gratuito. Uma falha marca a invocação como erro, sem alerta nenhum.

O workflow envia o Worker a cada publicação, depois de conferir o site no ar. O código que ele roda é o da `main`.

### O segredo do disparo

O Worker lê o token do GitHub do segredo `TOKEN_DO_DISPARO`, gravado nas configurações dele na hospedagem, e não no GitHub: o nome não aparece em workflow nenhum, e um teste confere. Gravado uma vez, o segredo continua depois de cada envio.

O token é de granularidade fina, só deste repositório, com a permissão de repositório **Actions** em leitura e escrita, e validade de até um ano. É a menor permissão com que a API dispara um workflow; ela também cancela execuções e desliga workflows.

Enquanto a coleta está em dia, o disparo não usa o token. Por isso um token vencido, apagado ou sem a permissão certa só aparece quando a coleta passa de 13 horas: a conferência falha com o código que o GitHub respondeu, e nada é pedido. Neste repositório público, um token sem permissão nenhuma ainda lê a lista de execuções, e a falha só vem no pedido. Sem o segredo, a falha diz que ele falta.

Para trocar o token, crie outro com o mesmo alcance e grave-o no mesmo segredo, antes do vencimento do anterior. O envio seguinte não muda nada.

## A primeira publicação

Sem um site no ar, não há mapa a comparar, e a execução para. A opção `sem-comparacao` do disparo à mão serve à primeira publicação e a uma remoção intencional de mais de 5 páginas.

## Como voltar atrás

- **Pelo repositório:** reverter o commit por pull request. O merge dispara uma publicação, com uma coleta nova. É o caminho que dura. Se a volta tirar mais de 5 páginas do ar, ela para na comparação, e o disparo à mão com `sem-comparacao` a conclui.
- **Pela hospedagem:** voltar à versão anterior, no painel da Cloudflare ou com `wrangler rollback`. É o mais rápido, mas a próxima publicação, agendada ou por push, põe no ar a da `main` de novo. Desativar o workflow segura a versão anterior até o commit ser revertido.

## Publicar pela máquina

Quando o Actions está fora do ar, nenhum gatilho publica, nem o disparo de reserva, que só pede uma execução. O site pode então ser publicado de uma máquina, com os passos do workflow, na mesma ordem, num terminal com Bash (no Windows, o Git Bash). A coleta consulta a API do GitHub: com ela fora do ar, não há como publicar.

Antes de começar, confira na aba **Actions** que nenhuma publicação está em andamento. A fila do workflow não vale para a máquina, e de duas publicações ao mesmo tempo fica no ar a que enviar por último.

1. **A árvore igual à `main`.** O `git status` não mostra nada, e os dois commits do `rev-parse` são o mesmo:

   ```bash
   git switch main
   git pull --ff-only
   git status --porcelain
   git rev-parse HEAD origin/main
   ```

2. **O portão de qualidade**, o mesmo do CI. Uma falha para aqui:

   ```bash
   uv sync --locked
   uv run ruff check .
   uv run black --check .
   uv run mypy
   uv run pytest --cov
   node --test "tests/js/*.test.js"
   ```

3. **Coleta, geração e comparação.** A coleta pede um token de leitura do GitHub, como no [README](../README.md); a geração, o identificador da medição do ambiente `producao`, que vazio deixaria o site sem medição. A comparação nunca é pulada aqui:

   ```bash
   read -rs GITHUB_TOKEN && export GITHUB_TOKEN
   mkdir -p dados
   uv run python -m falhaviva coletar --saida dados/modelo.json
   unset GITHUB_TOKEN
   GA_MEASUREMENT_ID=G-XXXXXXXXXX uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site
   uv run python -m falhaviva comparar --site site
   ```

4. **A credencial, criada na hora.** Na Cloudflare, crie um token de API com o mesmo alcance do token do workflow (veja [O que o ambiente precisa ter](#o-que-o-ambiente-precisa-ter)) e com a validade terminando no mesmo dia. Ele não vai para arquivo nenhum.

5. **A ponta e o envio.** Logo antes de enviar, confira de novo que a `main` não mudou o que vai ao ar; se mudou, recomece do primeiro passo. A credencial só existe no comando que envia:

   ```bash
   git fetch origin main
   git diff --quiet HEAD origin/main -- falhaviva hospedagem .python-version .github/workflows/publicar.yml && echo "em dia"

   cd hospedagem
   npm ci --ignore-scripts
   read -rs token
   read -r conta
   CLOUDFLARE_API_TOKEN="$token" CLOUDFLARE_ACCOUNT_ID="$conta" node_modules/.bin/wrangler deploy --config wrangler.json --message "$(git rev-parse HEAD)"
   unset token conta
   cd ..
   ```

   O disparo de reserva só precisa ir junto se `hospedagem/reserva/` mudou na `main` desde a última publicação do workflow: no mesmo comando, com `--config reserva/wrangler.json`.

6. **A conferência do que está no ar.** Uma falha aqui deixa o envio no ar, como no workflow; [Como voltar atrás](#como-voltar-atrás) vale igual:

   ```bash
   uv run python -m falhaviva conferir --site site
   ```

7. **Depois.** Apague o token na Cloudflare, sem esperar o vencimento. A medição fica para a próxima execução do workflow. Com a coleta nova no ar, o disparo de reserva volta a registrar "em dia", e quando o Actions voltar a próxima publicação segue o caminho de sempre.

## A ferramenta que envia

O `wrangler` fica em `hospedagem/`, com a versão exata e a árvore inteira travada por hash no `package-lock.json`. O Dependabot propõe uma subida por mês, com 7 dias de espera; o `.npmrc` da pasta aplica o mesmo prazo às dependências indiretas. A instalação não roda script de nenhum pacote.

O `overrides` do `package.json` sobe o `ws`, que o servidor local do `wrangler` fixa numa versão com vulnerabilidade conhecida (CVE-2026-140009). O envio não usa o `ws`. Ele sai quando o `wrangler` trouxer a 8.23.0 ou uma mais nova.

A versão do Lighthouse CI fica em `LHCI_VERSION`, no workflow, que o Dependabot não lê: a revisão é manual, junto com a dos limites.

Para conferir a configuração sem enviar nada:

```bash
# O site gerado na pasta site/, com ou sem medição
uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site

# Instala a ferramenta e simula o envio, sem credencial
cd hospedagem
npm ci --ignore-scripts
npx wrangler deploy --dry-run

# Simula o envio do disparo de reserva, também sem credencial
npx wrangler deploy --dry-run --config reserva/wrangler.json

# Serve o site como a hospedagem, com os cabeçalhos
npx wrangler dev
```

## Publicar um fork

O fork não publica enquanto a condição dos jobs citar este repositório. Para publicá-lo noutro domínio, troque:

| Onde                                                  | O quê                                                                     |
| ----------------------------------------------------- | ------------------------------------------------------------------------- |
| `.github/workflows/publicar.yml`                      | o repositório, na condição dos três jobs                                  |
| `hospedagem/wrangler.json`                            | o nome do projeto e o domínio                                             |
| `hospedagem/reserva/wrangler.json`                    | o nome do disparo de reserva                                              |
| `hospedagem/reserva/decisao.js`                       | o endereço do site e o repositório (`SITE` e `REPOSITORIO`)               |
| `falhaviva/paginas/enderecos.py`                      | o endereço do site, o do código, a newsletter e a política de privacidade |
| `falhaviva/paginas/estaticos/consentimento.js`        | o domínio do cookie do consentimento                                      |
| `.github/lighthouse/celular.json` e `computador.json` | o endereço das páginas medidas                                            |
| `tests/`                                              | os mesmos endereços, que os testes conferem                               |

Depois, crie o ambiente `producao` com uma conta, uma zona e uma propriedade de medição próprias, e ligue os workflows na aba **Actions**: num fork, eles começam desligados. Depois da primeira publicação, grave no disparo de reserva o segredo `TOKEN_DO_DISPARO`, com um token do fork.

Um fork que não foi adaptado não envia nada à hospedagem, e o disparo de reserva só existe onde foi enviado.

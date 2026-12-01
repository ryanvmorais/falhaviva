# Como o site é publicado

O site é uma pasta de arquivos prontos, sem servidor, enviada à Cloudflare (Workers Static Assets) pelo workflow [`publicar.yml`](../.github/workflows/publicar.yml). Cada execução coleta os dados de novo: nada passa de uma para outra. O porquê de cada escolha está no [design da spec 004](../specs/004-publicacao-agendada/design.md).

## O que dispara

| Gatilho      | Quando                                                                                            |
| ------------ | ------------------------------------------------------------------------------------------------- |
| Agendamento  | 5h17 e 17h17 de Brasília; o agendador do GitHub pode atrasar                                      |
| Push na main | quando muda o que vai ao ar: `falhaviva/`, `hospedagem/`, `.python-version` ou o próprio workflow |
| À mão        | na `main`, com a opção `sem-comparacao` (desmarcada, por padrão)                                  |

Só há uma publicação por vez, e nenhuma é interrompida. Das que esperam, o GitHub guarda a mais nova. Pull request, fork e outra branch não publicam.

O GitHub desliga o agendamento de um repositório público depois de 60 dias sem atividade. Quando a atualização para, cada página passa a avisar o leitor, 48 horas depois da última coleta.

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

A coleta usa o token que o GitHub dá à própria execução, só de leitura. A credencial da hospedagem só existe no passo que envia.

## A primeira publicação

Sem um site no ar, não há mapa a comparar, e a execução para. A opção `sem-comparacao` do disparo à mão serve à primeira publicação e a uma remoção intencional de mais de 5 páginas.

## Como voltar atrás

- **Pelo repositório:** reverter o commit por pull request. O merge dispara uma publicação, com uma coleta nova. É o caminho que dura. Se a volta tirar mais de 5 páginas do ar, ela para na comparação, e o disparo à mão com `sem-comparacao` a conclui.
- **Pela hospedagem:** voltar à versão anterior, no painel da Cloudflare ou com `wrangler rollback`. É o mais rápido, mas a próxima publicação, agendada ou por push, põe no ar a da `main` de novo. Desativar o workflow segura a versão anterior até o commit ser revertido.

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

# Serve o site como a hospedagem, com os cabeçalhos
npx wrangler dev
```

## Publicar um fork

O fork não publica enquanto a condição dos jobs citar este repositório. Para publicá-lo noutro domínio, troque:

| Onde                                                  | O quê                                                                     |
| ----------------------------------------------------- | ------------------------------------------------------------------------- |
| `.github/workflows/publicar.yml`                      | o repositório, na condição dos três jobs                                  |
| `hospedagem/wrangler.json`                            | o nome do projeto e o domínio                                             |
| `falhaviva/paginas/enderecos.py`                      | o endereço do site, o do código, a newsletter e a política de privacidade |
| `falhaviva/paginas/estaticos/consentimento.js`        | o domínio do cookie do consentimento                                      |
| `.github/lighthouse/celular.json` e `computador.json` | o endereço das páginas medidas                                            |
| `tests/`                                              | os mesmos endereços, que os testes conferem                               |

Depois, crie o ambiente `producao` com uma conta, uma zona e uma propriedade de medição próprias, e ligue os workflows na aba **Actions**: num fork, eles começam desligados.

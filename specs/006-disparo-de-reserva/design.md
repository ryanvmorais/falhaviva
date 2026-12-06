---
feature: Disparo de reserva da publicação, de fora do agendador do GitHub
status: concluído
date: 2026-12-03
related:
  - 004-publicacao-agendada/requirements.md
origin: concepção
---

# 006 — Disparo de reserva — design

## Visão geral da abordagem

Um segundo Worker na conta da hospedagem, `falhaviva-reserva`, sem endereço e sem arquivos, com um gatilho de relógio de hora em hora. A cada vez, ele pede a página inicial do site, lê o momento da coleta no `<head>` e calcula a idade. Com 13 horas ou menos, registra uma linha e termina. Acima disso, pergunta ao GitHub pela execução mais recente do workflow de publicação e, se ela já terminou e foi criada há 3 horas ou mais, pede outra pelo gatilho manual.

A lógica fica num módulo sem efeito colateral, `decisao.js`, que recebe o relógio, a função de rede e o token: é testada no `node --test` que o portão já roda. A entrada do Worker, `reserva.js`, só liga os três e registra o resultado. O `publicar.yml` ganha um passo, depois da conferência no ar, que envia o Worker com a ferramenta e a credencial que já enviam o site. O token do GitHub é um segredo gravado na hospedagem, e o envio o preserva.

## Layout de módulos

```text
.github/workflows/publicar.yml  + o passo "Envia o disparo de reserva"
hospedagem/
  reserva/
    wrangler.json               o Worker do disparo: relógio, registro e nenhum endereço
    reserva.js                  a entrada: liga o relógio, a rede e o segredo à decisão
    decisao.js                  a leitura da página, a idade e a decisão de pedir
tests/
  js/reserva.test.js            a decisão e a entrada, com relógio e rede falsos
  test_reserva.py               a configuração, as constantes e o contrato com a página
  test_workflows.py             + o passo novo, a ordem e a credencial nos dois envios
docs/publicacao.md              + o quarto gatilho, o segredo e as linhas do fork
```

## Modelo de dados

Nada é guardado (RNF-05). Dentro de uma conferência, em memória:

- **`Conferencia`**, o que `conferir` devolve: `resultado` (`"em dia"`, `"pedida"` ou `"dispensada"`) e `linha`, o texto do registro (RF-07).
- **`Falha`**, subclasse de `Error`: a mensagem é um dos motivos fixos de "Interfaces", com o código da resposta quando há, e nunca encadeia a exceção original.

Constantes de `decisao.js`: `LIMITE_DA_COLETA` (13 horas), `INTERVALO_ENTRE_PEDIDOS` (3 horas), `TETO_DO_HEAD` (64 KiB), `TETO_DA_LISTA` (256 KiB), `PRAZO` (10 segundos) e os três endereços de saída.

## Componentes

### Leitura da página

Um `GET` na página inicial, sem seguir redirecionamento e com prazo (RF-01, RNF-04). Um código diferente de 200 é falha: um redirecionamento chega como 3xx e cai na mesma regra. O corpo é lido em blocos só até o primeiro `</head>`, e a leitura é cancelada ali. Sem `</head>` nos primeiros 64 KiB, é falha. Medido em 03/12/2026, a página tem 24 KB, e o `<head>` termina antes dos 2 KB.

No `<head>`, a marca `data-coleta="…"` tem de aparecer uma vez só. O valor tem de ter a forma `AAAA-MM-DDTHH:MM:SS.mmmZ` e ser uma data que existe: lido por `Date.parse` e escrito de volta por `toISOString`, dá o mesmo texto. Qualquer outra coisa é falha (RF-04), e o valor recusado não vai para o registro.

### Decisão

`conferir({ agora, buscar, token })` segue esta ordem:

1. Lê a página e calcula `agora() - coleta`. Negativa, é falha. Até 13 horas, inclusive, o resultado é "em dia", e nada mais é pedido (RF-02).
2. Sem token, é falha: falta o segredo (RF-05).
3. Pede ao GitHub a execução mais recente do workflow de publicação, uma só. Código diferente de 200, corpo acima de 256 KiB ou JSON fora da forma é falha (RF-04). Da execução, só dois campos são lidos: `status`, que tem de ser um texto, e `created_at`, na forma `AAAA-MM-DDTHH:MM:SSZ`.
4. Com `status` diferente de `completed`, há uma publicação na fila ou em andamento, e o resultado é "dispensada". Com a execução criada há menos de 3 horas, também (RF-03). Uma lista vazia conta como nenhuma publicação recente.
5. Senão, faz o pedido, com o corpo fixo `{"ref":"main"}`, sem `inputs` (RF-02). O GitHub responde 204, ou 200 quando informa a execução criada. Outro código é falha.

Basta olhar a execução mais recente. A trava da spec 004 roda uma publicação por vez, e nenhuma dura 3 horas: uma mais antiga não fica em andamento atrás de uma mais nova que terminou há 3 horas ou mais.

Uma conferência faz no máximo três pedidos de rede (RNF-02). Nada do que foi lido entra num pedido: os endereços e o corpo são constantes (RNF-03).

### Entrada do Worker

`reserva.js` exporta só o tratador `scheduled`. Ele chama `conferir` com `Date.now`, o `fetch` da plataforma e `env.TOKEN_DO_DISPARO`, e escreve a linha com `console.log`. Uma `Falha` é escrita com `console.error` e lançada de novo: a invocação fica marcada como erro na hospedagem. Qualquer outra exceção vira a `Falha` "erro inesperado", sem a mensagem original, que poderia trazer um trecho de resposta (RF-05).

Não há tratador `fetch`: mesmo que o Worker ganhasse um endereço por engano, nenhum pedido rodaria a conferência (RF-06).

### Configuração do Worker

`hospedagem/reserva/wrangler.json`: o nome `falhaviva-reserva`; `main: "reserva.js"`; a mesma `compatibility_date` do site; `workers_dev` e `preview_urls` desligados; nenhuma rota, nenhum arquivo, nenhuma variável e nenhuma ligação com outro recurso; `triggers.crons` com um horário só; `observability` ligada, para as linhas do RF-07; `send_metrics` desligado. No plano gratuito, a hospedagem guarda o registro por 7 dias. O Worker do site continua com a `observability` desligada (RNF-05).

### Envio

Um passo novo no job `publicar`, o último, com a condição dos outros passos de depois da ponta:

```yaml
- name: Envia o disparo de reserva
  if: steps.ponta.outputs.atual == 'true'
  working-directory: hospedagem
  env:
    CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}
    CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
  run: node_modules/.bin/wrangler deploy --config reserva/wrangler.json --message "$GITHUB_SHA"
```

O executável é o que o passo "Instala o wrangler" já instalou do lock, sem a credencial, e ele empacota os dois arquivos com o que a árvore travada traz. O segredo `TOKEN_DO_DISPARO` não está na configuração nem no workflow: é gravado uma vez na hospedagem, e um envio não apaga um segredo já gravado.

O filtro de caminhos do `push` não muda: `hospedagem/**` já cobre a pasta nova. Uma mudança no disparo dispara uma publicação, e ela o envia (RF-08).

Sem o segredo gravado, o disparo registra "em dia" enquanto a coleta está em dia, e falha por falta do segredo quando ela envelhece (RF-05).

Num fork, a condição dos jobs impede este passo, como impede o envio do site (RF-09). O repositório e o endereço do site são constantes de `decisao.js`: quem adapta o fork para publicar troca as duas, e a documentação da publicação ganha essas linhas (RF-10).

## Interfaces

### Saídas

| Pedido | Endereço                                                                                            | Token | Aceito                                  |
| ------ | --------------------------------------------------------------------------------------------------- | ----- | --------------------------------------- |
| `GET`  | `https://falhaviva.ryanmorais.com.br/`                                                              | não   | 200, com `</head>` nos primeiros 64 KiB |
| `GET`  | `https://api.github.com/repos/ryanvmorais/falhaviva/actions/workflows/publicar.yml/runs?per_page=1` | sim   | 200, com até 256 KiB                    |
| `POST` | `https://api.github.com/repos/ryanvmorais/falhaviva/actions/workflows/publicar.yml/dispatches`      | sim   | 204 ou 200                              |

Todos têm prazo de 10 segundos e não seguem redirecionamento. Os dois pedidos ao GitHub levam `Authorization: Bearer`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version` com uma versão fixa e um `User-Agent` fixo, que a API exige.

### Relógio

`47 * * * *`, em UTC: uma vez por hora, meia hora depois do minuto das janelas do agendamento. Uma janela que atrasa menos de uma hora e meia ainda publica antes de o disparo agir.

### Registro

| Resultado  | Linha                                                                                               |
| ---------- | --------------------------------------------------------------------------------------------------- |
| em dia     | `em dia: coleta de <momento>, com <h> h <min> min`                                                  |
| pedida     | `publicação pedida: coleta de <momento>, com <h> h <min> min`                                       |
| dispensada | `pedido dispensado: coleta de <momento>, com <h> h <min> min; publicação na fila ou em andamento`   |
| dispensada | `pedido dispensado: coleta de <momento>, com <h> h <min> min; última publicação há <h> h <min> min` |
| falha      | `falha: <motivo>`                                                                                   |

Os motivos são fixos:

- a página não respondeu no prazo;
- a página respondeu `<código>`;
- o `<head>` da página passou do limite;
- o momento da coleta não está no `<head>`, ou está mais de uma vez;
- o momento da coleta está fora da forma;
- o momento da coleta é posterior ao relógio;
- falta o segredo `TOKEN_DO_DISPARO`;
- o GitHub não respondeu no prazo;
- o GitHub respondeu `<código>` à lista de execuções;
- a lista de execuções veio fora da forma;
- o GitHub respondeu `<código>` ao pedido de publicação;
- erro inesperado.

`<momento>` só é escrito depois de conferido na forma, e `<código>` é o número do status.

### Segredo

`TOKEN_DO_DISPARO`, do Worker `falhaviva-reserva`: um token de granularidade fina, só deste repositório, com a permissão de repositório **Actions** em leitura e escrita, e validade de até um ano. O nome é próprio, e não `GITHUB_TOKEN`: assim um teste confere que ele não aparece em workflow nenhum.

## ADRs

### ADR-1 — Um Worker à parte, só com relógio

**Decisão.** O disparo é um segundo Worker, sem rota, sem arquivos e sem tratador de pedido.
**Alternativas.** (a) Código e relógio no Worker do site. (b) Mais janelas no agendamento do GitHub. (c) Um serviço de agendamento de terceiros chamando a API.
**Porquê.** O Worker do site só devolve arquivos, e é nele que chegam os pedidos de todo leitor: o token ficaria ao lado deles. Num Worker sem endereço, o token mora onde nenhum pedido chega. Uma janela a mais depende do mesmo agendador que falhou. Um serviço de terceiros seria outra conta guardando o token.
**Trade-off.** Um segundo Worker a enviar, e um dos 5 gatilhos de relógio que o plano gratuito dá à conta.

### ADR-2 — O momento é lido só do `<head>`, por forma fechada

**Decisão.** A leitura para no primeiro `</head>` e exige a marca uma vez só, na forma exata.
**Alternativas.** (a) Procurar a marca na página inteira. (b) O analisador de HTML da plataforma. (c) Um arquivo novo no site, só com o momento. (d) Decidir pela lista de execuções do GitHub.
**Porquê.** O `<head>` só tem texto do projeto. No corpo há descrições que vêm das fontes: uma delas com o mesmo texto da marca faria a conferência falhar, e alguém de fora pararia o disparo. O analisador da plataforma não existe no `node --test`, e a lógica ficaria sem teste. Um arquivo novo seria mais uma coisa a gerar e conferir, e a marca já é o que o aviso de dado parado lê. A lista de execuções não diz o que está no ar (decisão 2 dos requisitos).
**Trade-off.** O disparo depende da marca que `moldura.py` escreve: um teste aplica os padrões dele a uma página gerada pelo pacote.

### ADR-3 — O que já foi pedido se lê no GitHub

**Decisão.** Para não repetir o pedido, o disparo pergunta ao GitHub pela execução mais recente do workflow.
**Alternativas.** (a) Guardar a hora do último pedido num armazenamento da hospedagem. (b) Pedir a cada hora, sem limite. (c) Olhar só se há uma em andamento.
**Porquê.** Um valor guardado só sabe dos pedidos do próprio disparo: não vê a publicação por push nem a agendada que atrasou, e pode ficar em desacordo com o GitHub. Seria também um recurso a mais na conta. Sem limite, uma `main` que não passa no portão geraria uma execução vermelha por hora. Só a "em andamento" não segura o pedido depois de uma falha rápida.
**Trade-off.** Um pedido de rede a mais quando a coleta envelhece, e nada é pedido quando a lista não pôde ser lida.

### ADR-4 — O gatilho manual, com token de granularidade fina

**Decisão.** `workflow_dispatch` no `publicar.yml`, com um token só deste repositório e só com a permissão de Actions.
**Alternativas.** (a) `repository_dispatch`. (b) Um GitHub App, com tokens de uma hora assinados por uma chave guardada no Worker. (c) Um token clássico.
**Porquê.** O `repository_dispatch` pede escrita no conteúdo: o token poderia mudar o código. O App troca um token que vence por uma chave que não vence, e põe código de assinatura no Worker. O token clássico alcança todos os repositórios da conta. O gatilho manual já existe, e a execução dele passa pelos portões da spec 004.
**Trade-off.** A permissão de Actions também cancela execuções e desliga workflows: é o menor alcance com que a API dispara um. O token vence e precisa ser trocado. A execução pedida aparece em nome de quem criou o token.

### ADR-5 — O disparo é enviado a cada publicação

**Decisão.** Um passo do job `publicar`, depois da conferência no ar, envia o Worker sempre.
**Alternativas.** (a) Enviar à mão. (b) Um workflow à parte, com filtro em `hospedagem/reserva/**`. (c) Enviar só quando o código mudou.
**Porquê.** O que está no ar é o da `main`, sem depender de alguém (decisão 8 dos requisitos). Um workflow à parte seria um segundo lugar com a credencial e com o portão. Saber se o código mudou pede guardar o que foi enviado, e o envio repetido não muda nada. Depois da conferência, uma falha deste passo não esconde o resultado dela.
**Trade-off.** A credencial passa a existir em dois passos, os dois que enviam. Uma falha neste passo deixa a execução vermelha com o site já no ar, e a medição não roda.

### ADR-6 — JavaScript sem pacote, testado fora da plataforma

**Decisão.** Dois módulos que só usam `fetch`, `AbortSignal`, `Date` e `TextDecoder`, com a rede e o relógio injetados, testados pelo `node --test`.
**Alternativas.** (a) TypeScript, com os tipos e o ambiente de teste da plataforma. (b) Um Worker em Python.
**Porquê.** Nenhuma dependência nova (RNF-01): o portão já roda o `node --test`, e o que a lógica usa existe igual no Node e na plataforma. As alternativas trariam uma árvore de pacotes para um arquivo de poucas dezenas de linhas.
**Trade-off.** Os testes não rodam na plataforma. O que é só dela, o relógio, o segredo e a falta de endereço, é conferido na configuração e uma vez no ar.

## Impacto no código existente

- **`publicar.yml`** ganha um passo no fim do job `publicar`. Os gatilhos, as permissões, a trava e os portões não mudam (RNF-06), nem a lista de caminhos.
- **`test_workflows.py`:** a ordem dos passos ganha o novo; a credencial passa a ser conferida nos dois passos que enviam, e só neles; a lista de citações de token ganha a segunda linha da credencial.
- **`hospedagem/`:** o `package.json`, o lock e a regra do Dependabot não mudam.
- **CodeQL:** os dois arquivos entram na leitura de JavaScript que já existe.
- **O pacote, o modelo e o site:** nada muda, nem a impressão dos estáticos.
- **Documentação:** `docs/publicacao.md`, `docs/referencia/arquitetura.md`, `docs/stack.md`, `CLAUDE.md` e, onde citam os gatilhos, o README nos dois idiomas.

## Estratégia de testes

- **Decisão (`node --test`):** `agora` e `buscar` são dublês; o de rede guarda cada pedido e devolve respostas montadas. Com 13 horas exatas, "em dia" e um pedido só; um milissegundo depois, a lista é pedida. Execução na fila, em andamento, terminada há 2 h 59 min 59,999 s (dispensada) e há 3 horas exatas (pedida); lista vazia (pedida).
- **Pedido:** o método, o endereço, o corpo e os cabeçalhos, byte a byte. O token só vai nos pedidos ao GitHub. Controle: o pedido da página, no mesmo teste, não leva `Authorization`.
- **Recusas da página (RF-04):** 503, 301 (e nenhum segundo pedido), `<head>` acima do teto, prazo, marca ausente, duas marcas, forma errada, 31 de fevereiro e momento futuro. Uma marca depois do `</head>` é ignorada. A cada recusa, o controle é o mesmo caso na forma aceita, que chega à decisão.
- **Recusas do GitHub (RF-04 e RF-05):** sem token; 401, 403 e 404 na lista e no pedido; JSON quebrado; `status` que não é texto; `created_at` fora da forma. Toda resposta montada traz um texto marcado no corpo e num cabeçalho, e o token é um valor marcado: nenhum dos três aparece na mensagem nem na linha. Controle: o código da resposta aparece.
- **Entrada:** com `fetch` e `console` trocados, cada resultado escreve a linha da tabela; uma `Falha` é lançada de novo, e uma exceção qualquer vira "erro inesperado".
- **Contrato com a página (pytest):** os dois padrões de `decisao.js`, lidos do próprio arquivo, são aplicados à página inicial gerada pelo pacote, nos dois idiomas: uma marca no `<head>`, na forma. Com uma descrição de fonte que repete a marca, o `<head>` continua com uma só.
- **Configuração (pytest):** o `wrangler.json` do disparo é igual ao esperado, campo a campo; o endereço do site é o de `enderecos.SITE`, e o repositório é o da condição dos jobs; `TOKEN_DO_DISPARO` não aparece em workflow nenhum (controle: aparece em `reserva.js`).
- **Workflow (pytest):** o passo novo, linha a linha; a ordem; `secrets.` só nos dois passos que enviam.
- **No ar:** depois da primeira publicação com o passo, o Worker existe sem endereço, o relógio está registrado e uma conferência escreve "em dia".

A lista acima é a do RF-11. Nenhum teste usa a rede nem espera: o prazo é um dublê que rejeita na hora. Cada guarda é vista falhando: quebra-se a linha, roda-se o teste, desfaz-se.

## Desvios

1. **Página sem `</head>` (RF-04):** a página que termina sem `</head>`, ou que vem sem corpo, falha com o motivo da marca ausente. O design só previa o teto, que continua com o motivo dele, também quando o `</head>` passa do teto por um byte e a página acaba ali.
2. **Pedido que não volta (RF-04, RNF-04):** o prazo vencido e a conexão que falha dão o mesmo motivo, "não respondeu no prazo". O que distinguiria um do outro é a mensagem da exceção, que o motivo fixo não leva.
3. **Execução criada depois do relógio (RF-03):** com os relógios da hospedagem e do GitHub em desacordo, uma execução criada "no futuro" conta como criada agora: o pedido é dispensado, e a linha diz "há 0 h 0 min".
4. **Inventário dos testes dos scripts (RF-11):** `test_workflows.py` muda já na etapa 1, e não só na 3: a lista dos arquivos de `tests/js/` que o CI e o hook rodam ganha `reserva.test.js`.
5. **Pull requests (RF-08):** as etapas 1 e 2 vão em pull requests separados, e não num só, como as tarefas previam. Nenhuma das duas põe o disparo no ar, e a 1, só com código e teste, fica num diff menor. O merge de cada uma dispara uma publicação comum, porque a pasta `hospedagem/` está no filtro do `push`.
6. **O `package.json` da hospedagem (ADR-6):** ganha `"type": "module"`, ao contrário do que "Impacto no código existente" previa. Sem ele, o Node lê `decisao.js` como CommonJS, falha, lê de novo como módulo e escreve um aviso no log, no `node --test` do CI e no ensaio. O lock, as dependências e a regra do Dependabot não mudam, e o envio do site empacota igual.
7. **O Worker sem tratador de pedido (RF-06):** conferido no `node --test`, pelas chaves do que `reserva.js` exporta, e não no pytest, pelo texto do arquivo: um tratador escrito de outro jeito escaparia de uma busca no texto.
8. **O pedido no ar (RF-02, RF-03):** conferido pelo ensaio da etapa 2, com a rede de verdade e o mesmo `conferir`, e não numa janela que o agendador perdeu, como a etapa 4 previa. Essa janela não tem data: até 06/12/2026, nenhuma coleta no ar passou de 13 horas, e a spec não fica aberta à espera dela. No ar, a etapa 4 conferiu o relógio, a leitura da página e a linha "em dia".

## Notas de implementação

- **API do GitHub (conferida em 03/12/2026):** a versão fixa é a `2026-03-10`, a mais nova das duas que a documentação dá como suportadas, sem fim de suporte marcado; a `2022-11-28` vai até 10/03/2028. Nela, o pedido de publicação sempre responde 200, com a execução criada; o 204 era o da versão anterior e continua aceito. A documentação exige o `User-Agent`, mas não declara a ordem da lista de execuções. Lida com essa versão no mesmo dia, ela veio da mais nova para a mais antiga, pelo `created_at`, e é nisso que o `per_page=1` se apoia.
- **Constantes:** os três endereços derivam de `SITE`, `REPOSITORIO` e `WORKFLOW`, as três constantes que um fork troca. Os motivos saem sem as crases desta página, que eram formatação.
- **Contrato com a página:** o pytest lê os dois padrões de `decisao.js` como expressões regulares do Python, com `re.ASCII`; as duas linguagens leem `[^"]*` e `\d` do mesmo jeito. A descrição de fonte com o texto da marca chega à página escapada (`&quot;`), e nem a página inteira teria uma segunda marca: a leitura só do `<head>` fica como a segunda guarda, como o ADR-2 decidiu.
- **Etapa 1:** 50 sabotagens em `decisao.js` e em `moldura.py`; 49 vistas falhando e 1 equivalente, a âncora `^` da forma da execução, que a volta pelo `toISOString` já exige. Três passaram na primeira rodada, e os testes ganharam casos: o `<head>` que passa do teto por um byte e acaba ali, a lista imitada por um objeto com `length`, e o workflow conferido pelo arquivo que o disparo nomeia. Todo teste novo falhou em pelo menos uma. O inventário de `test_workflows.py` falhou antes de ganhar o arquivo novo.
- **Etapa 2:** 18 sabotagens em `reserva.js`, nos dois `wrangler.json`, no `package.json` e num workflow, todas vistas falhando. O `wrangler deploy --dry-run`, sem credencial, empacota os dois arquivos num módulo de 8,23 KiB (2,95 KiB com gzip), sem nenhuma ligação. A entrada passa ao `conferir` funções que leem `Date.now` e `fetch` do global a cada chamada, e não as próprias funções: assim o `fetch` nunca é chamado com outro `this`, e os testes trocam o global.
- **Ensaio (03/12/2026):** com o relógio 14 horas adiantado e o token pedido no RF-05, a primeira conferência pediu a publicação, e o GitHub criou a execução 47206532175, às 21:25:52 UTC, pelo gatilho manual, na `main`. Repetida 15 segundos depois, foi dispensada, com a publicação em andamento. Num repositório público, um token sem nenhuma permissão também lê a lista e recebe 403 só no pedido: um token sem Actions em escrita só aparece como falha quando a coleta envelhece. A documentação da etapa 3 diz isso ao descrever o segredo.
- **Etapa 3:** os três testes do workflow que mudaram falharam antes de o passo existir. Com ele, 5 sabotagens no `publicar.yml`, todas vistas falhando: o envio do disparo com a configuração do site, sem a condição da ponta, sem o identificador da conta, antes da conferência no ar e sem a mensagem do commit. O `CONTRIBUTING.md` também citava a credencial num passo só, e passou a citar os dois.
- **Etapa 4 (03 e 04/12/2026):** a publicação 47209153329, a primeira com o passo, saiu toda verde. No painel da hospedagem, o segredo gravado, o relógio "At 47 minutes past the hour", `workers.dev` e as prévias desligados, e nenhum domínio. A primeira conferência, às 22:47:27 UTC, terminou com `em dia: coleta de 2026-12-03T21:41:19.250Z, com 1 h 6 min`, em 1 ms de CPU e 58 ms de parede, dentro dos 10 ms de CPU por relógio do plano gratuito. Depois do segundo envio, na publicação agendada 47314816521, o segredo continuou listado, e o painel mostrava 34 conferências em 24 horas, nenhuma com erro.

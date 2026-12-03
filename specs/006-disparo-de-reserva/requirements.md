---
feature: Disparo de reserva da publicação, de fora do agendador do GitHub
status: em andamento
date: 2026-12-03
related:
  - 004-publicacao-agendada/requirements.md
origin: conception
---

# 006 — Disparo de reserva

## Contexto e problema

A [spec 004](../004-publicacao-agendada/requirements.md) publica o site duas vezes por dia, pelo agendador do GitHub Actions, às 8h17 e às 20h17 UTC. Ela já contava que o agendador pode atrasar ou descartar uma execução, e respondeu com o aviso ao leitor, que aparece quando a coleta passa de 48 horas.

Medido nas execuções do workflow de publicação, de 01/12/2026, quando ele chegou à `main`, até 03/12/2026 às 20h16 UTC:

| Medida                                              | Valor      |
| --------------------------------------------------- | ---------- |
| Janelas do agendamento no período                   | 3          |
| Janelas em que a publicação rodou                   | 1          |
| Atraso da que rodou                                 | 2 h 03 min |
| Publicações por push que deram certo no período     | 6          |
| Duração das cinco publicações mais recentes         | 7 a 12 min |
| Intervalo entre as duas janelas do dia              | 12 h       |
| Idade da coleta a partir da qual o leitor é avisado | 48 h       |

Os números dizem três coisas. O agendador sozinho não garante as duas coletas do dia: de três janelas, duas não rodaram, e nenhuma deixou rastro, porque uma execução que não começa não falha. O site só esteve em dia nesses três dias porque houve push na `main`: num dia sem mudança, uma janela perdida deixa a coleta com 24 horas, e duas seguidas, com 36, ainda sem aviso ao leitor. E a idade da coleta pode ser lida de fora: toda página traz o momento em que os dados foram coletados, o mesmo que o aviso de dado parado lê no navegador.

Falta alguém de fora do GitHub olhar esse momento e pedir a publicação que o agendador não pediu. A issue [#56](https://github.com/ryanvmorais/falhaviva/issues/56) acompanha esta spec.

## Objetivos

- Pedir uma publicação quando a coleta no ar tem mais de 13 horas, por um relógio que não é o do GitHub.
- Manter a coleta com pouco mais de 14 horas, no máximo, quando só o agendador falha.
- Passar o pedido pelos mesmos portões de qualquer publicação: nada é enviado por fora do workflow.
- Dar à credencial nova o menor alcance que ainda dispara um workflow, e guardá-la fora do repositório e do GitHub Actions.
- Não pedir mais publicações do que o necessário quando uma delas falha.

## Não-objetivos

- Trocar o agendamento do GitHub, mudar os horários dele ou acrescentar janelas: ele continua o gatilho principal.
- Coletar, gerar ou enviar o site de fora do GitHub Actions: o disparo só pede.
- Publicar com o GitHub Actions ou a API do GitHub fora do ar.
- Religar o workflow de publicação quando ele está desligado, pelo GitHub ou por quem mantém.
- Mudar o aviso de dado parado da spec 004, que continua a resposta para quando tudo parou.
- Alerta por e-mail ou por outro canal quando o disparo falha.
- Guardar o histórico das conferências ou mostrá-lo numa página.

## Personas

- **Quem programa:** quer que o painel não fique um dia inteiro parado porque um agendamento falhou.
- **Quem mantém o projeto:** quer que uma janela perdida seja coberta sem abrir o GitHub, e que a credencial nova não sirva para mais do que pedir uma publicação.
- **Quem contribui ou faz um fork:** quer rodar a suíte sem conta de hospedagem e sem token, e que o próprio fork não peça nada ao repositório de origem.

## Requisitos funcionais

### RF-01 — Conferir a idade da coleta

- **Given** o disparo de reserva no ar
  **When** passa uma hora
  **Then** ele pede a página inicial do site, no domínio real, e lê dela o momento da coleta: o mesmo que o aviso de dado parado usa.
- **Given** o momento da coleta
  **When** ele é comparado com o relógio da hospedagem
  **Then** a idade da coleta é a diferença entre os dois.

### RF-02 — Pedir a publicação

- **Given** uma coleta com mais de 13 horas
  **When** a conferência roda
  **Then** ela pede ao GitHub uma execução do workflow de publicação na `main`, pelo mesmo gatilho do disparo à mão (RF-02 da spec 004).
- **Given** uma coleta com 13 horas ou menos
  **When** a conferência roda
  **Then** nada é pedido, e nenhuma consulta é feita ao GitHub.
- **Given** o pedido
  **When** ele é feito
  **Then** não leva opção nenhuma: a comparação com o que está no ar (RF-05 da spec 004) nunca é pulada por ele.
- **Given** a execução que o pedido cria
  **When** ela roda
  **Then** passa pelo portão de qualidade, pela coleta, pela comparação e pela conferência no ar, como a agendada.

### RF-03 — Não repetir o pedido

- **Given** uma coleta com mais de 13 horas e uma publicação na fila ou em andamento, por qualquer gatilho
  **When** a conferência roda
  **Then** nada é pedido.
- **Given** uma coleta com mais de 13 horas e a publicação mais recente criada há menos de 3 horas, por qualquer gatilho e com qualquer resultado
  **When** a conferência roda
  **Then** nada é pedido.
- **Given** uma coleta com mais de 13 horas e a publicação mais recente criada há 3 horas ou mais, já terminada
  **When** a conferência roda
  **Then** uma publicação é pedida.

### RF-04 — Recusar o que não pôde ser lido

- **Given** a página inicial que não responde, que responde com um código diferente de 200, que redireciona, ou que passa do limite de tamanho ou de tempo
  **When** a conferência a lê
  **Then** nada é pedido, e a conferência falha e diz o motivo.
- **Given** a página sem o momento da coleta, com mais de um, ou com ele fora da forma `AAAA-MM-DDTHH:MM:SS.mmmZ`
  **When** a conferência a lê
  **Then** nada é pedido, e a conferência falha: um momento ilegível nunca é lido como uma coleta velha.
- **Given** um momento da coleta posterior ao relógio da hospedagem
  **When** a idade é calculada
  **Then** nada é pedido, e a conferência falha.
- **Given** a lista de execuções do GitHub que não pôde ser lida ou que veio fora da forma
  **When** a conferência precisa dela (RF-03)
  **Then** nada é pedido, e a conferência falha e diz o motivo.

### RF-05 — Guardar o token

- **Given** o token do GitHub
  **When** ele é criado conforme a documentação
  **Then** alcança só este repositório, só com a permissão que dispara um workflow, e tem prazo de validade de até um ano.
- **Given** o token
  **When** o disparo roda
  **Then** ele só existe como segredo do disparo na hospedagem: não está no repositório, não é segredo nem variável do GitHub Actions, e nenhum workflow o lê.
- **Given** um pedido que leva o token
  **When** ele sai
  **Then** vai só ao endereço fixo da API do GitHub, e nenhum redirecionamento é seguido.
- **Given** uma falha em qualquer ponto
  **When** ela é registrada
  **Then** o registro não traz o token, nem o corpo ou um cabeçalho de nenhuma resposta.
- **Given** o token vencido, recusado ou ausente
  **When** a coleta passa de 13 horas
  **Then** nada é publicado por ele, a conferência falha e diz que falta a credencial ou que o GitHub a recusou, e o agendamento do GitHub segue como antes.

### RF-06 — Não ter porta de entrada

- **Given** o disparo no ar
  **When** qualquer endereço é pedido por qualquer pessoa
  **Then** nenhum o faz rodar: ele só roda pelo relógio da hospedagem.
- **Given** o endereço que a hospedagem dá por padrão a um projeto e os de pré-visualização
  **When** são abertos
  **Then** não existem para o disparo.

### RF-07 — Registrar cada conferência

- **Given** uma conferência
  **When** ela termina
  **Then** deixa na hospedagem uma linha com o resultado: coleta em dia, publicação pedida, pedido dispensado por haver publicação recente, ou a falha com o motivo.
- **Given** a linha
  **When** ela é escrita
  **Then** só leva textos fixos, o momento da coleta já conferido na forma, idades e códigos de resposta: nenhum trecho da página nem de uma resposta.

### RF-08 — Ir ao ar pela `main`

- **Given** o código e a configuração do disparo
  **When** alguém clona o repositório
  **Then** estão nele, e a ferramenta que o envia é a mesma do site, na versão travada.
- **Given** uma mudança no disparo que chega à `main`
  **When** a publicação seguinte roda
  **Then** o disparo no ar passa a ser o da `main`, enviado com a credencial da hospedagem, que continua só nos passos que enviam.
- **Given** o envio do disparo
  **When** ele acontece
  **Then** o token do GitHub não passa por ele: o segredo gravado na hospedagem é mantido.
- **Given** uma falha no envio do disparo
  **When** a execução termina
  **Then** ela fica vermelha, e o site já enviado não é desfeito.

### RF-09 — Não atrapalhar o fork nem a contribuição

- **Given** um fork que não foi adaptado para publicar
  **When** o tempo passa
  **Then** nada dele é enviado a hospedagem nenhuma, e nada pede publicação a este repositório.
- **Given** o repositório clonado
  **When** a suíte roda
  **Then** os testes do disparo rodam sem conta de hospedagem, sem token e sem rede.

### RF-10 — Documentar o disparo

- **Given** quem clonou o repositório
  **When** lê a documentação da publicação
  **Then** encontra o disparo de reserva entre os gatilhos, quando ele age e o que ele lê, o nome do segredo que ele espera e o alcance que o token deve ter, o que acontece quando o token vence e o que trocar num fork.

## Requisitos não funcionais

### RNF-01 — Nenhuma dependência nova

O pacote Python não muda. O disparo usa só o que a plataforma da hospedagem oferece, sem pacote de terceiros, e a ferramenta que o envia é a que o projeto já trava.

### RNF-02 — Custo e cota

O disparo cabe no plano gratuito da hospedagem: uma conferência por hora, com no máximo três pedidos de rede cada uma. Com a coleta em dia, ele não gasta nenhuma consulta do GitHub. Uma publicação pedida por ele custa as mesmas consultas de qualquer outra.

### RNF-03 — Saídas fixas

O disparo só fala com dois endereços, escritos no código: a página inicial do site e a API do GitHub para este repositório. Nada lido da página ou de uma resposta entra num endereço, num cabeçalho ou no corpo de um pedido.

### RNF-04 — Leitura com limite

Toda resposta tem limite de tamanho e de tempo, e nenhum redirecionamento é seguido.

### RNF-05 — Sem estado e sem dado de leitor

O disparo não guarda nada de uma conferência para a seguinte: cada uma decide pelo que lê na hora. Ele não recebe visita nenhuma, e o registro dele não tem dado de leitor. Os registros de acesso do site seguem desligados.

### RNF-06 — A publicação não muda

Os gatilhos, as permissões, a trava de uma publicação por vez e os portões do workflow de publicação continuam os da spec 004. O workflow só ganha o envio do disparo.

## Decisões resolvidas

Decisões de projeto, de 2026-12-03:

1. **O disparo de reserva roda na hospedagem do site,** num Worker da Cloudflare com gatilho de relógio. É um agendador que não depende do GitHub, e não pede conta nem serviço novo.
2. **Quem decide é a página no ar,** e não a lista de execuções do GitHub. A página é o que o leitor vê: uma execução verde que não enviou, ou um envio desfeito na hospedagem, não enganam a conferência.
3. **O limite é de 13 horas:** as 12 do intervalo entre as janelas e 1 de tolerância ao atraso comum do agendador. Um atraso maior que esse gera uma publicação a mais, que não faz mal.
4. **O pedido é o gatilho manual do workflow,** com um token de granularidade fina. A permissão que ele pede, a de Actions com escrita, não deixa escrever no repositório. O outro gatilho que a API oferece pede escrita no conteúdo.
5. **O token tem validade de até um ano,** embora o GitHub aceite um sem prazo: um token esquecido deixa de valer sozinho.

Da revisão dos requisitos, na mesma data:

6. **Dois pedidos ficam a pelo menos 3 horas um do outro** (contra 6). Uma falha que persiste gera no máximo 8 pedidos por dia, e uma falha passageira é coberta em 3 horas.
7. **A conferência roda de hora em hora.** Mais vezes encurta pouco a espera e multiplica as leituras da página.
8. **O disparo vai ao ar pelo workflow de publicação** (contra o envio à mão). O que está no ar é sempre o da `main`, e a versão não depende de alguém lembrar de enviar.

## Perguntas em aberto

Nenhuma.

## Testes

### RF-11 — Suíte do disparo

- **Given** cada recusa dos RF-03, RF-04 e RF-05
  **When** a suíte roda
  **Then** há um teste com o caso recusado e o controle positivo, com o mesmo caso na forma aceita.
- **Given** a decisão de pedir
  **When** a suíte roda
  **Then** ela é testada com o relógio e as respostas injetados: no limite exato das 13 horas e um instante depois, com uma publicação em andamento, com uma criada há menos de 3 horas e com uma criada há 3 horas exatas.
- **Given** uma página gerada pelo pacote
  **When** a suíte roda
  **Then** o disparo lê dela o momento da coleta: mudar a marca na página sem mudar a leitura do disparo reprova.
- **Given** a configuração do disparo e os workflows
  **When** a suíte roda
  **Then** ela confere o relógio, a falta de endereço público, os dois endereços de saída, que o token não aparece em workflow nenhum e que a credencial da hospedagem só existe nos passos que enviam.
- **Given** a suíte inteira
  **When** ela roda
  **Then** nenhuma consulta sai da máquina e nenhuma espera é real.

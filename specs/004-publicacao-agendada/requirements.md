---
feature: Publicação agendada, com cabeçalhos, conferência no ar e aviso de dado velho
status: em andamento
date: 2026-12-01
related:
  - 001-coleta-e-classificacao/requirements.md
  - 003-paginas/requirements.md
origin: conception
---

# 004 — Publicação agendada

## Contexto e problema

As specs [001](../001-coleta-e-classificacao/requirements.md) e [003](../003-paginas/requirements.md) coletam os dados e geram o site, por dois comandos rodados à mão. Nada está no ar.

Medido no modelo de 30/11/2026, sobre os doze meses que ele cobre, e, no espelho do catálogo, nas últimas 100 atualizações até 01/12/2026, em horas de Brasília:

| Medida                                              | Valor |
| --------------------------------------------------- | ----- |
| Dias com item novo no catálogo                      | 154   |
| Intervalos de 1 a 3 dias entre dois desses dias     | 119   |
| Intervalos de 4 a 6 dias                            | 31    |
| Intervalos de 7 a 9 dias                            | 3     |
| Atualizações do espelho do catálogo entre 11h e 20h | 92 %  |
| Consultas de uma coleta (o catálogo e uma por CVE)  | 345   |
| Consultas por hora do token do GitHub Actions       | 1.000 |
| Arquivos do site gerado, só em português            | 118   |

Os números dizem quatro coisas. O catálogo muda quase sempre à tarde: uma coleta só, de madrugada, o mostraria com 13 horas de atraso na mediana, e duas, às 5h17 e às 17h17, com 4. Ele passa dias sem novidade, e por isso a idade do dado é a da **coleta**, não a do item mais recente. Cabem duas coletas por hora, e não três. E o site é pequeno para qualquer hospedagem de arquivos.

Publicar sozinho, sem ninguém olhando, cria riscos que os dois comandos não têm. O agendamento do GitHub pode atrasar ou descartar uma execução, e é desligado num repositório público depois de 60 dias sem atividade. Uma página parada parece igual a uma atual, e o leitor concluiria que não houve falha nova. Um catálogo encolhido por erro da fonte apagaria páginas que tinham endereço estável. E a hospedagem pode servir algo diferente do que foi gerado.

## Objetivos

- Publicar o site duas vezes por dia, e a cada mudança que o altere, sem trabalho manual.
- Nunca pôr no ar um site pela metade, de um commit reprovado ou sem a medição esperada.
- Servir cada página com os cabeçalhos de segurança, e conferir no ar que chegaram.
- Avisar o leitor, na própria página, quando a atualização parou.
- Avisar quem mantém quando a publicação falha e quando falta um texto.
- Deixar claro como voltar atrás.

## Não-objetivos

- Os textos em inglês do glossário.
- Imagem social, post de lançamento e endereço do site na página do repositório.
- Mudar a coleta, a classificação, as ações ou os textos das specs anteriores.
- Guardar os dados de cada dia, ou publicar o modelo em JSON.
- Monitoramento externo, página de status e alerta por e-mail ao leitor.
- Impedir que o GitHub desligue o agendamento.
- Desfazer uma publicação automaticamente.
- Ambiente de pré-visualização por pull request.

## Personas

- **Quem programa:** quer confiar que o que lê é de hoje ou saber que não é.
- **Quem chega por uma busca pela CVE:** quer que o endereço continue existindo.
- **Quem mantém o projeto:** quer saber que algo falhou sem abrir o site todo dia, e o que falta escrever.
- **Quem contribui ou faz um fork:** quer que o CI funcione sem credencial e que o próprio fork não tente publicar.

## Requisitos funcionais

### RF-01 — Publicar duas vezes por dia

- **Given** o agendamento ativo
  **When** chega uma das duas horas do dia, 5h17 e 17h17 de Brasília
  **Then** o site é coletado, gerado, publicado e conferido, sem intervenção; o agendador do GitHub pode atrasar o início.
- **Given** a publicação
  **When** ela coleta
  **Then** usa o token que o GitHub Actions dá à execução, só de leitura, e nenhum token pessoal.
- **Given** um fork
  **When** chega uma das horas
  **Then** nada é publicado.

### RF-02 — Publicar uma mudança

- **Given** um commit na `main` que altera o que vai ao ar (o pacote, os textos, os estáticos ou a própria publicação)
  **When** ele chega à `main` e passa no portão de qualidade
  **Then** o site é publicado, com uma coleta nova.
- **Given** um commit na `main` que não altera o que vai ao ar
  **When** ele chega à `main`
  **Then** nada é publicado, e nenhuma consulta é gasta.
- **Given** a necessidade de publicar de novo sem commit
  **When** quem mantém dispara a publicação à mão, a partir da `main`
  **Then** ela roda como a agendada.

### RF-03 — Só publicar o que passou

- **Given** um commit da `main` que não passa no portão de qualidade
  **When** a publicação roda, por qualquer gatilho
  **Then** ela para antes de coletar e diz o motivo.
- **Given** uma falha na coleta ou na geração
  **When** a execução termina
  **Then** ela falha, e o site no ar continua o de antes.
- **Given** um pull request, de dentro ou de fora do repositório
  **When** qualquer workflow roda
  **Then** nada é publicado, e nenhum segredo da hospedagem está ao alcance.

### RF-04 — Uma publicação por vez

- **Given** uma publicação em andamento
  **When** outra é disparada
  **Then** a segunda espera, a primeira não é interrompida, e de várias à espera só a mais nova roda.
- **Given** uma execução cujo commit ficou para trás, porque a ponta da `main` já altera o que vai ao ar
  **When** chega a hora de enviar
  **Then** nada é enviado, e a execução diz que a do commit mais novo cuida do site.
- **Given** uma ponta da `main` mais nova que não altera o que vai ao ar
  **When** chega a hora de enviar
  **Then** o envio segue.

### RF-05 — Não apagar páginas por engano

- **Given** o mapa do site no ar e o site gerado
  **When** mais de 5 páginas de falha que estão no ar não existem no gerado
  **Then** nada é enviado, e a execução falha e diz quais são.
- **Given** até 5 páginas que deixam de existir
  **When** a publicação segue
  **Then** a execução diz quais são.
- **Given** o mapa do site que não pôde ser lido
  **When** a conferência roda
  **Then** nada é enviado: a falta dele não é lida como um site vazio.
- **Given** a primeira publicação, ou uma remoção intencional
  **When** quem mantém dispara à mão e pede para publicar sem essa comparação
  **Then** ela é pulada só nessa execução.

### RF-06 — Servir com cabeçalhos

- **Given** qualquer página no ar, inclusive a de erro
  **When** ela é pedida
  **Then** a resposta traz a política de segurança de conteúdo da spec 003, `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, uma `Permissions-Policy` que nega o que o site não usa, `Cross-Origin-Opener-Policy` e `Cross-Origin-Resource-Policy` de mesma origem.
- **Given** um arquivo de `/estaticos/<impressão>/`
  **When** ele é pedido
  **Then** a resposta permite cache de um ano, sem revalidar.
- **Given** uma página, o RSS, o mapa do site ou o `robots.txt`
  **When** é pedido
  **Then** a resposta manda revalidar a cada visita.
- **Given** o comando de geração
  **When** ele roda
  **Then** os cabeçalhos saem dele, com a política que vale para aquela geração (com ou sem medição), e não de um texto mantido à parte.

### RF-07 — Responder pelos endereços

- **Given** `http://` em vez de `https://`
  **When** qualquer endereço é pedido
  **Then** a resposta redireciona, sem conteúdo.
- **Given** um endereço que não existe
  **When** ele é pedido
  **Then** a resposta é 404, com a página de erro no idioma do endereço (o português, enquanto só ele existir).
- **Given** o endereço de uma página sem a barra do fim
  **When** ele é pedido
  **Then** a resposta redireciona para o endereço canônico.
- **Given** os arquivos internos da geração (a marca da pasta e o arquivo de cabeçalhos)
  **When** são pedidos
  **Then** a resposta é 404.
- **Given** o endereço que a hospedagem dá por padrão ao projeto e os de pré-visualização
  **When** são abertos
  **Then** não servem o site: ele existe num domínio só.

### RF-08 — Conferir o que está no ar

- **Given** um envio concluído
  **When** a conferência roda, na mesma execução
  **Then** ela pede ao domínio real a inicial, a lista, o glossário, a página da falha mais recente, o RSS, o mapa do site, cada estático e um endereço que não existe, e compara o corpo, byte a byte, com o gerado, e os cabeçalhos com os do RF-06.
- **Given** uma resposta ainda da versão anterior
  **When** a conferência a lê
  **Then** espera e tenta de novo, até um prazo total; status e cabeçalho errados reprovam na hora, menos um erro do servidor (500 ou mais) e um 404 onde se esperava outro código, que são pedidos de novo no mesmo prazo.
- **Given** uma diferença
  **When** a conferência termina
  **Then** a execução falha e mostra cada verificação, e o envio não é desfeito.
- **Given** a resposta do domínio
  **When** ela é lida
  **Then** tem limite de tamanho e de tempo, e nenhum redirecionamento é seguido.

### RF-09 — Medição obrigatória no ar

- **Given** a publicação sem o identificador de medição, ou com ele fora da forma
  **When** ela começa
  **Then** falha antes de coletar e diz qual variável está errada.
- **Given** o identificador
  **When** a publicação o usa
  **Then** ele vem da configuração do ambiente de publicação, e não está escrito no repositório.

### RF-10 — Guardar os segredos

- **Given** a credencial da hospedagem
  **When** a publicação roda
  **Then** ela só existe no ambiente de publicação, que só aceita a `main`, e só no passo que envia.
- **Given** a ferramenta que envia
  **When** ela é instalada
  **Then** isso acontece num passo sem a credencial, numa versão fixa, com a espera de 7 dias valendo também para as dependências dela.
- **Given** a credencial
  **When** ela é criada conforme a documentação
  **Then** alcança uma conta e uma zona, com as permissões mínimas para enviar.

### RF-11 — Avisar o leitor que o dado parou

- **Given** uma página cuja coleta tem mais de 48 horas, pelo relógio do navegador
  **When** ela é aberta
  **Then** aparece, acima do conteúdo, a data em que os dados pararam, que falhas mais novas podem não estar ali, e a ligação para o catálogo KEV.
- **Given** uma página com 48 horas ou menos
  **When** ela é aberta
  **Then** o aviso não aparece, nem para leitor de tela.
- **Given** o aviso
  **When** a página é pintada pela primeira vez
  **Then** ele já está no lugar: nada se desloca depois.
- **Given** um navegador sem script
  **When** a página é aberta
  **Then** o aviso não aparece, e a data dos dados continua no rodapé.
- **Given** uma data ilegível na página ou um relógio anterior à coleta
  **When** o aviso é calculado
  **Then** ele não aparece, e nada quebra.
- **Given** qualquer página, inclusive a de erro, em qualquer dos idiomas
  **When** ela é gerada
  **Then** traz o aviso no próprio idioma.

### RF-12 — Avisar quem mantém

- **Given** uma publicação que falha
  **When** a execução termina
  **Then** ela fica vermelha no GitHub, com a etapa e o motivo, e o aviso segue pelos meios do próprio GitHub.
- **Given** pendências no relatório da coleta
  **When** a execução termina
  **Then** ela mostra quantas são, por tipo, num aviso da execução que não a reprova, e a lista fica no log.
- **Given** um dado de fonte no relatório
  **When** ele é escrito no log ou no resumo da execução
  **Then** aparece como texto: nem comando do GitHub Actions, nem marcação.

### RF-13 — Voltar atrás

- **Given** uma publicação ruim
  **When** quem mantém segue a documentação
  **Then** encontra dois caminhos: reverter o commit por pull request, e voltar à versão anterior na hospedagem; e sabe que a próxima publicação agendada refaz a da `main`.

### RF-14 — Dizer por onde relatar

- **Given** o site no ar
  **When** `/.well-known/security.txt` é pedido
  **Then** ele traz, na forma da RFC 9116, o formulário de relato privado do repositório, a política de segurança, os idiomas, o endereço canônico e uma validade de 90 dias a partir da coleta.

### RF-15 — Medir o desempenho

- **Given** uma publicação conferida
  **When** ela termina
  **Then** o endereço real é medido no celular e no desktop, e o relatório fica guardado na execução.
- **Given** uma medida abaixo do limite
  **When** a execução termina
  **Then** ela o mostra, sem desfazer o envio. A medição nunca é check obrigatório de pull request.

### RF-16 — Documentar a publicação

- **Given** quem clonou o repositório
  **When** lê a documentação
  **Then** encontra o que dispara uma publicação, o que ela confere, o que o ambiente precisa ter, como publicar o próprio fork noutro domínio e como voltar atrás.

## Requisitos não funcionais

### RNF-01 — Sem dependência de runtime no Python

O pacote não ganha dependência de runtime. A ferramenta que envia o site fica fora do `uv.lock` e do pacote.

### RNF-02 — Permissões mínimas

Todo job novo declara só leitura do repositório. Toda Action é fixada por SHA completo, e nenhum dado de evento, de fonte ou de entrada manual é interpolado num comando.

### RNF-03 — Nada acrescentado no caminho

O que chega ao leitor são os bytes gerados. A hospedagem não injeta script, não reescreve a página e não guarda registro de acesso.

### RNF-04 — Custo e cota

A hospedagem cabe no plano gratuito. A publicação inteira termina em até 20 minutos, e duas delas cabem na cota de uma hora.

### RNF-05 — A geração continua determinística

O mesmo modelo, os mesmos textos e a mesma configuração dão os mesmos bytes, com os cabeçalhos e o `security.txt` incluídos. Só o navegador lê o relógio.

### RNF-06 — Aviso acessível e sem inline

O aviso de dado velho segue o RNF-03, o RNF-04 e o RNF-05 da spec 003, e nenhuma informação dele depende só de cor.

## Decisões resolvidas

Anteriores a esta spec, de 2026-11-30:

1. **Site estático, sem servidor:** Workers Static Assets da Cloudflare, no domínio `falhaviva.ryanmorais.com.br`.
2. **Coleta que falha não publica.**
3. **Sem branch de dados:** cada publicação coleta de novo.
4. **O aviso de dado velho é a resposta ao agendamento que para,** e não um commit artificial para mantê-lo vivo.
5. **Os registros de acesso da hospedagem ficam desligados.**

De 2026-12-01:

6. **O aviso aparece depois de 48 horas.** Com duas coletas por dia, é preciso perder três execuções seguidas e atrasar a quarta: é uma parada, e não um atraso. Com 48 horas, o leitor tomaria por atual, por mais um dia, um dado parado.
7. **Publicar também a cada mudança,** e não só nas duas horas agendadas: uma correção de texto entra no mesmo dia. Custa 345 consultas por publicação; a terceira na mesma hora pode falhar por cota, e o site fica como estava.
8. **O site é indexável desde a primeira publicação,** só em português. O inglês entra depois, com as marcações de idioma.
9. **Cinco páginas é o limite do RF-05.** A CISA raramente remove um item; uma regra nova do mapa pode tirar alguns de uma vez.
10. **O `security.txt` e a medição de desempenho entram aqui:** são pequenos e dependem do site no ar.
11. **Duas coletas por dia, às 5h17 e às 17h17 de Brasília** (contra uma, de madrugada). A mediana de espera cai de 12,9 para 3,9 horas, o pior caso, de 19,5 para 11,9, e uma execução perdida é coberta pela outra no mesmo dia.

## Perguntas em aberto

Nenhuma.

## Testes

### RF-17 — Suíte da publicação

- **Given** cada recusa dos RF-03, RF-05, RF-08 e RF-09
  **When** a suíte roda
  **Then** há um teste com o caso recusado e o controle positivo, com o mesmo caso na forma aceita.
- **Given** os workflows
  **When** a suíte roda
  **Then** ela confere os gatilhos, as permissões, as versões fixas, a trava de uma publicação por vez e que a credencial só aparece no passo que envia.
- **Given** a conferência no ar
  **When** a suíte roda
  **Then** ela é testada com respostas e relógio injetados: a certa, a da versão anterior que depois muda, a de cabeçalho ausente, a grande demais e a que não responde.
- **Given** o cálculo do aviso
  **When** a suíte roda
  **Then** ele é testado sem navegador real, no limite exato das 48 horas, um instante depois, com data ilegível e com relógio adiantado e atrasado.
- **Given** o aviso em cada tela
  **When** ele é comparado com a seção "Desenho" do design, a 390 e a 1280 px, nos dois temas
  **Then** não há diferença.
- **Given** o site no ar
  **When** ele é aberto num navegador real
  **Then** a política não acusa erro, nenhum pedido sai para fora antes do aceite, e o cookie do consentimento vale no domínio-pai.
- **Given** a suíte inteira
  **When** ela roda
  **Then** nenhuma consulta sai da máquina e nenhuma espera é real.

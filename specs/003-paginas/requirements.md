---
feature: Páginas do painel, com escolha de tecnologias, dois idiomas e medição só com consentimento
status: em andamento
date: 2026-11-30
related:
  - 001-coleta-e-classificacao/requirements.md
  - 002-explicacoes/requirements.md
origin: conception
---

# 003 — Páginas

## Contexto e problema

As specs [001](../001-coleta-e-classificacao/requirements.md) e [002](../002-explicacoes/requirements.md) produzem um modelo em JSON com as falhas exploradas, a classificação, o resumo, os tipos e a ação de cada uma. Ninguém o lê: não há página.

Medido no modelo de 30/11/2026:

| Medida                                              | Itens |
| --------------------------------------------------- | ----- |
| Itens do período                                    | 344   |
| Que atingem quem programa                           | 100   |
| Destes, que entraram nas últimas 26 semanas         | 70    |
| Destes, que entraram nas últimas 3 semanas          | 13    |
| Com ação `atualizar` e mais de uma faixa de versões | 12    |
| Com ação `atualizar` e mais de um pacote            | 6     |
| Sem nenhum tipo                                     | 9     |
| Maior número de pacotes num item                    | 42    |
| Itens que não atingem quem programa                 | 244   |

Cada um dos 100 itens tem uma só tecnologia, e a tecnologia com mais itens tem 23. Quem usa duas ou três delas quer ver poucos itens por semana, não cem.

Os números também dizem onde a página pode enganar. Com mais de uma faixa, "atualize para a versão X" estaria errado para parte dos leitores. E o catálogo não é publicado todo dia: numa segunda-feira, "nenhuma falha nova nesta semana" diria só que a CISA ainda não publicou.

## Objetivos

- Mostrar a quem programa, na primeira tela, o que entrou no catálogo de exploradas e atinge o que essa pessoa usa.
- Dar a cada falha que atinge quem programa uma página estável, com o que fazer antes da explicação.
- Publicar o glossário como leitura própria, ligado às falhas.
- Gerar tudo como HTML pronto a partir do modelo, legível sem script e sem servidor.
- Preparar os dois idiomas, com paridade conferida por teste.
- Medir audiência só com consentimento, e não mandar nada a terceiros antes dele.

## Não-objetivos

- Publicação, agendamento, cabeçalhos HTTP no ar e aviso de dado velho.
- Os textos em inglês do glossário.
- Um texto de destaque escrito a cada semana.
- Imagem social de cada página.
- Busca por texto, conta, alerta por e-mail e comentários.
- Dizer se a versão que alguém usa é vulnerável, ou receber lista de dependências.
- Mudar o modelo, a classificação ou os textos das specs anteriores.
- Página própria de política de privacidade: vale a do site do domínio-pai.

## Personas

- **Quem programa:** quer marcar o que usa uma vez e, a cada visita, ver só o que interessa.
- **Quem chega por uma busca pela CVE:** quer saber, sem rolar a tela, se precisa agir e como.
- **Quem está aprendendo:** quer ir de uma falha real ao tipo dela, e do tipo a outras falhas reais.
- **Quem usa teclado, leitor de tela ou celular:** quer a mesma informação e os mesmos controles.
- **Quem não quer ser medido:** quer ler tudo sem aceitar nada.

## Requisitos funcionais

### RF-01 — Gerar o site por um comando

- **Given** um modelo válido e uma pasta de saída
  **When** o comando de geração roda
  **Then** ele grava o site inteiro nessa pasta, diz quantas páginas gerou e termina com código 0.
- **Given** o mesmo modelo, os mesmos textos e a mesma configuração
  **When** o site é gerado duas vezes
  **Then** os arquivos são os mesmos, byte a byte.
- **Given** uma falha em qualquer etapa
  **When** o comando termina
  **Then** o código é diferente de zero, a mensagem diz a etapa, e o que já estava na pasta de saída fica intacto.

### RF-02 — Não confiar no modelo

- **Given** um modelo com outra versão de formato, um campo que falta, de outro tipo ou fora da forma
  **When** o comando o lê
  **Then** ele falha e aponta o campo, sem gerar nada.
- **Given** um identificador que vira nome de pasta ou endereço (CVE, código de verbete ou de tecnologia)
  **When** o comando o usa
  **Then** ele passa antes pela conferência de forma fechada.
- **Given** um texto do modelo com `<`, `>`, `&` ou aspas
  **When** ele entra numa página ou no RSS
  **Then** aparece como texto, nunca como marcação.
- **Given** um endereço do modelo que não é `https`
  **When** o comando o lê
  **Then** ele falha, sem gerar o link.

### RF-03 — Responder o que entrou

- **Given** o modelo
  **When** a página inicial é gerada
  **Then** ela traz o título, quantas falhas entraram na semana de referência e quantas delas atingem quem programa.
- **Given** a data de publicação do catálogo e a data de entrada mais recente
  **When** a semana de referência é calculada
  **Then** ela é a semana, de segunda a domingo, da mais tardia das duas, e aparece pelas datas ("semana de 23 a 29 de novembro"), nunca só como "esta semana".
- **Given** a semana de referência e as duas anteriores
  **When** a lista é gerada
  **Then** cada semana tem título próprio, e cada falha mostra nome, CVE, tecnologia, data de entrada, resumo, tipo principal e ação, com ligação para a página dela e para o verbete.
- **Given** uma semana sem falha
  **When** a lista é gerada
  **Then** a semana aparece e diz que não houve nenhuma.
- **Given** falhas anteriores às três semanas
  **When** a lista termina
  **Then** uma ligação diz quantas são e leva à lista completa (RF-11).
- **Given** uma falha sem resumo
  **When** ela é mostrada em português
  **Then** aparece a descrição original, marcada como texto em inglês.

### RF-04 — O registro é o seletor

- **Given** as 26 semanas até a de referência
  **When** o registro é gerado
  **Then** há uma linha por tecnologia, com um tremor em cada semana com falha, de altura proporcional à quantidade, e com o número da semana de referência em texto.
- **Given** a tecnologia `outras` sem nenhum item no período coberto
  **When** o registro é gerado
  **Then** a linha dela não aparece.
- **Given** uma linha do registro
  **When** alguém a marca ou desmarca, por toque, mouse ou teclado
  **Then** o estado é anunciado, a lista e a contagem passam a considerar só o que está marcado, e a contagem nova é anunciada.
- **Given** nenhuma linha marcada
  **When** a página é mostrada
  **Then** ela considera todas as tecnologias; esse é o estado da primeira visita.
- **Given** alguma linha marcada
  **When** alguém usa "Limpar"
  **Then** todas são desmarcadas.

### RF-05 — Guardar a escolha só no navegador

- **Given** uma escolha feita
  **When** a pessoa volta à página, em qualquer dos dois idiomas
  **Then** a escolha está aplicada.
- **Given** uma escolha guardada com um código que não existe, ou um valor adulterado
  **When** a página a lê
  **Then** ela ignora o que não reconhece e segue.
- **Given** um navegador sem armazenamento disponível
  **When** alguém marca uma linha
  **Then** a escolha vale para a página aberta, e nada quebra.
- **Given** uma escolha, guardada ou não
  **When** qualquer página é usada
  **Then** a escolha não sai do navegador: não vai em endereço, cookie nem medição.

### RF-06 — Funcionar sem script

- **Given** um navegador sem script
  **When** qualquer página é aberta
  **Then** todo o conteúdo está lá, a lista mostra todas as tecnologias, e nenhum controle que dependa de script aparece.

### RF-07 — Explicar uma falha

- **Given** um item que atinge quem programa
  **When** o nome dele aparece em qualquer página ou no RSS
  **Then** é o fabricante seguido do produto, ou só o produto quando ele contém o nome do fabricante ou quando a primeira palavra dele já está no nome do fabricante, sem diferenciar maiúsculas.
- **Given** um item que atinge quem programa
  **When** o site é gerado
  **Then** ele tem uma página num endereço que traz a CVE e não muda, nesta ordem: nome e CVE, resumo, tecnologia e data de entrada, registro, ação, pacotes e versões, tipo, fontes, descrição original e outras falhas do mesmo produto.
- **Given** um item que não atinge quem programa
  **When** o site é gerado
  **Then** ele não tem página.
- **Given** o registro da página da falha
  **When** ele é gerado
  **Then** mostra as 26 semanas da tecnologia que terminam na semana em que a falha entrou, e por isso não muda depois.
- **Given** um item marcado pela fonte como usado em ransomware, ou com a marca `sem_suporte`
  **When** a página é gerada
  **Then** ela diz isso junto do resumo, e atribui a informação do ransomware à CISA.
- **Given** um item com mais de um tipo
  **When** a página é gerada
  **Then** o tipo principal aparece aberto, e os outros podem ser abertos.
- **Given** um item sem tipo
  **When** a página é gerada
  **Then** a seção do tipo não aparece.
- **Given** um item com mais de quatro pacotes
  **When** a página é gerada
  **Then** os quatro primeiros aparecem, e os demais ficam num bloco que abre e diz quantos são.
- **Given** as fontes do item
  **When** a página é gerada
  **Then** só entram os endereços que o modelo traz, cada um com o domínio visível.

### RF-08 — Dizer a ação sem passar do que se sabe

- **Given** a ação `atualizar`, com um pacote e uma faixa
  **When** a frase é escrita
  **Then** ela diz o pacote e a versão corrigida.
- **Given** a ação `atualizar`, com mais de um pacote ou mais de uma faixa
  **When** a frase é escrita
  **Then** ela manda para a versão corrigida da faixa de cada um, não escolhe uma versão, e a lista traz cada faixa.
- **Given** uma faixa sem versão corrigida
  **When** ela é listada
  **Then** aparece como "sem correção registrada", mesmo que outra faixa tenha correção.
- **Given** a ação `conter`
  **When** a página é gerada
  **Then** ela traz os passos em ordem: remover a versão maliciosa, trocar as credenciais e só então atualizar.
- **Given** a ação `sem-correcao` ou `aviso`
  **When** a frase é escrita
  **Then** ela manda conferir o aviso, e não afirma que existe nem que não existe correção.
- **Given** qualquer ação
  **When** a página é gerada
  **Then** ela leva ao aviso indicado pela fonte, com o domínio no texto da ligação, e diz que o FalhaViva não verifica a versão instalada.

### RF-09 — Dar o comando que mostra a versão instalada

- **Given** um pacote de um ecossistema com comando definido no design
  **When** ele é listado
  **Then** aparece o comando que mostra a versão instalada, com o nome do pacote.
- **Given** um nome de pacote fora da forma fechada do ecossistema dele
  **When** ele é listado
  **Then** o pacote aparece sem comando.
- **Given** um pacote do ecossistema `actions`, ou de um sem comando definido
  **When** ele é listado
  **Then** aparece sem comando.

### RF-10 — Publicar o glossário

- **Given** os verbetes usados por ao menos um item
  **When** o glossário é gerado
  **Then** cada um aparece com nome, número de falhas, os três textos, os CWEs e todas as falhas dele, da mais recente à mais antiga; os verbetes vêm do mais visto ao menos visto, com o primeiro aberto.
- **Given** um endereço com a âncora de um verbete
  **When** ele é aberto
  **Then** o verbete aparece aberto, inclusive quando a pessoa chega da página de uma falha.

### RF-11 — Listar tudo

- **Given** o período coberto
  **When** a lista completa é gerada
  **Then** ela tem um bloco por mês de entrada, do mais recente ao mais antigo, que abre e fecha, com o primeiro aberto e com as contagens no título.
- **Given** um mês
  **When** o bloco é gerado
  **Then** ele traz primeiro as falhas que atingem quem programa, com nome, CVE, data, tecnologia, tipo principal, ação curta e ligação para a página, e depois os demais itens, numa tabela com CVE, produto, fabricante, data e ligação para o registro no NVD.
- **Given** uma escolha guardada (RF-05)
  **When** a lista completa é aberta
  **Then** as falhas que atingem quem programa seguem a escolha, e a página diz quantas mostra, de quais tecnologias, e permite ver todas, voltar à escolha e mudá-la; as tabelas dos demais itens não mudam.
- **Given** um mês sem falha no que foi marcado
  **When** o bloco é aberto
  **Then** ele diz que não há nenhuma.

### RF-12 — Responder a um endereço que não existe

- **Given** um endereço que não existe
  **When** a página de erro é mostrada
  **Then** ela diz que a página não existe, quais falhas têm página aqui, que uma CVE ausente ainda pode ser perigosa, e leva à inicial e ao catálogo KEV, no idioma do endereço.

### RF-13 — Oferecer RSS

- **Given** as falhas que atingem quem programa
  **When** o RSS é gerado
  **Then** ele traz as mais recentes, com título, resumo, data de entrada e o endereço da página, num identificador que não muda.
- **Given** o RSS gerado
  **When** um leitor de XML o abre
  **Then** ele é bem-formado, qualquer que seja o texto da fonte.

### RF-14 — Cabeçalho e rodapé

- **Given** qualquer página
  **When** ela é gerada
  **Then** o cabeçalho leva à inicial, à lista completa, ao glossário, ao RSS e, se houver, à mesma página no outro idioma.
- **Given** qualquer página
  **When** ela é gerada
  **Then** o rodapé diz o que é o FalhaViva, as duas fontes com a licença de cada uma, a data dos dados, que não há vínculo com a CISA, o GitHub ou a MITRE, a nota da marca CVE com os termos de uso, a licença do código, a política de privacidade e as ligações para o código e para a newsletter do site do domínio-pai.

### RF-15 — Gerar português e inglês com paridade

- **Given** os textos da interface
  **When** a suíte roda
  **Then** português e inglês têm as mesmas chaves e os mesmos campos variáveis em cada texto.
- **Given** um idioma com todos os textos, os da interface e os dos verbetes usados
  **When** o site é gerado
  **Then** ele tem todas as páginas, o português em `/` e o inglês em `/en/`, cada uma ligada à equivalente.
- **Given** um idioma a que falta algum texto
  **When** o site é gerado
  **Then** nenhuma página dele é gerada, nenhuma outra aponta para ele nem o menciona, e o comando diz o que falta.
- **Given** uma página em inglês
  **When** ela mostra o resumo
  **Then** usa a descrição original da fonte.

### RF-16 — Ser encontrado pela CVE

- **Given** qualquer página, menos a de erro
  **When** ela é gerada
  **Then** tem título e descrição próprios, endereço canônico e, se houver outro idioma, a marcação das alternativas nas duas direções.
- **Given** o site gerado
  **When** o mapa do site é lido
  **Then** ele lista todas as páginas, menos a de erro, e nenhuma que não exista.
- **Given** a página de erro
  **When** ela é gerada
  **Then** pede para não ser indexada.

### RF-17 — Sem identificador, sem medição

- **Given** o identificador de medição ausente do ambiente
  **When** o site é gerado
  **Then** nenhuma página tem script de medição, banner nem "Gerenciar Cookies", e a geração segue; a política continua no rodapé.
- **Given** um identificador presente e fora da forma `G-` com dez letras maiúsculas ou números
  **When** o site é gerado
  **Then** o comando falha e diz qual variável está errada.
- **Given** um identificador válido
  **When** o site é gerado
  **Then** ele vem do ambiente e não está escrito no repositório.

### RF-18 — Pedir consentimento

- **Given** uma pessoa sem escolha registrada
  **When** uma página com medição abre
  **Then** aparece um cartão com o aviso, a ligação para a política, "Recusar" e "Aceitar" do mesmo tamanho e peso, e um botão de fechar que vale como recusa e diz isso no nome acessível.
- **Given** o cartão aberto
  **When** a pessoa usa teclado ou leitor de tela
  **Then** ele é alcançável e anunciado sem tomar o foco, e, ao fechar, o foco volta a um ponto previsível.
- **Given** uma escolha feita
  **When** a pessoa usa "Gerenciar Cookies", no rodapé
  **Then** o cartão reabre, recebe o foco e permite mudá-la.

### RF-19 — Medir só depois do aceite

- **Given** nenhuma escolha, ou a recusa
  **When** qualquer página é usada
  **Then** nenhum pedido sai para terceiros e nenhum cookie de medição existe.
- **Given** o aceite
  **When** ele é gravado
  **Then** só `analytics_storage` é concedido; publicidade, dados para anúncio e personalização continuam negados, e cada página envia uma visualização.
- **Given** a mudança de aceite para recusa
  **When** ela é gravada
  **Then** os cookies de medição são removidos e nada mais é enviado.
- **Given** a escolha
  **When** ela é gravada
  **Then** vai para o cookie `cookies-accepted`, com `true` ou `false`, no domínio-pai, e vale também no site dele; onde esse cookie não pode existir, vai para o armazenamento do navegador e, sem ele, vale só na página aberta.

### RF-20 — Documentar a geração

- **Given** quem clonou o repositório
  **When** lê o README e o guia de contribuição
  **Then** encontra como gerar o site e abri-lo localmente, onde ficam os textos da interface e o que a paridade exige.

## Requisitos não funcionais

### RNF-01 — Sem dependência de runtime no Python

O pacote não ganha dependência de runtime, e a geração não usa a rede.

### RNF-02 — Nada de terceiros antes do aceite

Fontes, estilos, scripts e imagens saem do próprio site. As páginas não enviam o endereço de origem (`Referer`) para fora, e nenhum link externo abre com acesso à janela de origem.

### RNF-03 — Nada inline

Nenhuma página tem script inline, `<style>` ou atributo `style` ou de evento: cabe numa política de segurança de conteúdo sem `unsafe-inline`. O design escreve essa política, com os hosts do Google só quando há medição, e a geração confere cada página contra ela.

### RNF-04 — Acessibilidade

WCAG 2.2 AA: contraste de 4,5:1 nos dois temas, foco visível, alvo de toque de 44 px nos controles e nos títulos da lista, um `main` por página, ordem de títulos sem salto, idioma marcado onde muda e sem rolagem horizontal de 320 a 1280 px. O tema segue o do sistema. Nenhuma informação depende só de cor ou de altura do tremor.

### RNF-05 — Peso

A primeira visita à inicial, sem medição, transfere até 200 KiB comprimidos, com as fontes; cada página da falha, até 150 KiB. A geração mede e falha acima disso. Nenhum elemento se desloca quando a escolha é aplicada, o banner aparece ou a fonte chega (CLS abaixo de 0,1).

### RNF-06 — Fontes com a licença

Archivo e Spline Sans Mono ficam no repositório, em woff2, com o texto da OFL 1.1, a origem, o hash e a forma de as reduzir. Um teste confere o hash.

### RNF-07 — Textos sem exagero

Nenhum texto da interface diz que o painel é completo, que a pessoa está segura ou que o site não usa rastreadores. É critério de revisão, não de teste.

## Decisões resolvidas

Todas de 2026-11-30, as de aparência sobre mockups a 390 e a 1280 px, nos dois temas.

1. **HTML gerado, sem servidor.** A escolha de tecnologias vive só no navegador.
2. **O registro é o seletor** (contra botões à parte e contra uma seção por tecnologia): o gráfico e a escolha ocupam o mesmo lugar. Ele é o único bloco escuro.
3. **Na página da falha, a resposta vem primeiro** (contra a coluna ao lado e contra a explicação antes).
4. **O glossário é uma lista que abre**, com o primeiro verbete aberto.
5. **A página de erro é uma só por idioma**, com o conteúdo ao centro.
6. **O banner é um cartão no canto.** A política é a do site do domínio-pai, com ligação no cartão e no rodapé; aqui não há outra.
7. **Português em `/` e inglês em `/en/`.** Só têm página as falhas que atingem quem programa; as demais ficam em tabela.
8. **Google Analytics 4 com Consent Mode**, negado por padrão.
9. **Uma página só, a lista completa,** reúne as falhas antigas e os itens que não atingem quem programa. É ela o destino de "as anteriores", na inicial, e está no menu. Os meses abrem e fecham (contra tudo aberto com índice): o padrão é o do glossário, e a página não cresce muito com o tempo.
10. **A semana da inicial é a da publicação do catálogo,** dita pelas datas. A semana do calendário mostraria zero toda segunda-feira, até a primeira publicação da CISA.
11. **Um idioma só é gerado quando está completo.** Publicar `/en/` sem o glossário deixaria páginas pela metade, e indexadas.
12. **O verbete lista todas as falhas dele.** O maior tem 8, e assim não é preciso outra tela.
13. **O nome junta fabricante e produto** (RF-07). Na fonte há produtos chamados "Core", "Kernel" e "Multiple Products", que sozinhos não dizem nada. A regra não tem lista de exceções e foi conferida nos 100 itens.

## Perguntas em aberto

Nenhuma.

## Testes

### RF-21 — Suíte das páginas

- **Given** cada ação, com e sem pacote, com uma e com várias faixas, com e sem correção
  **When** a suíte roda
  **Then** há um item que produz a frase certa e um vizinho que produz outra.
- **Given** cada recusa dos RF-02, RF-09 e RF-17
  **When** a suíte roda
  **Then** há um teste com o dado recusado e o controle positivo, com o mesmo dado na forma aceita.
- **Given** um site gerado nos dois idiomas a partir de um modelo de teste
  **When** a suíte roda
  **Then** ela confere que toda ligação interna e toda âncora existem, que nenhuma página tem inline nem recurso de fora, e que as páginas dos dois idiomas se correspondem.
- **Given** a lógica do seletor e a do consentimento
  **When** a suíte roda
  **Then** elas são testadas sem navegador real, com armazenamento, cookie e medição injetados, inclusive quando lançam erro.
- **Given** a suíte inteira
  **When** ela roda
  **Then** nenhuma consulta sai da máquina, nenhuma espera é real e nenhum modelo real é versionado.
- **Given** o site pronto
  **When** ele é conferido num navegador real
  **Then** as páginas passam no axe nos dois temas, de 320 a 1280 px, funcionam por teclado e leitor de tela, e nenhum pedido sai para fora antes do aceite.

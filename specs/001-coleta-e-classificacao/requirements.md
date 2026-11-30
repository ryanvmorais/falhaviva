---
feature: Coleta dos dados públicos e classificação do que atinge quem programa
status: em andamento
date: 2026-11-30
related: []
origin: conception
---

# 001 — Coleta e classificação

## Contexto e problema

O catálogo KEV, da CISA, lista as vulnerabilidades com exploração confirmada, mas é feito para os órgãos federais dos EUA: a maior parte dele trata de roteadores, VPNs, sistemas operacionais de escritório e produtos corporativos. Quem programa precisa achar, no meio disso, o que atinge as bibliotecas, as linguagens, os frameworks e as ferramentas que usa.

Nenhuma fonte sozinha responde. Medido em 30/11/2026, nos 344 itens que entraram no KEV em 12 meses:

| Medida                                                            | Itens |
| ----------------------------------------------------------------- | ----- |
| Com aviso revisado no GitHub Advisory Database (GHSA), com pacote | 34    |
| Com aviso no GHSA não revisado, sempre sem pacote                 | 296   |
| Sem aviso no GHSA                                                 | 14    |
| Que atingem quem programa, com o GHSA e um mapa de fabricantes    | 97    |

Os 97 se espalham por 37 semanas. O GHSA identifica o pacote com precisão, mas cobre só o que é publicado num registro de pacotes, e depois de uma revisão que pode demorar. O PHP, o WordPress, o GitLab e o kernel Linux não passam por ele. Um mapa curado de fabricantes cobre essa parte, com o risco de ficar para trás quando aparece um fabricante novo.

O pacote `falhaviva/` tem só o reconhecimento do identificador CVE.

## Objetivos

- Coletar o catálogo KEV e, para cada CVE do período coberto, o aviso do GHSA.
- Classificar cada CVE: se atinge quem programa, por qual motivo e em quais tecnologias.
- Produzir um modelo de dados em JSON, independente da página, que qualquer apresentação possa ler.
- Falhar de modo visível: coleta incompleta ou dado fora da forma esperada nunca vira um modelo.

## Não-objetivos

- Explicações em português e em inglês, glossário de CWE e textos próprios sobre cada falha.
- Página, RSS, publicação e agendamento.
- Outras fontes (OSV, NVD, EPSS).
- Dizer se a versão que alguém usa é vulnerável.
- Prazo (`dueDate`), ação exigida (`requiredAction`) e triagem forense (`forensicTriage`) do KEV: são regras para órgãos federais dos EUA.
- Histórico anterior à data inicial da cobertura.

## Personas

- **Quem programa:** quer ver só o que atinge as tecnologias que usa, sem ler o catálogo inteiro.
- **Quem escreve a apresentação:** quer um JSON estável e conferido, sem conhecer o formato de cada fonte.
- **Quem mantém o mapa:** quer saber, a cada coleta, quais itens nenhuma regra decidiu.

## Requisitos funcionais

### RF-01 — Coletar o catálogo KEV

- **Given** o catálogo disponível na fonte oficial
  **When** a coleta roda
  **Then** ela obtém a versão e a data de publicação do catálogo e todos os itens dele.
- **Given** um catálogo cujo campo `count` difere do número de itens, ou vazio, ou com uma CVE repetida
  **When** a coleta o lê
  **Then** ela falha e diz qual conferência não passou.

### RF-02 — Conferir a forma de cada item do KEV

- **Given** um item de qualquer data
  **When** a coleta o lê
  **Then** o identificador passa por `eh_identificador_cve` e a data de entrada é uma data ISO válida; se não, a coleta falha e aponta a posição do item.
- **Given** um item dentro do período coberto
  **When** um campo usado pelo modelo falta, tem outro tipo, passa do tamanho máximo ou tem caractere de controle
  **Then** a coleta falha e aponta a CVE e o campo.
- **Given** um item do período com um valor fora da forma `CWE-N` na lista de CWEs
  **When** a coleta o lê
  **Then** a coleta falha, sem limpar nem converter o valor.
- **Given** um item com um campo que o projeto não conhece
  **When** a coleta o lê
  **Then** o campo é ignorado e a coleta segue.

### RF-03 — Cobrir a partir de uma data fixa

- **Given** a data inicial da cobertura, 1º de dezembro de 2025
  **When** o modelo é produzido
  **Then** ele traz todos os itens que entraram no KEV nessa data ou depois, e nenhum anterior.
- **Given** duas coletas em dias diferentes
  **When** os modelos são comparados
  **Then** um item coberto pela primeira continua na segunda enquanto estiver no KEV, porque a data inicial não se move.

### RF-04 — Consultar o GHSA por CVE

- **Given** uma CVE do período coberto
  **When** a coleta consulta o GHSA
  **Then** ela usa só os avisos do tipo revisado, não retirados e com a mesma CVE, e guarda, por pacote, o ecossistema, o nome, as faixas de versões afetadas e a primeira versão corrigida, quando houver.
- **Given** uma CVE sem aviso, ou só com aviso não revisado ou retirado
  **When** a coleta consulta o GHSA
  **Then** a CVE fica sem pacotes, e isso não é erro.
- **Given** um aviso revisado em que um campo usado pelo modelo falta, tem outro tipo, passa do tamanho máximo ou tem caractere de controle
  **When** a coleta o lê
  **Then** a coleta falha e aponta a CVE e o campo.
- **Given** um aviso revisado com referências externas
  **When** a coleta o lê
  **Then** nenhuma referência entra no modelo, porque elas podem apontar para código de exploração; entra só o endereço do próprio aviso, montado a partir do identificador GHSA conferido.

### RF-05 — Classificar pelo pacote

- **Given** uma CVE com ao menos um pacote revisado no GHSA
  **When** ela é classificada
  **Then** ela atinge quem programa, com o motivo `pacote`, qualquer que seja o fabricante.
- **Given** um pacote de um ecossistema conhecido
  **When** a tecnologia é definida e nenhuma regra de inclusão do mapa casa com o item
  **Then** ela vem do ecossistema, e um item com pacotes de vários ecossistemas recebe todas as tecnologias correspondentes.
- **Given** um pacote de um ecossistema desconhecido
  **When** a tecnologia é definida
  **Then** o item recebe a tecnologia `outras`, e o relatório (RF-08) aponta o ecossistema.

### RF-06 — Classificar pelo mapa de fabricantes

- **Given** um item cujo fabricante e produto casam com uma regra de inclusão do mapa
  **When** ele é classificado
  **Then** ele atinge quem programa, com o motivo `mapa` e a tecnologia da regra, mesmo sem aviso no GHSA.
- **Given** um fabricante com produtos dos dois tipos (o SQL Server e o Windows, da Microsoft)
  **When** a regra cita o produto
  **Then** ela vale só para os produtos cujo nome começa por esse texto.
- **Given** um item com pacote no GHSA que também casa com uma regra de inclusão
  **When** ele é classificado
  **Then** os dois motivos ficam registrados e a tecnologia é a da regra.
- **Given** um item que casa com uma regra de exclusão e tem pacote revisado no GHSA
  **When** ele é classificado
  **Then** vale o RF-05: a exclusão não esconde um pacote.

### RF-07 — Definir as tecnologias

- **Given** um item que atinge quem programa
  **When** ele é classificado
  **Then** ele tem ao menos uma tecnologia desta lista fechada, identificada por um código estável:

  | Código   | Tecnologia         | Ecossistemas do GHSA           |
  | -------- | ------------------ | ------------------------------ |
  | `php`    | PHP e CMS          | composer                       |
  | `java`   | Java               | maven                          |
  | `python` | Python e IA        | pip                            |
  | `js`     | JavaScript         | npm                            |
  | `dotnet` | .NET               | nuget                          |
  | `ci`     | Repositórios e CI  | actions                        |
  | `linux`  | Linux e servidores | nenhum                         |
  | `dados`  | Bancos de dados    | nenhum                         |
  | `outras` | Outras linguagens  | go, rust, rubygems e os demais |

- **Given** um item que não atinge quem programa
  **When** ele é classificado
  **Then** ele não tem tecnologia nem motivo, e continua no modelo, para a contagem do catálogo inteiro.

### RF-08 — Apontar o que nenhuma regra decidiu

- **Given** um item do período sem pacote no GHSA e sem regra de inclusão nem de exclusão no mapa
  **When** a coleta termina
  **Then** o relatório o lista como "a conferir", com a CVE, o fabricante e o produto, e o modelo o trata como item que não atinge quem programa.
- **Given** uma regra do mapa que não casa com nenhum item do catálogo inteiro
  **When** a coleta termina
  **Then** o relatório a aponta, porque costuma ser nome de fabricante escrito de outro jeito.
- **Given** itens a conferir
  **When** a coleta termina
  **Then** ela ainda é bem-sucedida.

### RF-09 — Produzir o modelo em JSON

- **Given** uma coleta bem-sucedida
  **When** o modelo é gravado
  **Then** o JSON traz a versão do formato, a data inicial da cobertura, o momento da coleta, a versão e a data do catálogo e, por item: CVE, data de entrada, fabricante, produto, nome e descrição originais em inglês, CWEs, se há uso conhecido em ransomware, os endereços `https` das notas do KEV, o endereço do aviso no GHSA, se atinge quem programa, motivos, tecnologias e pacotes.
- **Given** as mesmas respostas das fontes e o mesmo momento de coleta
  **When** o modelo é gravado duas vezes
  **Then** os bytes são iguais, com os itens da data mais recente para a mais antiga e, na mesma data, em ordem de CVE.
- **Given** um endereço nas notas do KEV que não é `https`, ou que aponta para as diretivas federais em `https://www.cisa.gov/news-events/directives/`
  **When** o modelo é montado
  **Then** ele fica de fora.

### RF-10 — Rodar por um comando

- **Given** um token de leitura do GitHub na variável `GITHUB_TOKEN`
  **When** o comando de coleta roda com o caminho de saída
  **Then** ele grava o modelo nesse caminho, mostra o relatório do RF-08 e as contagens por tecnologia, e termina com código 0.
- **Given** o ambiente sem `GITHUB_TOKEN`
  **When** o comando roda
  **Then** ele falha antes de qualquer consulta e diz qual variável falta.
- **Given** uma falha em qualquer etapa
  **When** o comando termina
  **Then** o código é diferente de zero, a mensagem diz a etapa, e o arquivo que já existia no caminho de saída fica intacto.

### RF-11 — Tratar a falha de rede

- **Given** uma falha passageira (tempo esgotado, conexão interrompida, resposta 429, 5xx ou 403 com `Retry-After`)
  **When** a coleta consulta uma fonte
  **Then** ela tenta de novo um número limitado de vezes, com espera crescente e teto, e respeita o `Retry-After` dentro desse teto.
- **Given** a última tentativa sem sucesso, ou uma resposta que não adianta repetir (401, 403 sem `Retry-After`, 404, ou a cota zerada sem `Retry-After`)
  **When** a coleta consulta uma fonte
  **Then** ela falha por inteiro: não há modelo parcial.

## Requisitos não funcionais

### RNF-01 — Só a biblioteca-padrão

O pacote não ganha dependência de runtime.

### RNF-02 — Saída de rede fechada

A coleta só fala `https` com os endereços das duas fontes, fixos no código, com o certificado conferido e tempo limite em toda consulta. Um redirecionamento é falha. Uma resposta maior que o teto da fonte é recusada sem ser lida por inteiro.

### RNF-03 — O token não vaza

O token só é enviado ao endereço da API do GitHub. Ele não aparece no modelo, no relatório, nas mensagens de erro nem no `repr` de nenhum objeto.

### RNF-04 — Dentro da cota

A coleta faz no máximo uma consulta ao GHSA por CVE do período, fora as novas tentativas, em sequência e sem paralelismo. Antes de começar, ela falha se o número de CVEs passar de 900: a cota horária do token do GitHub Actions é de 1.000 por repositório, e o catálogo e as novas tentativas também gastam. Referência medida: 344 consultas em 193 segundos.

### RNF-05 — Lógica separada da rede

A leitura, a conferência e a classificação não fazem rede: recebem os dados já baixados e são testáveis sozinhas. O relógio e a espera entram por parâmetro.

## Decisões resolvidas

1. **Data inicial fixa, em 1º de dezembro de 2025.** Uma janela móvel tiraria do modelo itens que já tiveram página. A data dá cerca de um ano de histórico.
2. **O pacote no GHSA decide sozinho a inclusão.** O critério "tem pacote publicado num registro" é objetivo e fácil de explicar; uma lista de exceções por CVE não seria.
3. **O mapa tem inclusão e exclusão.** Sem a exclusão, o que ninguém decidiu se mistura com o que já foi descartado, e um fabricante novo passa despercebido.
4. **Uma falha derruba a coleta inteira.** Dado faltando some sem aviso; uma coleta que falha aparece.
5. **Sem OSV.** Nos 344 itens, ele acrescentaria 22 itens ao que o GHSA cobre, 8 deles do kernel Linux; dos 14 que atingem quem programa, o mapa cobre quase todos.
6. **O grupo `outras` existe desde o início** (2026-11-30). Sem ele, o primeiro item de Go, Rust ou Ruby ficaria sem lugar; a apresentação mostra o grupo só quando ele tem item.

## Perguntas em aberto

Nenhuma.

## Testes

### RF-12 — Suíte de testes sem rede

- **Given** a suíte
  **When** ela roda
  **Then** nenhuma consulta sai da máquina e nenhuma espera é real; uma tentativa de abrir conexão falha o teste.
- **Given** cada conferência que recusa um dado (RF-01, RF-02, RF-04, RF-09, RF-10, RF-11, RNF-02, RNF-03 e RNF-04)
  **When** a suíte roda
  **Then** há um teste com o dado recusado e o controle positivo, com o mesmo dado na forma aceita.
- **Given** o mapa versionado
  **When** a suíte roda
  **Then** ela confere que as tecnologias existem, que não há regra repetida e que nenhuma regra de inclusão contradiz uma de exclusão.

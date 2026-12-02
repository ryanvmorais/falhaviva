---
feature: Site em inglês, com o glossário, as marcas de idioma e a medição
status: concluído
date: 2026-12-02
related:
  - 002-explicacoes/requirements.md
  - 003-paginas/requirements.md
  - 004-publicacao-agendada/requirements.md
origin: conception
---

# 005 — Site em inglês — design

## Visão geral da abordagem

A spec é quase toda texto. A geração da [spec 003](../003-paginas/design.md) já monta o inglês, com as marcas de idioma, o RSS, a página de erro e o mapa do site, sempre que nenhum verbete usado está sem texto; a conferência no ar da [spec 004](../004-publicacao-agendada/design.md) já confere cada idioma gerado. O que muda é o `glossario.toml`, que ganha um `[verbete.en]` em cada um dos 41 verbetes, e a suíte, que passa a recusar um verbete sem ele.

O inglês vai ao ar pelo caminho normal: o merge na `main` muda `falhaviva/**` e dispara a publicação, que coleta de novo e leva os textos ao modelo. A comparação só conta páginas que somem, e a primeira publicação com o inglês não tira nenhuma. Depois, a medição passa a olhar as páginas em inglês, ao lado das em português.

## Desenho

O desenho é o aprovado na spec 003, que já tinha as páginas em inglês, com textos de enchimento nos verbetes. Nada nele muda: nem medidas, nem cores, nem quebras. A conferência visual com os textos reais olha as cinco páginas em inglês (a inicial, a lista, o glossário, uma falha e a de erro), a 390 e a 1280 px, nos dois temas, com o banner aberto e fechado, e procura rolagem horizontal, texto cortado e palavra longa que estoure a coluna; o axe roda em cada uma.

## Layout de módulos

```text
falhaviva/textos/glossario.toml     [verbete.en] nos 41 verbetes; o cabeçalho diz que os dois idiomas são obrigatórios
.github/lighthouse/celular.json     as quatro páginas em inglês
.github/lighthouse/computador.json  as quatro páginas em inglês
tests/test_textos.py                todo verbete do glossário real tem o inglês
tests/test_gerador.py               a página em inglês não mostra texto do português
tests/test_workflows.py             cada página medida tem a equivalente em inglês
CONTRIBUTING.md                     o [verbete.en] deixa de ser opcional
CLAUDE.md                           um item a mais em "Não regredir"
```

Nenhum módulo de `falhaviva/` muda.

## Modelo de dados

Nada muda. `Verbete.en` continua opcional no código e no formato do modelo: a obrigação é do arquivo do projeto, conferida pela suíte (ADR-1), e um modelo antigo, sem o inglês, continua legível.

## Componentes

### Os verbetes em inglês

Cada verbete ganha, depois do `[verbete.pt]`, um `[verbete.en]` com as mesmas quatro chaves, nos mesmos limites (40 caracteres no nome, 300 em cada texto) e na mesma forma, conferidos pela leitura que já existe.

O texto parte do português do próprio verbete, e não da lista CWE: diz o mesmo, na ordem natural do inglês, e pode reescrever a frase em vez de traduzi-la palavra por palavra. O nome segue o ADR-2. A revisão confere cada verbete contra o português dele, no pull request.

### A recusa do verbete sem inglês

`tests/test_textos.py` lê o glossário real por `carregar_textos` e confere que a lista dos códigos sem `en` é vazia: quando não é, a falha mostra os códigos. A mesma conferência roda sobre um glossário montado à mão, com um verbete sem inglês e outro com os dois idiomas, e aponta só o primeiro. Ela é uma função do próprio módulo de teste, e não do pacote (ADR-1).

### A página sem português

`tests/test_gerador.py` gera o site de teste nos dois idiomas e lê cada página em inglês. Nenhuma pode ter um texto em português do modelo de teste: os nomes e textos dos verbetes, os resumos e os textos da interface com mais de 12 caracteres que diferem do inglês da mesma chave. A exceção é a ligação para a página equivalente, que tem `lang="pt-BR"`; ela sai do HTML antes da busca, e o teste confere que saiu uma.

### A medição

As duas configurações do Lighthouse passam de quatro para oito endereços: os quatro em português, na ordem de hoje, e logo depois os equivalentes em inglês (`/en/`, `/en/flaws/`, `/en/glossary/` e `/en/flaws/CVE-2025-55182/`). Os limites não mudam e valem para todos (ADR-3).

## Interfaces

Nenhuma nova. Os endereços em inglês são os da spec 003:

| Página         | Endereço                    |
| -------------- | --------------------------- |
| Inicial        | `/en/`                      |
| Lista completa | `/en/flaws/`                |
| Falha          | `/en/flaws/CVE-2026-40217/` |
| Glossário      | `/en/glossary/`             |
| RSS            | `/en/rss.xml`               |
| Erro           | `/en/404.html`              |

As marcas de idioma também são as da spec 003: cada página indexável traz o canônico, uma alternativa por idioma (`pt-BR` e `en`) e o `x-default` apontando a versão em português. A conferência do site gerado (`conferencia.py`) já recusa a marca que falta ou que aponta para uma página que não existe.

## ADRs

### ADR-1 — O inglês obrigatório é conferido pela suíte, e não pela leitura

**Decisão.** A leitura do glossário continua aceitando o verbete sem `[verbete.en]`; um teste sobre o arquivo real recusa o verbete sem ele.
**Alternativas.** (a) Tornar o `en` obrigatório na leitura, o que derrubaria a coleta antes da rede. (b) Gerar o inglês com o texto em português do verbete que falta.
**Porquê.** A recusa precisa acontecer no pull request, e o teste a faz lá, no portão do CI e no da publicação. Na leitura, ela também valeria para a coleta, onde o texto que falta é pendência do relatório e nunca a impede: mudaria uma regra das specs 002 e 003 para cobrir um caso que o portão já barra. O texto em português numa página em inglês contradiz o RF-03.
**Trade-off.** Uma cópia local do projeto, fora do portão, ainda pode gerar o site sem o inglês. Nela vale a regra da spec 003: o idioma incompleto não é gerado, e o comando diz o que falta.

### ADR-2 — O nome em inglês é o termo que quem programa usa

**Decisão.** O nome é o termo corrente entre quem programa ("SQL injection", "path traversal", "server-side request forgery (SSRF)"), escrito para o meio da frase como o português: minúsculas, menos as siglas e os nomes próprios. A primeira letra vira maiúscula na página, quando o nome abre um título.
**Alternativas.** (a) O nome da lista CWE. (b) A tradução literal do nome em português.
**Porquê.** O nome da lista CWE é longo e técnico ("Improper Neutralization of…"), e o RNF-02 da spec 002 proíbe imitá-lo. A tradução literal produz termos que ninguém busca ("directory crossing"), e o nome é o que a pessoa procura.
**Trade-off.** O nome em inglês e o em português podem não ser a tradução um do outro: "travessia de diretório" é "path traversal".

### ADR-3 — A medição olha as quatro páginas em inglês

**Decisão.** Cada configuração do Lighthouse mede as quatro páginas em português e as quatro equivalentes em inglês, com os mesmos limites.
**Alternativas.** (a) Medir só o glossário em inglês, a única página com texto novo. (b) Não medir o inglês, porque os modelos de página são os mesmos.
**Porquê.** O texto muda o tamanho das linhas, o que é maior que a tela e o que o leitor de tela lê, e as marcas de idioma são outras; cada página em inglês pode cair num limite em que a portuguesa passa. Com as quatro, a regra é simples e um teste a confere.
**Trade-off.** A medição leva o dobro do tempo, cerca de 5 minutos em vez de 2 min 40 s, nos dois jobs, que rodam lado a lado e depois do envio.

## Impacto no código existente

- **`glossario.toml`:** 41 blocos novos, e o cabeçalho diz que `pt` e `en` são obrigatórios.
- **`CONTRIBUTING.md`:** o item do `[verbete.en]` diz que ele é obrigatório, com as mesmas regras e limites, e que o portão recusa o verbete sem ele.
- **`CLAUDE.md`:** em "Não regredir", "Todo verbete tem o inglês: sem ele, o `/en/` inteiro sai do site, e a comparação para a publicação".
- **README:** nenhuma mudança; a linha do inglês ("quando todos os verbetes usados têm texto em inglês") continua certa.
- **Publicação:** nenhuma mudança de workflow. O primeiro merge com os textos publica o inglês.

## Estratégia de testes

| Teste                                            | Arquivo             | Como é visto falhando                                              | Controle positivo                                                  |
| ------------------------------------------------ | ------------------- | ------------------------------------------------------------------ | ------------------------------------------------------------------ |
| Todo verbete do glossário real tem o inglês      | `test_textos.py`    | tirar o `[verbete.en]` de um verbete: a falha mostra o código dele | o arquivo real passa; o teste confere que leu os 41 verbetes       |
| A conferência aponta só o verbete sem inglês     | `test_textos.py`    | trocar a conferência para olhar o `pt`: a lista sai vazia          | o verbete com os dois idiomas, no mesmo glossário, não é apontado  |
| A página em inglês não mostra texto do português | `test_gerador.py`   | fazer o glossário em inglês usar o nome em português               | cada texto buscado aparece na página em português; uma ligação sai |
| Cada página medida tem a equivalente em inglês   | `test_workflows.py` | tirar um endereço em inglês de `celular.json`                      | o teste existente das páginas em português continua passando       |

Os testes das marcas de idioma, do mapa do site, do RSS e da conferência no ar dos dois idiomas já existem (specs 003 e 004) e não mudam. Nenhum teste fala com a rede: o glossário real é lido do disco, e o site de teste, gerado de um modelo montado à mão.

A conferência com os textos reais, fora da suíte, gera o site de um modelo coletado com os textos novos, antes do merge, e lê os 41 verbetes nas páginas em inglês, um a um, contra o português.

## Desvios

Nenhum. A conferência no ar passou a pedir de novo o 404 de uma página nova, que a primeira publicação com o inglês mostrou: é o desvio 23 da spec 004, dona da conferência.

## Notas de implementação

- **Etapa 1 (RF-03):** o teste busca, em cada página em inglês, 17 textos do modelo de teste (os dos verbetes e os resumos) e os pedaços dos textos da interface; o controle acha os 17 e mais de 60 pedaços nas páginas em português, e uma ligação marcada como português em cada uma das 13 páginas em inglês. Visto falhando três vezes: com o glossário em inglês usando o texto em português, com a interface em português nas páginas em inglês e com a ligação sem a marca de idioma.
- **Etapa 2 (RF-01, RF-02):** os 41 `[verbete.en]` foram escritos à parte e inseridos depois de cada `[verbete.pt]`, sem tocar no português (246 linhas acrescentadas, nenhuma removida). O controle positivo do teste do glossário real conta os `[[verbete]]` do arquivo, em vez de fixar 41, para não mudar a cada verbete novo. Visto falhando duas vezes: sem o `[verbete.en]` de dois verbetes, a falha mostra os dois códigos; com a conferência olhando o `pt`, o glossário montado à mão sai sem nenhum apontado.
- **Etapa 2 (RF-03, RNF-01, RNF-03):** a coleta de 02/12/2026 (catálogo de 30/11/2026, 346 itens, 100 que atingem quem programa) saiu sem nenhum verbete que falta, e o site gerado dela tem 104 páginas em cada idioma, 226 arquivos, o maior com 120 KB, e é gerado em 1,3 a 1,8 s. Em navegador, seis páginas em inglês (as cinco da tarefa e mais uma falha com os nomes mais longos) a 390 e a 1280 px, nos dois temas, com o banner aberto e fechado, 48 combinações: nenhuma rolagem horizontal, nenhum texto cortado ou fora da tela, nenhuma violação do axe e nenhum erro no console. Os nomes mais longos quebram em duas linhas no glossário a 390 px. Os 41 verbetes aparecem em `/en/glossary/` com os quatro textos, e nenhum nome em português.
- **Etapa 3 (RF-06):** o teste das páginas medidas foi visto falhando antes da mudança das configurações e de novo sem `/en/glossary/` no `celular.json`; nas duas vezes, o teste das páginas em português continuou passando.
- **Etapa 4 (RF-04, RF-05, RF-06):** a primeira publicação com o inglês, a do merge das etapas 2 e 3 (02/12/2026), enviou 211 arquivos, e a comparação não achou perda: 100 páginas de falha no ar, nenhuma a menos. A conferência no ar reprovou 1 das 31 verificações: uma falha em inglês, página nova, respondeu 404 depois de a inicial em inglês já responder, e um minuto depois respondia 200. A publicação seguinte, com a correção, passou inteira: o mapa no ar já tinha as 200 páginas de falha dos dois idiomas, nenhuma deixou de existir, e as 31 verificações saíram certas, uma delas na segunda tentativa. A medição das oito páginas, três vezes por página e aparelho: desempenho, acessibilidade, boas práticas e SEO em 1 nas 48, deslocamento 0, e a maior página com 117.653 bytes (a lista em inglês, no celular); a do celular levou 9 min 30 s, e a do computador, 5 min. No ar, o mapa do site tem 206 endereços, 103 em inglês; as páginas indexáveis apontam a canônica, `pt-BR`, `en` e `x-default`; o RSS em inglês leva às falhas em inglês; e a página de erro em inglês tem `noindex` e nenhuma alternativa.

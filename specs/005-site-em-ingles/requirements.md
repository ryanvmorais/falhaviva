---
feature: Site em inglês, com o glossário, as marcas de idioma e a medição
status: em andamento
date: 2026-12-02
related:
  - 002-explicacoes/requirements.md
  - 003-paginas/requirements.md
  - 004-publicacao-agendada/requirements.md
origin: conception
---

# 005 — Site em inglês

## Contexto e problema

A [spec 003](../003-paginas/requirements.md) gera as páginas em dois idiomas, o português em `/` e o inglês em `/en/`, mas só gera um idioma a que não falte nenhum texto. Os textos da interface existem nos dois; os verbetes do glossário, só em português. Por isso o site no ar desde 2026-12-01 é só em português, como previa a decisão 8 da [spec 004](../004-publicacao-agendada/requirements.md).

Medido no modelo de 30/11/2026:

| Medida                                   | Valor |
| ---------------------------------------- | ----- |
| Verbetes do glossário                    | 41    |
| Verbetes usados pelas falhas do modelo   | 41    |
| Verbetes com texto em inglês             | 0     |
| Falhas que atingem quem programa         | 100   |
| Páginas em português                     | 104   |
| Arquivos do site gerado, só em português | 121   |

O resto do que o inglês precisa já existe: os caminhos de `/en/`, a ligação entre as páginas equivalentes, as marcas de idioma, o RSS e a página de erro em inglês, o mapa do site e a conferência no ar de cada idioma gerado. Falta o texto, e falta garantir que ele continue completo. Hoje o inglês de um verbete é opcional: um verbete novo só em português tiraria do ar, de uma vez, todas as páginas em inglês. A comparação da spec 004 então pararia a publicação inteira, e o português ficaria sem atualização até alguém escrever o verbete.

## Objetivos

- Publicar o site em inglês, com todas as páginas do português.
- Escrever os 41 verbetes em inglês, com as mesmas regras de escrita do português.
- Ligar as páginas equivalentes dos dois idiomas para as buscas.
- Recusar, já no pull request, um verbete sem inglês.
- Conferir no ar e medir as páginas em inglês como as em português.

## Não-objetivos

- Resumos em inglês: a página em inglês mostra a descrição original da fonte ([spec 002](../002-explicacoes/requirements.md)).
- Mudar o desenho das páginas, os textos da interface ou os caminhos de `/en/`.
- Escolher o idioma pelo navegador ou redirecionar o leitor.
- Newsletter em inglês e outros idiomas.
- Imagem social, post de lançamento e endereço do site na página do repositório.

## Personas

- **Quem programa e não lê português:** quer entender a falha e o que fazer, no próprio idioma.
- **Quem chega por uma busca em inglês:** quer cair na página em inglês, e não na portuguesa.
- **Quem contribui com um verbete:** quer saber, antes da revisão, que faltou o inglês.
- **Quem mantém o projeto:** quer que um texto que falta não tire do ar um idioma inteiro.

## Requisitos funcionais

### RF-01 — Escrever os verbetes em inglês

- **Given** o glossário
  **When** a suíte roda
  **Then** todo verbete tem o nome e os três textos em inglês, com os limites e a forma do português: até 40 caracteres no nome e até 300 em cada texto.
- **Given** um texto em inglês
  **When** ele é revisado
  **Then** diz o mesmo que o português do verbete e é texto próprio: não copia, não traduz nem segue a frase da lista CWE.

### RF-02 — Recusar o verbete sem inglês

- **Given** um verbete com o português e sem o inglês
  **When** o portão de qualidade roda
  **Then** ele falha e diz o código do verbete.
- **Given** o mesmo verbete com os dois idiomas
  **When** o portão roda
  **Then** ele passa.

### RF-03 — Gerar o inglês

- **Given** o modelo e os textos completos
  **When** o site é gerado
  **Then** há em `/en/` uma página para cada uma do português, e o relatório não aponta verbete sem texto.
- **Given** uma página em inglês
  **When** ela é gerada
  **Then** não mostra texto em português, menos a ligação para a página equivalente, marcada como português.

### RF-04 — Ligar os idiomas para as buscas

- **Given** qualquer página indexável, nos dois idiomas
  **When** ela é gerada
  **Then** aponta a si mesma como canônica, as duas versões como alternativas, cada uma com o código do idioma, e a portuguesa como padrão (`x-default`).
- **Given** a página de erro de cada idioma
  **When** ela é gerada
  **Then** não é indexada e não tem alternativas.
- **Given** o site gerado
  **When** o mapa do site é lido
  **Then** ele lista as páginas dos dois idiomas, menos as de erro.
- **Given** uma página em inglês
  **When** ela é gerada
  **Then** anuncia o RSS em inglês, cujas ligações levam às páginas em inglês.

### RF-05 — Conferir o inglês no ar

- **Given** uma publicação com o inglês
  **When** a conferência no ar roda
  **Then** ela confere as páginas em inglês como as em português: a inicial, a lista, o glossário, a falha mais recente, o RSS e a página de erro.
- **Given** a primeira publicação com o inglês
  **When** a comparação com o site no ar roda
  **Then** as páginas novas não contam como perda, e nenhuma em português some.

### RF-06 — Medir as páginas em inglês

- **Given** a medição de desempenho depois da publicação
  **When** ela roda, no celular e no computador
  **Then** mede também a equivalente em inglês de cada página medida em português, com os mesmos limites.

### RF-07 — Documentar o inglês obrigatório

- **Given** o guia de contribuição
  **When** alguém propõe um verbete
  **Then** lê que os dois idiomas são obrigatórios, com as mesmas regras de escrita.

## Requisitos não funcionais

### RNF-01 — Desenho igual ao aprovado

As páginas em inglês, com os textos reais, a 390 e a 1280 px e nos dois temas, têm o desenho aprovado na spec 003: sem rolagem horizontal, sem texto cortado e sem nenhuma violação do axe.

### RNF-02 — Texto escrito, nunca gerado

Nenhum texto em inglês é gerado nem traduzido na coleta, na geração ou na publicação, e nenhuma dependência entra. Os verbetes em inglês são escritos e revisados como os em português.

### RNF-03 — Tamanho

No modelo de 30/11/2026, o site nos dois idiomas tem menos de 1.000 arquivos, nenhum acima de 1 MB, e é gerado em menos de 5 segundos.

## Decisões resolvidas

Anteriores a esta spec:

1. **Português em `/` e inglês em `/en/`** (spec 003, decisão 7).
2. **Um idioma só é gerado quando está completo** (spec 003, decisão 11).
3. **O resumo em inglês é a descrição original da fonte** (spec 002).
4. **O site é indexável desde a primeira publicação, só em português; o inglês entra depois, com as marcas de idioma** (spec 004, decisão 8).
5. **A newsletter só existe em português,** e o rótulo em inglês diz isso (design da spec 003).

De 2026-12-02:

6. **O inglês é obrigatório já no portão, e não só na geração.** Um verbete sem inglês que chegasse à `main` pararia a publicação inteira, e o português junto.
7. **A versão padrão (`x-default`) é a portuguesa,** a de `/`: o português é o idioma principal do projeto.

## Perguntas em aberto

Nenhuma.

## Testes

### RF-08 — Suíte do inglês

- **Given** o glossário real
  **When** a suíte roda
  **Then** ela confere que todo verbete tem o inglês, nos limites e na forma (RF-01).
- **Given** um glossário de teste com um verbete sem inglês
  **When** a suíte roda
  **Then** a conferência falha e diz o código; o controle, com os dois idiomas, passa (RF-02).
- **Given** um modelo de teste com textos diferentes em cada idioma
  **When** o site é gerado
  **Then** nenhuma página em inglês mostra um texto do português, fora da ligação marcada; o controle confere que esse texto aparece na página em português (RF-03).
- **Given** o site gerado nos dois idiomas
  **When** a suíte o lê
  **Then** toda página indexável tem as marcas nas duas direções, e o mapa lista os dois idiomas (RF-04).
- **Given** os arquivos da medição
  **When** a suíte roda
  **Then** cada página medida em português tem a equivalente em inglês, nos dois formatos (RF-06).
- **Given** qualquer teste desta spec
  **When** ele roda
  **Then** não fala com a rede.

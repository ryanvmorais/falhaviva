---
feature: Explicações em português do que atinge quem programa
status: em andamento
date: 2026-11-30
related:
  - 001-coleta-e-classificacao/requirements.md
origin: conception
---

# 002 — Explicações

## Contexto e problema

O modelo da [spec 001](../001-coleta-e-classificacao/requirements.md) diz quais vulnerabilidades atingem quem programa, mas não as explica. O que ele traz sobre cada uma é o texto da fonte: uma descrição em inglês, escrita para equipes de segurança, e códigos CWE, que só dizem algo a quem já os conhece.

Medido no modelo de 30/11/2026, nos 100 itens que atingem quem programa:

| Medida                                                       | Itens |
| ------------------------------------------------------------ | ----- |
| Com ao menos um CWE                                          | 93    |
| Com mais de um CWE                                           | 16    |
| Com pacote no GHSA                                           | 34    |
| Com pacote e ao menos uma versão corrigida                   | 31    |
| Com pacote e nenhuma versão corrigida                        | 3     |
| Sem pacote                                                   | 66    |
| Causados por versão maliciosa publicada                      | 4     |
| Com o aviso da fonte de que o produto pode estar sem suporte | 7     |

Os 93 itens usam 61 CWEs diferentes, muitos deles variações do mesmo erro: CWE-22, CWE-23, CWE-24 e CWE-35 são todos travessia de diretório. Nos últimos três meses entraram 39 itens que atingem quem programa, cerca de três por semana.

A mesma ação não serve a todos. Para uma falha comum, a resposta é atualizar. Para uma versão maliciosa publicada num registro de pacotes, atualizar não desfaz o roubo de credenciais que já aconteceu.

## Objetivos

- Explicar em português, num glossário próprio, cada tipo de falha que aparece nos itens que atingem quem programa.
- Dar a cada item que atinge quem programa um resumo em português, escrito e revisado antes de publicado.
- Dizer, a partir dos dados, qual tipo de ação cabe a cada item.
- Degradar de modo visível: item sem resumo continua no modelo, com o que se sabe dele, e o relatório aponta o que falta.

## Não-objetivos

- Página, RSS, publicação e agendamento.
- As frases da interface: o modelo diz qual é a ação, e a apresentação escreve a frase.
- Textos em inglês do glossário. O resumo em inglês é a descrição original da fonte, que o modelo já traz.
- Tradução ou texto gerado durante a coleta.
- Resumo dos itens que não atingem quem programa.
- Corrigir a fonte: um CWE discutível continua como a fonte o informou.
- Severidade, pontuação ou prioridade próprias.
- Dizer se a versão que alguém usa é vulnerável.

## Personas

- **Quem programa:** quer entender em uma frase o que a falha permite, o que aquele tipo de falha é e o que fazer, sem ler inglês técnico.
- **Quem está aprendendo:** quer partir de uma falha real para o tipo dela e saber como não a repetir no próprio código.
- **Quem escreve a apresentação:** quer os textos e a ação já ligados a cada item, no mesmo JSON.
- **Quem mantém os textos:** quer saber, a cada coleta, o que falta explicar e o que a fonte mudou.

## Requisitos funcionais

### RF-01 — Ter um glossário de tipos de falha

- **Given** o glossário versionado
  **When** ele é lido
  **Then** cada verbete tem um código estável, um nome curto, os CWEs que reúne e três textos em português: o que é, o que permite a quem ataca e como evitar no código.
- **Given** vários CWEs que são variações do mesmo erro
  **When** o glossário os reúne
  **Then** eles ficam num verbete só, e cada CWE pertence a no máximo um verbete.
- **Given** um CWE genérico demais para explicar algo (uma categoria, como CWE-19)
  **When** o glossário o registra
  **Then** ele fica na lista dos sem verbete, por decisão, e não entra nas pendências (RF-07).
- **Given** os 61 CWEs dos 100 itens de 30/11/2026
  **When** a spec é concluída
  **Then** cada um tem verbete ou está na lista dos sem verbete.

### RF-02 — Dar os tipos de cada item

- **Given** um item que atinge quem programa, com CWEs
  **When** ele é explicado
  **Then** ele recebe os verbetes desses CWEs, sem repetição e na ordem da fonte; o primeiro é o tipo principal.
- **Given** um item sem CWE, ou só com CWEs sem verbete
  **When** ele é explicado
  **Then** ele fica sem tipo, e isso não é erro.
- **Given** um item que não atinge quem programa
  **When** o modelo é montado
  **Then** ele não tem tipo, resumo nem ação.

### RF-03 — Dar um resumo em português

- **Given** um item que atinge quem programa, com um resumo versionado para a CVE dele
  **When** ele é explicado
  **Then** o modelo traz esse resumo.
- **Given** um item sem resumo
  **When** ele é explicado
  **Then** o modelo traz o resumo vazio, a descrição original continua disponível e a coleta segue.
- **Given** os 100 itens de 30/11/2026
  **When** a spec é concluída
  **Then** todos têm resumo.

### RF-04 — Não usar um resumo de um texto que mudou

- **Given** um resumo escrito a partir de uma descrição da fonte
  **When** a coleta encontra a mesma descrição, a menos de espaços
  **Then** o resumo é usado.
- **Given** um resumo escrito a partir de uma descrição da fonte
  **When** a coleta encontra outra descrição
  **Then** o resumo não é usado, o item fica como um item sem resumo, e o relatório o aponta como "a rever".

### RF-05 — Dizer a ação que cabe

- **Given** um item que atinge quem programa
  **When** ele é explicado
  **Then** ele recebe exatamente uma ação desta lista fechada, a primeira cuja condição vale:

  | Código         | Condição                                                              | O que quer dizer                                                      |
  | -------------- | --------------------------------------------------------------------- | --------------------------------------------------------------------- |
  | `conter`       | Tem o CWE-506, ou o registro versionado da CVE marca versão maliciosa | Remover a versão, trocar as credenciais expostas e só então atualizar |
  | `atualizar`    | Tem pacote e ao menos uma faixa com versão corrigida                  | Atualizar para a versão corrigida da faixa                            |
  | `sem-correcao` | Tem pacote e nenhuma faixa com versão corrigida                       | O aviso do GHSA não registra correção: conferir o aviso               |
  | `aviso`        | Não tem pacote                                                        | As versões corrigidas, se houver, estão no aviso indicado pela fonte  |

- **Given** um item com faixas corrigidas e faixas sem correção
  **When** a ação é `atualizar`
  **Then** as faixas sem correção continuam no modelo com a versão corrigida nula, para a apresentação não as dar por corrigidas.
- **Given** um item que a fonte descreve como possivelmente sem suporte, com a frase padrão dela
  **When** ele é explicado
  **Then** ele recebe também a marca `sem_suporte`, independente da ação.

### RF-06 — Levar as explicações ao modelo

- **Given** uma coleta bem-sucedida
  **When** o modelo é gravado
  **Then** o JSON traz, por item, os tipos, o resumo, a ação e a marca `sem_suporte`, e traz o glossário com os verbetes usados por ao menos um item.
- **Given** um texto do projeto no JSON (resumo ou verbete)
  **When** ele é gravado
  **Then** ele fica sob o código do idioma (`pt`), para outro idioma ser acrescentado sem mudar o formato.
- **Given** quem já lê o modelo da spec 001
  **When** o modelo passa a trazer as explicações
  **Then** nenhum campo existente sai, muda de nome ou de sentido, e a versão do formato continua 1.
- **Given** as mesmas respostas das fontes, o mesmo momento e os mesmos textos versionados
  **When** o modelo é gravado duas vezes
  **Then** os bytes são iguais.

### RF-07 — Apontar o que falta explicar

- **Given** uma coleta terminada
  **When** o relatório é mostrado
  **Then** ele lista, cada um com a contagem:
  - os itens que atingem quem programa sem resumo ("a explicar");
  - os itens cujo resumo não vale mais ("a rever", RF-04);
  - os CWEs de itens que atingem quem programa sem verbete nem decisão de ficar sem;
  - os resumos de CVEs que saíram do modelo ou deixaram de atingir quem programa.
- **Given** qualquer uma dessas pendências
  **When** a coleta termina
  **Then** ela ainda é bem-sucedida.

### RF-08 — Recusar texto fora da forma

- **Given** um resumo, um nome ou um texto de verbete em branco, acima do tamanho máximo, com caractere de controle ou de formatação, com quebra de linha, com `<`, `>` ou com endereço
  **When** o portão de qualidade roda
  **Then** ele falha e aponta o texto.
- **Given** um resumo com uma CVE fora da forma, duplicada ou fora de ordem, ou um CWE em dois verbetes, ou um CWE com verbete e também na lista dos sem verbete
  **When** o portão de qualidade roda
  **Then** ele falha e aponta o registro.

### RF-09 — Documentar como contribuir com um texto

- **Given** alguém que quer escrever um resumo ou um verbete
  **When** lê o guia de contribuição
  **Then** encontra onde o texto fica, o tamanho máximo, como registrar a descrição de que ele partiu e as regras do RNF-01.

## Requisitos não funcionais

### RNF-01 — O resumo só afirma o que a fonte afirma

Cada resumo diz o que a falha permite e em que condição, só com o que está na descrição do KEV ou num aviso do fabricante ou do GHSA. "Sem login" só aparece quando a fonte diz que não é preciso se autenticar, e uma possibilidade na fonte continua possibilidade no resumo. Nenhum texto traz passo a passo de ataque, carga, código de exploração ou link para um. É critério de revisão, não de teste.

### RNF-02 — Textos do próprio projeto

Os nomes e os textos dos verbetes são escritos para o projeto; nenhum texto da lista CWE é copiado ou traduzido. Os termos de uso do CWE pedem o copyright e a licença em cada cópia e não tratam de tradução. O modelo cita só o código.

### RNF-03 — Sem rede e sem geração na coleta

Explicar um item não faz nenhuma consulta nem gera texto: usa só o item já classificado e os textos versionados. O número de consultas do RNF-04 da spec 001 não muda.

### RNF-04 — Só a biblioteca-padrão

O pacote não ganha dependência de runtime.

### RNF-05 — Publicar não depende de escrever

Uma falha nova aparece na próxima coleta com tipos, ação e descrição original, mesmo sem resumo. Nenhuma pendência de texto atrasa nem impede a coleta.

## Decisões resolvidas

1. **Resumo por falha, escrito e revisado** (2026-11-30). São 100 no início e cerca de três por semana depois. Só com o glossário não haveria essa manutenção, mas o que cada falha permite continuaria em inglês.
2. **O resumo é descartado quando a fonte muda a descrição** (2026-11-30). Nenhum texto publicado fica em desacordo com a fonte, e o custo esperado é baixo: entre 31/08 e 30/11/2026, nos 223 itens do período que já estavam no catálogo, nenhuma descrição mudou além de espaços, e nenhum CWE mudou.
3. **Três textos por verbete** (2026-11-30): o que é, o que permite e como evitar. Só o primeiro reduziria a escrita a um terço e tiraria a parte educativa.

## Perguntas em aberto

Nenhuma.

## Testes

### RF-10 — Suíte das explicações

- **Given** cada ação do RF-05
  **When** a suíte roda
  **Then** há um item que a recebe e, para cada condição, um item vizinho que recebe outra, o que confere a precedência.
- **Given** cada recusa do RF-08 e o descarte do RF-04
  **When** a suíte roda
  **Then** há um teste com o dado recusado e o controle positivo, com o mesmo dado na forma aceita.
- **Given** os textos versionados
  **When** a suíte roda
  **Then** ela confere todos eles pelas regras do RF-08, e confere antes que a lista não está vazia.
- **Given** a suíte inteira
  **When** ela roda
  **Then** nenhuma consulta sai da máquina, e nenhum modelo real é versionado.

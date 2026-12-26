---
feature: Páginas do painel, com escolha de tecnologias, dois idiomas e medição só com consentimento
status: concluído
date: 2026-11-30
related:
  - 001-coleta-e-classificacao/requirements.md
  - 002-explicacoes/requirements.md
origin: concepção
---

# 003 — Páginas — design

## Visão geral da abordagem

Um segundo comando, `gerar`, lê o modelo já gravado, confere-o de novo e monta o site inteiro na memória, como um mapa de caminho para bytes. Depois confere as páginas montadas e só então troca a pasta de saída:

```text
modelo.json ──► leitura.py ──► páginas (t-strings) ──► conferencia.py ──► gravação ──► pasta
                    ▲               ▲
              interface.toml    estaticos/ (CSS, JS, fontes)
```

Nenhuma etapa usa a rede ou o relógio. O que muda com a escolha de quem lê acontece no navegador, sobre HTML que já traz tudo: o CSS esconde o que não foi marcado, e um script atualiza contagens e rótulos.

## Desenho

Escolhido em 2026-11-30, a 390 e a 1280 px, nos dois temas. As páginas foram escritas a partir dele, elemento por elemento, e esta seção guarda as decisões e os valores que ficaram. Uma mudança de aparência é proposta primeiro numa issue, com a decisão desta seção que ela muda.

| Tela           | Decisão                                                         |
| -------------- | --------------------------------------------------------------- |
| Inicial        | O registro é o seletor, e o único bloco escuro                  |
| Falha          | A resposta vem antes da explicação                              |
| Lista completa | Meses que abrem; dentro, as falhas e depois a tabela dos demais |
| Glossário      | Verbetes que abrem                                              |
| Erro           | Conteúdo ao centro                                              |
| Banner         | Cartão no canto; "Recusar" e "Aceitar" iguais                   |

O menu traz "Todas" em todas as páginas; a frase da semana diz as datas; o nome segue o RF-07; a inicial tem o `main` e alvos de 44 px nos títulos da lista; o verbete lista todas as falhas. Com uma só falha anterior, a ligação da inicial diz "Ver a anterior"; sem nenhuma, não aparece.

O eixo dos meses do registro é um SVG decorativo com os rótulos em `<text x="…%">`, porque a página não tem `style`. A coluna do nome tem 184 px, e 132 px no celular (144 px em inglês). Na página da falha, o texto do registro diz as contagens e, quando há semana sem dados, desde quando há. Cada faixa de um pacote é uma linha, e o comando vem só na última. No celular, o comando quebra entre os argumentos, e não depois de um hífen.

Cores, em claro e em escuro:

| Papel          | Claro     | Escuro    | Papel           | Claro     | Escuro    |
| -------------- | --------- | --------- | --------------- | --------- | --------- |
| papel          | `#E6ECE2` | `#111815` | tambor          | `#171C19` | `#060907` |
| tinta          | `#14201A` | `#E7EEE4` | texto do tambor | `#EDF2EA` | `#EDF2EA` |
| apoio          | `#45544A` | `#A7B5AA` | apoio do tambor | `#AAB8AD` | `#A7B5AA` |
| linha          | `#B7C4B8` | `#37453D` | linha do tambor | `#323C36` | `#29332D` |
| sinal          | `#A80F45` | `#FF7A9F` | traço           | `#93A297` | `#8A998E` |
| texto do sinal | `#FFFFFF` | `#111815` | tremor          | `#FF6E98` | `#FF6E98` |
| realce         | `#D6DFD2` | `#1E2924` |                 |           |           |

Texto em Archivo (pesos de 400 a 800, largura de 100 a 118); CVE, pacote, versão e comando em Spline Sans Mono (pesos de 400 a 600). Largura máxima de 1160 px; o leiaute de celular vale abaixo de 760 px.

Um tamanho de fonte por papel, em variável CSS, e nenhum fora da escala, a não ser o nome do site, com 20 px:

| Papel                                                               | Desktop | Celular |
| ------------------------------------------------------------------- | ------- | ------- |
| Título da página                                                    | 46 px   | 30 px   |
| Contagem da semana e ação                                           | 30 px   | 24 px   |
| Bloco: registro, semana, mês e seção da falha                       | 22 px   | 20 px   |
| Abertura                                                            | 18 px   | 16 px   |
| Resumo na página da falha, nome da falha, verbete e subtítulo       | 18 px   | 18 px   |
| Corpo, menu, botão e rodapé                                         | 16 px   | 16 px   |
| Apoio, data, CVE na lista, comando, eixo, banner e nota do registro | 14 px   | 14 px   |

O ícone da aba é o traço da marca, engrossado, em tremor sobre tambor, com as cores do tema claro nos dois.

O realce é o fundo do comando. A CVE do título da falha tem 22 px, e 18 px no celular. Títulos, aberturas, resumo e notas ocupam a coluna, com `text-wrap: pretty`; no celular, os títulos usam `balance`. Em toda frase de cinco palavras ou mais, as duas últimas andam juntas (desvio 63). Só têm limite os textos do verbete, o resumo de cada item da inicial, o banner e a página de erro, que é centralizada.

## Layout de módulos

```text
falhaviva/
  __main__.py            ganha o comando `gerar`
  erros.py               ganha as etapas de `gerar`
  textos/
    interface.toml       os textos da interface, por chave e idioma
  paginas/
    __init__.py
    leitura.py           lê e confere o modelo
    marcacao.py          t-string para HTML ou XML, com escape
    interface.py         lê os textos da interface; paridade e idiomas completos
    idiomas.py           os códigos dos idiomas
    calendario.py        semanas, meses e datas por extenso
    enderecos.py         o endereço do site, o de cada página e os de fora
    frases.py            nome, ação, aviso e comando de versão
    registro.py          os traços em SVG
    estaticos.py         lê os arquivos que as páginas carregam e calcula a impressão
    moldura.py           cabeça, cabeçalho, rodapé e banner
    dobra.py             o bloco que abre e fecha, da lista e do glossário
    inicio.py  falha.py  lista.py  glossario.py  erro.py
    feed.py              RSS, mapa do site e robots.txt
    politica.py          a política de segurança de conteúdo
    conferencia.py       confere o site montado
    gerador.py           encadeia tudo e grava
    estaticos/
      estilo.css
      preparo.js         antes da primeira pintura
      escolha.js         núcleo da escolha, sem DOM
      painel.js          liga o núcleo à página
      consentimento.js   núcleo do consentimento, sem DOM
      medicao.js         liga o núcleo à página
      icone.svg
      fontes/            woff2, OFL.txt e LEIAME.md
tests/
  js/                    testes do `node --test`
  test_*.py              um por módulo
```

## Modelo de dados

### O que se lê

`leitura.ler_modelo` recebe bytes e devolve o mesmo `Modelo` que a coleta grava, com os textos dos verbetes por idioma. Usa o `Leitor` de `campos.py` e as formas fechadas de `identificador.py`, `tecnologias.py` e `Acao`.

Além da forma de cada campo, a leitura recusa:

- `formato` diferente de 1;
- CVE ou código de verbete repetido, e tipo sem verbete;
- item com `acao` e sem tecnologia, ou o contrário;
- endereço que não seja `https`, sem domínio, com porta, com usuário (`https://a@b`) ou com mais de 2.000 caracteres. Os 888 endereços do modelo de 30/11/2026 passam.

Os verbetes podem trazer `en` ao lado de `pt`. O formato continua 1: só entra campo.

### Textos da interface

`interface.toml` tem uma tabela por chave, com um texto por idioma, para a tradução ficar ao lado do que traduz:

```toml
[inicio.resposta.um]
pt = "{n} falha nova na {semana}"
en = "{n} new flaw in the {semana}"

[inicio.resposta.varios]
pt = "{n} falhas novas na {semana}"
en = "{n} new flaws in the {semana}"
```

A leitura recusa chave sem um dos idiomas, campo `{…}` diferente entre eles, texto em branco, `<`, `>`, caractere de controle e chave desconhecida ou não usada. O plural tem sempre `um` e `varios`.

## Componentes

### Marcação

Atende o RF-02.

`marcacao.py` tem `html(t"…")` e `xml(t"…")`. Cada valor interpolado é escapado (`&`, `<`, `>`, `"` e `'`), a não ser que seja um `Marcado`, o tipo que só essas duas funções produzem. Uma lista de `Marcado` é juntada; `None`, número com ponto e qualquer outro tipo são erro. Um valor só pode ficar em texto ou dentro de um atributo entre aspas: a função confere as aspas em volta e recusa valor em nome de marca, de atributo ou sem aspas. No HTML, também recusa o atributo de evento (`on…`), o `style` e o `srcdoc`, com ou sem valor: o navegador desfaz o escape no conteúdo deles e o lê como código.

### Datas

`calendario.py` calcula a semana de uma data (de segunda a domingo), a semana de referência (RF-03) e os textos: "23 a 29 de novembro", "30 de novembro a 6 de dezembro", "29 de dezembro de 2025 a 4 de janeiro de 2026", "1º de junho". O momento da publicação conta pela data em UTC. Não usa `locale`, que muda com a máquina.

### Nome, ação e comando

Atendem o RF-07, o RF-08 e o RF-09.

| Ação           | Caso                 | Frase                                                                | Curta                    |
| -------------- | -------------------- | -------------------------------------------------------------------- | ------------------------ |
| `atualizar`    | um pacote, uma faixa | Atualize {pacote} para a {versão} ou mais nova                       | Atualizar                |
| `atualizar`    | mais de um ou de uma | Atualize cada pacote para a versão corrigida da faixa que você usa   | Atualizar                |
| `conter`       | qualquer             | Remova a versão maliciosa e troque as credenciais antes de atualizar | Conter: versão maliciosa |
| `sem-correcao` | um pacote            | Sem correção registrada para {pacote}: confira o aviso               | Sem correção registrada  |
| `sem-correcao` | mais de um           | Sem correção registrada: confira o aviso                             | Sem correção registrada  |
| `aviso`        | qualquer             | Veja no aviso se há versão corrigida                                 | Conferir o aviso         |

Os passos de `conter` são três; o último é "Só então atualize para uma versão da lista abaixo" quando há versão corrigida, e "Só então volte a usar o pacote, na versão que o aviso indicar" quando não há. Dos quatro itens de `conter` no modelo de 30/11/2026, um não tem pacote e outro tem uma faixa sem correção.

O aviso é o primeiro endereço das notas do KEV fora do `nvd.nist.gov`; sem ele, o aviso do GHSA; sem os dois, o registro no NVD. Os 100 itens têm o primeiro.

| Ecossistema | Comando                                   | Nome aceito                       |
| ----------- | ----------------------------------------- | --------------------------------- |
| `pip`       | `pip show {nome}`                         | letras, números, `.`, `_` e `-`   |
| `npm`       | `npm ls {nome}`                           | com ou sem escopo, minúsculas     |
| `composer`  | `composer show {nome}`                    | `fabricante/pacote`, minúsculas   |
| `maven`     | `mvn dependency:tree "-Dincludes={nome}"` | `grupo:artefato`                  |
| `go`        | `go list -m {nome}`                       | caminho que começa por um domínio |

Os demais ficam sem comando. Cada parte do nome começa por letra ou número, e o do `pip` também termina assim. Nenhuma forma aceita espaço, aspas, sinal do terminal ou nome que comece por `-`, que o comando leria como opção. O do Maven vai entre aspas porque o PowerShell parte a opção no primeiro ponto. Os 86 pacotes desses ecossistemas, no modelo de 30/11/2026, têm nome aceito.

### Registro

Atende o RF-04 e o RF-07.

Cada linha é um `<path>` de 26 semanas, calculado na geração, com a altura proporcional à maior contagem entre as linhas da página (no mínimo 4, para uma falha isolada não parecer enorme). A maior no período é 5. O SVG é decorativo (`aria-hidden`), e o texto ao lado diz as contagens.

Antes da semana em que a cobertura começa não há traço, e a legenda diz "sem dados antes de 1º de dezembro de 2025": uma linha reta diria "nenhuma falha", o que não se sabe. Isso alcança 27 páginas de falha.

Na inicial, cada linha é texto e gráfico, sem controle. Por cima dela há um `<button aria-pressed>` do tamanho da linha, que só aparece com script (RF-06).

### Escolha

Atende o RF-04, o RF-05, o RF-06 e o RF-11.

1. `preparo.js`, pequeno e síncrono na cabeça da página, lê a escolha do `localStorage` e põe no `<html>` a classe `com-script` e, havendo escolha, `data-escolha="php python"`. É síncrono para a lista não aparecer inteira e encolher depois.
2. O CSS esconde o que não foi marcado, com uma regra por tecnologia, sem depender do segundo script:

   ```css
   html[data-escolha] [data-tec] {
     display: none;
   }
   html[data-escolha~="php"] [data-tec~="php"] {
     display: revert-layer;
   }
   ```

3. `painel.js`, um módulo, trata os botões, grava a escolha e atualiza contagens, frases e estados vazios. Os textos vêm prontos da página, em atributos `data-*`, já no idioma; as contagens, de um atributo por linha. O script não tem texto nem dado próprio.

A escolha é guardada como os códigos separados por espaço, em `falhaviva-escolha`. Um código desconhecido é descartado na leitura; se nenhum sobra, não há escolha. "Ver todas", na lista completa, vale só para a página aberta.

### Consentimento e medição

Atendem do RF-17 ao RF-19.

O identificador vem da variável `GA_MEASUREMENT_ID`, na forma `G-` mais dez letras maiúsculas ou números. Com ele, as páginas trazem o banner (escondido), o botão do rodapé e `medicao.js`; sem ele, nada disso existe.

`consentimento.js` segue o contrato do site do domínio-pai: cookie `cookies-accepted` com `true` ou `false`, `Domain` do domínio-pai, `Path=/`, 400 dias, `SameSite=Lax` e `Secure` em HTTPS. A gravação é conferida lendo de volta; se não ficou, vai para o `localStorage` e, por fim, para a memória. O cookie vence o armazenamento.

Os quatro campos do Consent Mode começam negados, e o `gtag.js` só é buscado depois do aceite. Recusar depois de aceitar nega `analytics_storage`, liga a chave `ga-disable-<identificador>`, que cala o script já carregado, e apaga os cookies `_ga*`, no domínio e no host.

### Conferência

Atende o RF-02, o RF-16, o RNF-03 e o RNF-05.

`conferencia.py` lê cada página com o `html.parser` e falha, apontando a página, se houver:

- script ou estilo inline, atributo de evento ou `style`;
- animação do SVG que troca outro atributo (`<set>` e `<animate>`), como o destino de um link;
- recurso que a política não permite;
- o que o leitor lê de outro jeito que o navegador: em qualquer lugar da página, `textarea`, `xmp`, `noembed`, `noframes`, `plaintext` e `noscript`, a seção `<![CDATA[` e o `<title>` depois da primeira marca que não é do `<head>`;
- mais de um `html`, `head` ou `body`;
- ligação interna ou âncora que não existe, `id` repetido, título que pula nível, mais de um `main` ou de um `h1`;
- página sem título, descrição ou endereço canônico, ou título repetido entre páginas do mesmo idioma;
- alternativa de idioma que não volta;
- peso acima do limite: a página comprimida com gzip mais os arquivos que ela carrega, as fontes pelo tamanho delas.

### Gravação

Atende o RF-01.

O site vai para uma pasta temporária ao lado da de saída, que no fim toma o lugar dela. A pasta de saída precisa não existir, estar vazia ou ter o arquivo `.falhaviva`, que a geração põe nela: sem isso, um `--saida` errado apagaria a pasta de alguém. A pasta anterior só é apagada depois da troca; uma falha na troca a devolve.

## Interfaces

### Comando

```bash
uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site
```

Código 0 no sucesso, 1 na falha de uma etapa e 2 no argumento errado, como no `coletar`. A saída diz as páginas por idioma, o que falta a um idioma que não foi gerado e o peso da maior página.

### Endereços

| Página         | Português                 | Inglês                      |
| -------------- | ------------------------- | --------------------------- |
| Inicial        | `/`                       | `/en/`                      |
| Lista completa | `/falhas/`                | `/en/flaws/`                |
| Falha          | `/falhas/CVE-2026-40217/` | `/en/flaws/CVE-2026-40217/` |
| Glossário      | `/glossario/`             | `/en/glossary/`             |
| RSS            | `/rss.xml`                | `/en/rss.xml`               |
| Erro           | `/404.html`               | `/en/404.html`              |

Mais `/sitemap.xml`, `/robots.txt` e `/estaticos/<impressão>/…`. O verbete é a âncora do código dele, e o mês, `#m2026-11`. Esses endereços são estáveis.

A newsletter só existe em português, e o rótulo em inglês diz isso: "Newsletter (Portuguese)".

### RSS

As 50 falhas mais recentes, com o endereço da página como `guid` permanente e a data de entrada, à meia-noite UTC, como `pubDate`.

### Política de segurança de conteúdo

```text
default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self';
connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
```

Com medição, `script-src` ganha `https://www.googletagmanager.com`; `img-src` e `connect-src` ganham `https://*.google-analytics.com` e `https://*.googletagmanager.com`, e `connect-src` também `https://*.analytics.google.com`, no lugar de `'none'`. Toda página tem `<meta name="referrer" content="no-referrer">`.

## ADRs

### ADR-1 — HTML por t-strings, sem motor de templates

**Decisão.** As páginas são funções que devolvem t-strings (PEP 750), renderizadas por um módulo próprio que escapa tudo.
**Alternativas.** (a) Jinja2. (b) `str.format` e `html.escape` à mão. (c) Um gerador de sites.
**Porquê.** O Python 3.15 traz o que é preciso, e o projeto segue sem dependência de runtime (RNF-01). Com a t-string, o escape não depende de alguém lembrar dele: o valor chega separado do texto. O mypy confere os nomes, o que um template em arquivo não permite. O ruff, o black e o mypy do lock aceitam a sintaxe.
**Trade-off.** O módulo de escape é nosso e precisa ser testado como código de segurança. O HTML fica em arquivos `.py`.

### ADR-2 — JavaScript puro, sem etapa de compilação

**Decisão.** Módulos JavaScript com tipos em JSDoc, servidos como estão e testados com o `node --test`.
**Alternativas.** (a) TypeScript com `tsc`. (b) Um empacotador. (c) Um framework.
**Porquê.** São cinco arquivos pequenos. O TypeScript traria um segundo gerenciador de pacotes, um segundo lock e uma etapa entre o código e o que vai ao ar. O `node --test` vem com o Node.
**Trade-off.** Os tipos não são conferidos por ferramenta. O portão e o CI passam a precisar do Node.

### ADR-3 — A escolha é aplicada por CSS

**Decisão.** Um script síncrono marca o `<html>`, e o CSS esconde.
**Alternativas.** (a) Um módulo que remove itens. (b) Montar a lista no navegador a partir de um JSON.
**Porquê.** Na (a), a lista inteira aparece e encolhe. Na (b), não há página sem script. Com o CSS, o que é pintado primeiro já é o certo.
**Trade-off.** Um script síncrono na cabeça e uma regra por tecnologia, gerada da lista fechada e conferida por teste.

### ADR-4 — Montar na memória, conferir e só então gravar

**Decisão.** O site inteiro é um mapa de caminho para bytes, conferido antes de qualquer escrita, e a pasta é trocada de uma vez.
**Alternativas.** (a) Gravar página a página. (b) Conferir depois, num comando à parte.
**Porquê.** Uma falha nunca deixa um site pela metade, e não há como publicar sem conferir. São cerca de 110 páginas por idioma, poucos megabytes.
**Trade-off.** A troca de pasta são duas renomeações: entre elas, por um instante, a pasta não existe. Quem publica usa a pasta depois que o comando termina.

### ADR-5 — A pasta de saída tem uma marca

**Decisão.** Só uma pasta ausente, vazia ou com `.falhaviva` pode ser substituída.
**Alternativas.** (a) Substituir sempre. (b) Só gravar por cima, sem apagar.
**Porquê.** A (a) apaga o que não é do projeto. A (b) deixa no ar a página de uma falha que saiu do catálogo.
**Trade-off.** Um arquivo a mais na pasta, que a publicação ignora.

### ADR-6 — Uma impressão só para todos os estáticos

**Decisão.** Os arquivos ficam em `/estaticos/<impressão>/`, com a impressão do conjunto.
**Alternativas.** (a) Impressão no nome de cada arquivo. (b) Nome fixo.
**Porquê.** Os módulos se importam por caminho relativo sem reescrever o código, e o endereço nunca muda de conteúdo, o que permite cache longo. No nome fixo, uma página nova poderia usar um script velho.
**Trade-off.** Mudar um arquivo renova todos, inclusive as fontes.

### ADR-7 — Os textos da interface num arquivo só, com os idiomas lado a lado

**Decisão.** `interface.toml`, com `pt` e `en` na mesma tabela.
**Alternativas.** (a) Um arquivo por idioma. (b) Os textos no código.
**Porquê.** Segue o ADR-6 da [spec 002](../002-explicacoes/design.md): quem muda uma frase vê a outra. Chave que falta é erro de leitura, e não um texto em branco na página.
**Trade-off.** O arquivo é longo.

### ADR-8 — O modelo é lido do arquivo e conferido de novo

**Decisão.** `gerar` é um comando separado, que não confia no JSON.
**Alternativas.** (a) Gerar no fim da coleta, com os objetos em memória.
**Porquê.** A página pode ser gerada sem token e sem rede, quantas vezes for preciso, e testada com um modelo pequeno. O arquivo passa por fora do processo, e um nome de pasta sai dele.
**Trade-off.** A leitura repete conferências da coleta.

## Impacto no código existente

- `__main__.py` e `erros.py` ganham o comando e as etapas; `coletar` não muda.
- `textos.py` passa a aceitar `[verbete.en]`, e `modelo.py` a gravá-lo quando existe; sem ele, os bytes do modelo são os mesmos.
- O hook e o job `Qualidade` ganham `node --test`, com o `setup-node` fixado por SHA; o CodeQL ganha `javascript-typescript`. O nome do job não muda.
- `.gitignore`: a pasta `site/`.
- [CLAUDE.md](../../CLAUDE.md), [CONTRIBUTING.md](../../CONTRIBUTING.md), [docs/stack.md](../../docs/stack.md), [README.md](../../README.md) e [README.en.md](../../README.en.md): o comando, a estrutura, os textos da interface e as armadilhas novas (RF-20).
- `.gitattributes`: `*.woff2` como binário, para o hash das fontes não mudar com o sistema.

## Estratégia de testes

- **Escape:** cada contexto (texto, atributo, lista, XML) com um valor hostil e o mesmo valor inofensivo como controle; valor em posição recusada.
- **Leitura:** um modelo mínimo válido é o controle; cada recusa troca um campo por vez e confere a mensagem.
- **Site inteiro:** um modelo de teste com os dois idiomas e um caso de cada: as quatro ações, com uma e várias faixas, sem tipo, com quatro tipos, sem resumo, ransomware, sem suporte, muitos pacotes, primeira semana da cobertura e item que não atinge. Outro, sem `en`, confere que nenhuma página cita o inglês; o controle é o primeiro.
- **Conferência:** cada regra com uma página que a viola e a mesma página sem a violação. O teste conta as páginas lidas, para um site vazio não passar.
- **Escape de ponta a ponta:** um produto com `<script>` e aspas aparece escapado na inicial, na página, na lista e no RSS, e o teste confere antes que ele está nas quatro.
- **Determinismo:** duas gerações, uma delas com os itens lidos de outro processo e outro `PYTHONHASHSEED`, dão os mesmos bytes.
- **Gravação:** pasta com conteúdo alheio recusada e intacta; falha em cada passo da troca deixa a anterior; o controle troca.
- **JavaScript:** os núcleos com armazenamento, cookie e `gtag` injetados, inclusive lançando erro; o CSS por tecnologia contra a lista de `tecnologias.py`.
- **Comandos:** nomes hostis por ecossistema (espaço, `;`, `$(…)`, `-opção`), com o controle aceito.
- **Fontes:** o hash de cada arquivo e a presença da licença.
- **Navegador, à mão e registrado:** axe, de 320 a 1280 px, nos dois temas, com e sem script, por teclado, com leitor de tela e em alto contraste; nenhum pedido para fora antes do aceite; CLS com escolha guardada e banner.
- **Sabotagem:** cada guarda é quebrada uma vez antes do commit, e o teste é visto falhando, com o cruzamento dos que nenhuma sabotagem derrubou.

## Desvios

1. **Layout (RF-15):** `idiomas.py` guarda os códigos dos idiomas, que o calendário já usa e que a interface e os endereços também vão usar.
2. **Gramática fechada (ADR-1):** em vez de olhar só as aspas em volta do valor, `marcacao.py` confere todo o texto fixo contra uma gramática pequena. Com isso também são recusados o atributo entre aspas simples, o comentário, o `<style>`, o `<script>` com conteúdo e a marca que começa numa t-string e termina em outra.
3. **Marcação montada (RF-02):** um `Marcado` não entra em atributo, porque as aspas dele o fechariam, e o de HTML não entra em XML, nem o contrário. Conversão e formato (`{x!r}`, `{x:03}`) são recusados.
4. **Caracteres (RF-02):** um valor com caractere que a XML 1.0 não aceita é recusado nas duas linguagens. A conferência de campo da coleta deixa passar alguns, como o U+FFFE.
5. **Desenho:** as imagens saíram do repositório, e a seção passou a guardar só as decisões e os valores. A comparação com o desenho é feita elemento por elemento, na etapa de cada tela, e não por imagem no fim.
6. **Modelo lido (RF-02):** `ler_modelo` devolve o `Modelo` das specs anteriores, sem um `ModeloLido` à parte. `Verbete` passa a guardar os textos em `pt` e em `en`, e com isso o que `serializar` grava é, por igualdade, o que `ler_modelo` devolve.
7. **Recusas a mais (RF-02):** `atinge`, `tecnologias` e `acao` precisam concordar com `motivos`; motivo, tecnologia e tipo repetidos num item e pacote sem faixa são recusados. Um campo desconhecido é ignorado, porque o formato só cresce.
8. **Conferências compartilhadas (RF-02):** `eh_link`, em `kev.py`, e `eh_codigo_de_verbete`, em `textos.py`, valem na coleta e na leitura. `Leitor` ganha `booleano`, e `ler_json`, o nome do que está lendo.
9. **Chaves por etapa (RF-15):** as chaves da interface são declaradas em `interface.py`, e cada etapa acrescenta as dos textos que passa a usar. O mypy confere cada chamada, a leitura exige exatamente as chaves declaradas, e um teste confere que todas são usadas. Um plural tem sempre `{n}`, e as duas formas têm os mesmos campos.
10. **Textos do desenho:** a etapa 3 também traz o parágrafo de apoio da ação, o texto da ligação para o aviso, o nome das tecnologias e o texto de cada linha do registro.
11. **Faixas (RF-08):** as faixas de um pacote com a mesma versão corrigida ficam numa linha só, separadas por `|`, como no desenho.
12. **Nome (RF-07):** "a primeira palavra dele já está no nome do fabricante" vale por palavra inteira: "Core", de "CoreOS", continua com o fabricante. Nos 100 itens, o resultado é o mesmo.
13. **Recusas a mais na leitura (RF-02):** ação que não concorda com os pacotes e entrada de antes da cobertura. A primeira faria a frase prometer uma versão que não existe; a segunda sumiria do registro.
14. **Ordem do registro (RF-04):** as linhas seguem a ordem do desenho, que não é a dos códigos no modelo.
15. **Desenho refeito:** antes da etapa 4, o desenho passou a usar o modelo de 30/11/2026 e as funções das etapas 1 a 3, e ganhou a escala de fontes e a largura dos textos. A contagem da semana de 23 a 29 de novembro é 7, e não 6: a do exemplo anterior não tinha o item do Xen Orchestra.
16. **Estáticos (ADR-6):** a leitura e a impressão ficam em `estaticos.py`, e não em `moldura.py`. Só vai ao ar o que está na lista dele: um arquivo esquecido na pasta não é publicado.
17. **Um idioma só (RF-15):** o texto "explica cada uma delas em português e em inglês", do rodapé, tem uma versão sem a menção, usada enquanto o inglês não é gerado.
18. **Área de toque (RNF-04):** cada item do menu responde também em metade do vão de cada lado, e o menu quebra a linha quando não cabe. Nenhum dos dois muda o que se vê nas larguras do desenho.
19. **Scripts por etapa:** a moldura traz os elementos que os scripts usam, e cada `<script>` entra na etapa em que o arquivo é escrito.
20. **Contagens da escolha (RF-04):** em vez de um atributo por linha, a lista traz um só, por conjunto de tecnologias (`js+php:1:4:9`: a semana, as 26 semanas e as anteriores). Somadas por linha, uma falha de duas tecnologias seria contada duas vezes.
21. **Inicial sem script (RF-06):** o título do registro é "Registro de 26 semanas", no lugar de "Marque o que você usa", e as frases que falam da escolha não aparecem. O desenho só tinha o estado com script.
22. **Linha do registro (RF-04, RNF-04):** o que se vê é escondido do leitor de tela, que recebe as contagens numa frase só: a do botão ou, sem script, a de um texto fora do desenho.
23. **Eixo dos meses:** cada nome fica no dia em que o mês começa. O mês que começou antes da janela não aparece, nem o que começa a menos de 21 dias do fim, que não caberia no celular.
24. **Textos que o desenho não tinha:** a semana sem nenhuma falha, a semana com uma falha só, o quinto pacote, o nome dos ecossistemas, e o título e a descrição de cada página.
25. **Semana da falha (RF-07):** a ligação leva à inicial enquanto ela lista a semana, e depois ao mês, na lista completa. "Ver todos os tipos no glossário" leva ao verbete principal.
26. **Item de duas tecnologias (RF-07):** a página tem um registro por tecnologia, na mesma escala. Nenhum item tem duas, no modelo de 30/11/2026.
27. **Fonte repetida (RF-07):** um endereço que está nas notas e nos avisos aparece uma vez, com o nome que tem nas notas.
28. **Bloco que abre (RF-10, RF-11):** o verbete e o mês são o mesmo bloco, em `dobra.py`. Os três textos de um verbete ficam em `glossario.py` e servem também à página da falha.
29. **Ordem do glossário (RF-10):** o empate segue o nome em português, sem os acentos e nos dois idiomas, como no desenho. Só entra o verbete de alguma falha que tem página.
30. **Altura do tremor (RF-10, RF-11):** a fórmula do desenho ganhou um teto no glossário, onde a nona falha passaria da altura do SVG.
31. **Tabela no celular (RF-11):** o fabricante e a data estão no HTML nas duas formas, a de coluna e a de sob o produto, e a folha de estilo mostra uma por largura. Com uma tabela só em CSS, o leitor de tela perderia as colunas.
32. **Cor da ação na lista (RF-11):** a cor de sinal é só de "Atualizar" e "Conter", como na inicial e na falha. O desenho da lista a dava também a "Sem correção registrada", e foi mudado em 2026-12-01.
33. **Escolha na lista (RF-11):** a faixa vem vazia, e a folha de estilo só a mostra com escolha. Os textos, os nomes das tecnologias e o traço de cada quantidade vêm em atributos; o script só conta os itens da página.
34. **Textos que o desenho não tinha:** a lista em inglês, a abertura com menos de duas falhas de um dos lados, o mês sem falha de quem programa ou sem os demais, o glossário com um tipo ou nenhum, e o título e a descrição das três páginas.
35. **Descrição no RSS (RF-13):** é escapada para o HTML e de novo para o XML, porque quem lê o RSS a trata como HTML. O título é texto, e o idioma do resumo vai em `xml:lang`.
36. **Mapa do site (RF-16):** é feito das páginas montadas, e por isso não lista nenhuma que não exista.
37. **Recurso de fora (RNF-02, RNF-03):** a conferência recusa qualquer recurso de fora escrito na página, com ou sem medição. A política com medição abre exceção para os hosts do Google, mas quem busca lá é o script, depois do aceite.
38. **Regras a mais na conferência:** o endereço de origem não enviado, `target`, `ping` e `referrerpolicy` recusados, o pedido de não indexação só na página de erro, o mapa com todas as páginas uma vez cada, e o que as folhas de estilo carregam. Um endereço numa forma que a leitura da folha não entende também é recusado. **Revisto em 2026-12-04:** a ligação para outro site abre outra aba, para a pessoa não sair do FalhaViva ao abrir o aviso ou uma fonte. A conferência aceita o `target` só como `_blank`, só junto do `rel="noopener"`, que tira da página aberta o acesso à janela de origem, e só em ligação para outro site; a ligação para outro site sem os dois é recusada, e a do próprio site com `target` também. Cada uma termina com "(abre em nova aba)", só para o leitor de tela (técnica G201 da WCAG); a tela não muda. O `ping` e o `referrerpolicy` continuam recusados, e o endereço de origem continua sem ser enviado.
39. **Títulos (RNF-04):** a sequência de fora do `<main>` é conferida à parte, porque o banner, que tem um `h2`, vem antes do `h1` na página.
40. **Peso (RNF-05):** a lista, o glossário e a página de erro, que o requisito não cita, têm o limite da inicial.
41. **Etapa a mais:** `montagem`, para o valor que a leitura aceita e a página não (desvio 4). A mensagem diz a página, e as das falhas são montadas antes das que as reúnem, para que seja a da falha com o valor.
42. **Saída (RF-01, ADR-5):** um atalho para outra pasta é recusado, e também o modelo dentro da pasta de saída, que a troca apagaria. Se a pasta anterior não puder ser apagada depois da troca, a geração termina com sucesso e o relatório diz o nome dela.
43. **Variável vazia (RF-17):** vale como ausente. É assim que o GitHub Actions entrega uma variável que não foi definida.
44. **Códigos e nomes (RF-05):** vêm de um atributo da marca de `preparo.js`, em toda página, na ordem do registro. Os dois scripts leem a lista dali, e nenhum a repete; o atributo da faixa e o de cada botão, com os nomes, saíram.
45. **Onde cada script entra:** `preparo.js`, em toda página; `painel.js`, na inicial, na lista e no glossário, que são as que mudam com a escolha ou com a âncora.
46. **Primeira pintura (RNF-05):** `painel.js` tem `blocking="render"`: no navegador que o aceita, as contagens já aparecem certas. Sem ele, o deslocamento medido vai até 0,057, dentro do limite.
47. **"Ver todas" (RF-11):** põe no `<html>` todos os códigos, em vez de tirar o atributo, para a faixa continuar lá.
48. **Escolha trocada em outra página (RF-05):** a página a relê quando outra aba a troca e quando o "voltar" a devolve como estava. A que não pôde ser guardada não é relida: vale até a página fechar.
49. **Âncora (RF-10):** serve também ao mês da lista, e o bloco aberto por ela vai ao topo da tela. O navegador só abre sozinho o bloco quando a âncora está dentro dele.
50. **Linha marcada (RF-04):** a folha a acha pelo `aria-pressed` do botão (`:has`), sem uma classe à parte. O sinal da caixa está sempre na página, e some sem a marca.
51. **Módulos (RNF-05):** um script só pode carregar um vizinho, e numa forma só; qualquer outra é recusada, como o endereço desconhecido na folha. O peso soma o que um módulo carrega, e o que esse carrega.
52. **Documentação antecipada (RF-20):** o comando `node --test` e o Node entraram já nesta etapa nos dois READMEs e no `CLAUDE.md`, porque o hook passou a precisar dele.
53. **"Gerenciar Cookies":** com medição, o botão do rodapé já aparece, mas só age a partir da etapa 9.
54. **Script calado (RF-19):** com o consentimento só negado, o `gtag.js` já carregado ainda envia sinais sem cookie. A chave `ga-disable-<identificador>`, que ele confere antes de cada envio, entra em toda recusa e sai no aceite.
55. **Resposta de outra página (RF-19):** quando a aba volta à frente, ou quando um "voltar" devolve a página como estava, a resposta é relida e aplicada. A que sumiu não muda a da página aberta.
56. **Resposta que não pôde ser guardada (RF-19):** vale na página aberta mesmo contra uma antiga que não pôde ser apagada.
57. **Foco (RF-18):** ao fechar, vai para o primeiro controle depois do banner ou, se ele foi reaberto, para o botão que o reabriu, sem rolar a página. Quem está com o foco fora do banner continua onde está.
58. **Esc (RF-18):** fecha o banner reaberto, sem mudar a resposta. Na primeira visita não faz nada, porque não vale como resposta.
59. **Onde entra o script da medição:** em toda página com medição, depois do painel e sem `blocking="render"`, que só atrasaria a primeira pintura: o banner não desloca nada.
60. **Foco atrás do banner (RNF-04):** aberto, o cartão cobria por inteiro o elemento com foco em parte das páginas (WCAG 2.2, critério 2.4.11). Com ele aberto, a rolagem para acima dele e o fim da página ganha o mesmo espaço; numa tela baixa, como a do zoom de 400%, ele ocupa até 60% da altura. O desenho mostra o espaço no pé da página. **Revisto em 2026-12-02:** o espaço deixou de ser fixo (272 px, a altura do cartão mais alto, somados ao fim do `body`): o `medicao.js` mede o cartão e grava a altura, com a distância dele ao pé da janela e 16 px de folga, em `--recuo-do-banner`, e o espaço troca o de baixo do rodapé em vez de somar. Entre a última linha do rodapé e o cartão ficavam de 59 a 87 px; ficam de 27 a 30 px.
61. **Contagem anunciada (RF-04):** a frase muda dois quadros depois do filtro. No mesmo quadro em que boa parte da lista some ou volta, o NVDA não a anunciava. Ao abrir a página, continua mudando antes da primeira pintura.
62. **Espaço para o leitor de tela (RNF-04):** entre o nome e a CVE, e entre a fonte e o endereço, que a folha põe em linhas separadas, há um espaço só para ele. Sem ela, o NVDA lia "TanStackCVE-2026-45321".
63. **Palavra sozinha no fim (revisto em 2026-12-05):** o `text-wrap: pretty` não mexe em texto de duas linhas, e a última palavra descia sozinha em títulos, aberturas, notas e na coluna da ação (nove vezes na inicial, no desktop). Em toda frase de cinco palavras ou mais, as duas últimas ficam juntas, com um espaço que não quebra: `sem_palavra_sozinha`, em `interface.py`, nos títulos e parágrafos de prosa, e a mesma regra em `escolha.js`, no texto que o script monta. Com menos palavras o texto é um rótulo, como o nome de uma tecnologia na coluna do registro, e fica como está. O nome de um verbete só ganha a junção como título, no glossário; CVE, endereço, atributos e o RSS não mudam.
64. **Texto do banner (revisto em 2026-12-05):** passa a falar como o resto do site, "O FalhaViva usa cookies…", no lugar da primeira pessoa.

## Notas de implementação

- **Etapa 1:** 225 sabotagens (gramática, caracteres, posições, tipos, escape, marcação montada, códigos dos idiomas, semanas, meses, fuso e cada texto por extenso), todas vistas falhando. O cruzamento por caso mostrou um que elas não derrubavam na primeira rodada, o da t-string vazia, que ganhou a sua. Os 247 testes novos foram vistos falhando.
- **Datas em inglês:** o design só trazia os textos em português. Ficaram "November 23 to 29", "November 30 to December 6" e "December 29, 2025, to January 4, 2026".
- **Etapa 2:** 249 sabotagens (etapas, booleano, textos dos dois idiomas, serialização, tetos, datas, momentos, endereços, códigos, glossário, pacotes, tipos, ação, contradições e raiz), todas vistas falhando. O cruzamento por caso só deixou de fora casos que já existiam e não mudaram; os 463 testes novos foram vistos falhando.
- **Modelo de 30/11/2026, fora da suíte:** lido inteiro, com 344 itens, 100 que atingem, 41 verbetes e 888 endereços, o mais longo com 184 caracteres. Regravado, dá os mesmos 417.359 bytes.
- **Etapa 3:** 336 sabotagens (chaves, campos, plural, paridade, cada texto, endereços, nome, ação, passos, aviso, faixas, comandos, contagem, cobertura, escala, traço e as recusas novas da leitura), e 332 foram vistas falhando. As outras quatro não mudam o comportamento: a chave declarada duas vezes, que o `get_args` junta, e três formas equivalentes do mesmo código. O cruzamento por caso tirou um teste que não podia falhar e acrescentou o do número com zero depois do ponto. Os 407 testes novos foram vistos falhando.
- **Modelo de 30/11/2026, fora da suíte:** os 100 nomes e frases foram lidos um a um; os 86 pacotes com comando têm nome aceito, 27 páginas têm trecho sem dados, e o inglês fica de fora, por faltarem os 41 verbetes.
- **Etapa 4:** 177 sabotagens (marcas de busca, menus, rodapé, banner, medição, impressão, política, identificador, textos, folha, cores, contraste, fontes e ícone). Na primeira rodada, três passaram: o encadeamento da exceção, o dígito de outro alfabeto no identificador e a largura do celular em só um dos dois lugares; os testes foram corrigidos. A quarta era código sem efeito, que saiu. Todas as outras foram vistas falhando, e os testes novos também.
- **Fontes:** 49.188 bytes (Archivo) e 25.016 bytes (Spline Sans Mono). A redução mantém a data do original, e com isso dá sempre os mesmos bytes.
- **Fonte que chega tarde (RNF-05):** `font-display: optional`, com a fonte pedida na cabeça da página. Numa primeira visita lenta, a página fica na fonte do sistema, e a próxima já usa a do site.
- **Desenho:** cabeçalho, rodapé e banner comparados elemento por elemento em 34 pares (390 e 1280 px, dois temas, dois idiomas, menu de cada página, banner e foco), sem diferença. Um controle com três valores trocados foi acusado. Também sem achado no axe, sem rolagem horizontal e sem pedido para fora em 108 combinações de 320 a 1280 px.
- **Etapa 5:** 205 sabotagens (semanas, frase, registro, escolha, contagens, lista, abertura, alertas, ação, pacotes, tipos, fontes, outras falhas, eixo, nomes e folha). Na primeira rodada, duas passaram: o idioma do eixo e o mês a 20 dias do fim; os testes foram corrigidos. Os testes novos da inicial e da falha foram vistos falhando, por caso.
- **Desenho:** inicial e falha comparadas elemento por elemento em 57 pares (390 e 1280 px, dois temas, dois idiomas, os sete casos de falha, blocos abertos e foco), com a inicial sem nada marcado. Sem diferença: no foco de uma linha do registro, o controle tem o mesmo contorno, o mesmo tamanho e a mesma cor, em outra ordem na página. Um controle com três valores trocados foi acusado. Sem achado no axe e sem pedido para fora em 144 combinações de 320 a 1280 px, com e sem script, e nada passa da tela nas 100 páginas de falha, a 320 px.
- **Peso (RNF-05):** comprimidas, a inicial tem 5 KB e a página com mais pacotes, 4 KB, sem os arquivos que carregam.
- **Etapa 6:** 330 sabotagens (tremor, bloco, ordem e textos do glossário, meses, falhas, tabela, faixa, erro, RSS, mapa, folha e cada texto nos dois idiomas). Na primeira rodada, seis passaram, todas de um texto conferido só num dos idiomas ou numa das formas; os testes foram completados. Os 132 testes novos foram vistos falhando, por caso.
- **Desenho:** lista, glossário e erro comparados elemento por elemento em 49 pares (390 e 1280 px, dois temas, blocos fechados e abertos, foco, e a lista com a escolha simulada). A única diferença está nos quatro pares do glossário em português a 390 px: "Script injetado na página (XSS)" quebra em outra palavra, porque o trecho mede 210,97 px com a fonte reduzida e 211,02 px com a original, e a coluna tem 210,97 px. A 391 px, os quatro são iguais, e a diferença foi aceita em 2026-12-01: a altura não muda. Um controle com quatro valores trocados foi acusado, e os 57 pares da etapa 5 continuam como estavam. Sem achado no axe e sem pedido para fora em 240 combinações de 320 a 1280 px.
- **Peso (RNF-05):** comprimidas, a lista tem 14 KB e o glossário, 13 KB, sem os arquivos que carregam.
- **Etapa 7:** 245 sabotagens (marcas, atributos, recursos, folhas, ligações, estrutura, busca, idiomas, mapa, peso, montagem, pasta de saída, cada passo da troca, argumentos e relatório). Na primeira rodada, seis passaram: o `h6`, o espaço em `url( … )`, os títulos depois do `<main>`, o texto depois de um script, a âncora sem caminho e o caminho de saída terminado em `..`; os testes foram completados. O do `url( … )` mostrou uma falha da própria conferência, que ignorava um endereço que não entendia e agora o recusa. Os testes novos foram vistos falhando, por caso.
- **Modelo de 30/11/2026, fora da suíte:** 104 páginas em português e 113 arquivos, com 1,0 MB, em cerca de 1 segundo; o inglês fica de fora, por faltarem os 41 verbetes. A página mais pesada é a lista, com 93.993 bytes. Com textos de enchimento no inglês e com medição, as 208 páginas também passam na conferência.
- **Etapa 8:** 86 sabotagens nos núcleos (leitura, gravação, troca, releitura, soma, frases e preparo), 102 no Python, na folha e nos workflows, e 25 em `painel.js`, estas com o navegador. Na primeira rodada, cinco passaram. O peso só exercitava um nível de módulos, o teste das classes aceitava o nome de outra e faltava conferir os textos de volta depois de "Limpar": os três foram corrigidos. Uma era código sem efeito, que saiu. A da volta à página passa porque o Chrome também entrega o evento da outra aba a quem volta; sem os dois caminhos, falha. Os testes novos foram vistos falhando, por caso.
- **Desenho:** seletor marcado, estados vazios, lista filtrada e "ver todas" iguais em 46 pares (390 e 1280 px, dois temas, e a inicial nos dois idiomas), com os scripts de verdade. Nos 142 pares de todas as etapas, só as cinco diferenças já registradas: a quebra de um título do glossário e a ordem do botão no foco de uma linha. Um controle com valores trocados foi acusado. Sem achado no axe e sem pedido para fora em 240 combinações de 320 a 1280 px, sem script e com a escolha guardada.
- **Navegador:** 50 conferências sem erro: teclado, gravação, o outro idioma, "Limpar", a faixa, a volta, outra aba, valor adulterado, armazenamento bloqueado, âncoras e sem script. Com a rede lenta e a escolha guardada, o deslocamento foi 0 nas 18 combinações.
- **Peso (RNF-05):** os três scripts têm 15 KB antes de comprimir. A página mais pesada continua a lista, com 99.502 bytes.
- **Etapa 9:** 98 sabotagens no núcleo (cookies, guarda, recuos, comandos, chave e releitura), 40 no Python e no contrato entre os scripts e as páginas, e 29 em `medicao.js`, estas com o navegador. Na primeira rodada, três passaram, todas em `medicao.js`: o cookie no domínio do host, a página que rolaria ao fechar e a volta à aba sem resposta. As conferências foram completadas. Uma quarta era código sem efeito, que saiu. Os testes novos foram vistos falhando, por caso, e o que não podia falhar foi tirado.
- **Script do Google, de verdade:** baixado uma vez, com todo envio respondido na própria máquina. Uma visualização por página, e nenhuma a mais com âncora, rolagem ou novo aceite; nada enviado depois da revogação, nem ao sair da página, nem quando o aceite é desfeito antes de o script chegar; e os cookies `_ga*` removidos. O controle, sem a chave `ga-disable`, enviou nos dois últimos casos.
- **Navegador:** 67 conferências sem erro, com o domínio de verdade apontado para a máquina: cookie e atributos dele, teclado, foco, Esc, revogação, outra aba, a volta, armazenamento e cookies bloqueados e sem script. Antes do aceite, nenhum pedido para fora e nenhum cookie, e o deslocamento ficou abaixo de 0,1 nas sete páginas medidas.
- **Desenho:** o banner aberto pelo script em 16 pares (inicial nos dois idiomas, falha e glossário, 390 e 1280 px, dois temas) e os 142 pares das outras etapas, com ele fechado: só as diferenças já registradas. Sem achado no axe e sem pedido para fora em 240 combinações de 320 a 1280 px, com o banner aberto e sem script.
- **Peso (RNF-05):** os dois scripts novos têm 13 KB antes de comprimir. Com medição, a página mais pesada continua a lista, com 104.500 bytes.
- **Etapa 10:** 12 sabotagens na folha do banner e 7 no espaço, todas vistas falhando. O momento da frase, em `painel.js`, foi conferido no navegador e com o NVDA: com a versão anterior, o anúncio some.
- **axe:** sem achado em 240 combinações de 320 a 1280 px, nos dois temas, com o banner aberto, com a escolha guardada e sem script. Nenhum pedido para fora, nada passa da tela nas páginas a 320 px e nenhum controle que depende de script aparece sem ele.
- **Teclado:** 3.220 paradas do Tab em sete páginas e cinco telas (de 320 × 256 a 1280 × 800), com o banner aberto e fechado: todas alcançadas uma vez, na ordem, e nenhuma encoberta. Antes da correção, 284 de 1.932 ficavam inteiras atrás do banner.
- **Leitor de tela:** NVDA 2026.3.1 com o Chrome 158. O banner é a primeira região lida ao abrir a página, sem tomar o foco; ao fechar, o foco vai ao primeiro controle depois dele, e "Gerenciar Cookies" o reabre com o foco no título. O botão de cada tecnologia diz nome, contagens e estado, e a contagem nova é anunciada ao marcar, desmarcar e limpar. Títulos, marcos, blocos que abrem, listas e o idioma da outra língua são lidos como tais.
- **Alto contraste:** 32 páginas com as cores forçadas, nos dois esquemas, a 390 e a 1280 px: 4.396 textos, traços e bordas com contraste medido (4,5:1 e 3:1), a marca da caixa visível só no que está marcado e contorno em 512 paradas do foco. Sem as regras de alto contraste da folha, o mesmo ensaio acusou os traços, a marca da caixa e a faixa da semana.
- **Escolha e medição:** 50 e 67 conferências sem erro. Deslocamento 0 com a escolha guardada e a rede lenta, e abaixo de 0,1 com o banner. Antes do aceite, nenhum pedido para fora e nenhum cookie; depois dele, o controle: o script do Google é pedido e há uma visualização por página.
- **Desenho:** comparado outra vez depois das correções, em 16 pares com o banner aberto e 142 com ele fechado: só as diferenças já registradas. A comparação acusou o espaço no pé enquanto o desenho não o tinha, e uma vírgula no lugar do espaço para o leitor de tela.
- **Peso (RNF-05):** com medição, a página mais pesada continua a lista, com 105.036 bytes.

## Adendos

- **Seletor de idioma e menu do celular (11/12/2026, issue #77):** abaixo do nome, a faixa com os cinco itens do menu deixava o cabeçalho com 109 px a 390 px de largura e 153 px a 320 px, onde quebrava em duas linhas. Agora ele tem 65 px em qualquer largura.
  - **Seletor PT · EN:** a ligação para o outro idioma, no fim do menu, deu lugar a um seletor à direita, nas duas larguras. O idioma da página é texto marcado como o atual, com um traço de 2 px na cor `--sinal` e a letra na cor da tinta; o outro é uma ligação na cor `--apoio`. A sigla, em `--letra-apoio` e peso 700, é o que se vê; o leitor de tela lê o nome do idioma, no próprio idioma. Com um idioma só, o seletor não aparece.
  - **Menu do celular:** abaixo de 760 px, Semana, Todas, Glossário e RSS vão para um `<details>` aberto por um ícone de três traços, que viram um X. O painel ocupa a largura inteira sob o cabeçalho, com itens de 48 px de altura, e um véu escurece a página, que não rola: `--veu` é a tinta a 50% no tema claro e o preto a 60% no escuro. O véu nasce do `<summary>`, e por isso um toque nele fecha o menu sem script. `menu.js` só acrescenta o que o elemento não faz: fecha o painel ao tocar numa ligação, com Esc (o foco volta ao ícone), ao tocar fora, quando o foco sai dele e quando a tela passa de 760 px. O clique é ouvido só no documento: com um ouvinte de clique, o Chrome marca o `<details>` como clicável, e o NVDA lê "clicável" antes do ícone.
  - **Medidas:** no celular, o vão depois do nome cai de 24 para 12 px; com 24, o seletor e o ícone não cabem ao lado dele a 320 px. O ícone avança 10 px sobre a margem, para os traços se alinharem a ela como o nome do outro lado. No desktop, o menu fica entre o nome e o seletor, e continua sublinhado, como toda ligação do site. O banner (z-index 10) fica acima do cabeçalho e do véu (5).
  - **Alto contraste e movimento:** no alto contraste, o véu some e a borda do painel marca o fim do menu. A troca dos traços pelo X é desligada pela regra de movimento reduzido da seção 7.
  - **Alternativas:** manter a faixa (nada a abrir, mas o cabeçalho alto e quebrado em duas linhas a 320 px); deixar só "English" à vista ao lado do ícone (sem dizer em que idioma a página está); e o menu sem sublinhado (a barra mais leve, mas com uma exceção à regra da ligação sublinhada).
  - **Conferência:** o cabeçalho foi comparado com o desenho, elemento por elemento, em 10 pares (320, 390 e 1280 px, dois temas, dois idiomas, menu aberto e fechado), sem diferença; três controles, um de texto, um de caixa e um do ícone, foram acusados. O véu, o X, a página parada e o banner por cima foram medidos à parte, porque a comparação não lê pseudo-elementos. O axe ficou sem achado, e nenhuma página rolou para o lado, em 30 combinações; sem script, o ícone abre o menu e o véu o fecha.
- **Rodapé em grupos com título (11/12/2026, issue #81):** o menu do rodapé era uma grade de duas colunas que misturava páginas, assinatura, código e um botão de configuração, com itens de 44 px que não se alinhavam às linhas da ficha; e a política de privacidade ficava solta no meio da barra de baixo.
  - **Grupos:** as ligações ficam em três grupos com título, num `<nav>` só, cada um uma lista: "O projeto" (Semana, Glossário, Código no GitHub), "Acompanhe" (RSS, Newsletter) e "Outras ferramentas" (Tokenômetro, WebVigil, MailVigil e TLSVigil, numa aba nova). O título é um `<h2>` na cor `--apoio`, em `--letra-apoio`, peso 700 e espaçamento de 0,04em, sem maiúsculas. O Tokenômetro, como a newsletter, só existe em português e leva `hreflang="pt-BR"` e, no inglês, "(Portuguese)"; os outros seguem o idioma da página, com o `/en/` deles no inglês.
  - **Lugar:** a ficha fica sob a descrição, à esquerda; os grupos, à direita, com 72 px de vão. No desktop, eles descem 40 px, e os títulos ficam na altura da descrição, abaixo do nome; no celular, vêm depois da ficha, em duas colunas.
  - **Barra de baixo:** "Vínculo" sai da ficha e vira frase da nota da marca CVE; à direita ficam a política, "Gerenciar Cookies" e a licença. "Código Aberto" vira "Código no GitHub". O nome do rodapé ganha o ícone do cabeçalho.
  - **Alternativas:** a ficha numa faixa de quatro colunas, abaixo dos grupos (mais perto do rodapé de outras ferramentas, mas a ficha longe do texto que ela explica, e o rodapé mais alto); e os grupos na altura da ficha (um vão no alto, à direita, e 75 px a mais).
  - **Conferência:** o rodapé foi comparado com o desenho, elemento por elemento, em 6 pares (390 e 1280 px, dois temas, dois idiomas), sem diferença; três controles, um de texto, um do ícone e um de caixa sem texto, foram acusados. O axe ficou sem achado, e o rodapé coube sem rolagem lateral a 360, 390, 430 e 1280 px.
  - **Faixa de 760 a 1199 px (11/12/2026):** com os grupos ao lado, a ficha ficava estreita, e o nome de uma fonte quebrava em duas linhas: até 1050 px em português e até 1150 em inglês. Nessa faixa, os grupos descem para baixo da ficha, ainda em três colunas e sem os 40 px. A alternativa, deixar os grupos ao lado e pôr o rótulo da ficha sobre o valor, como no celular, deixava o rodapé de 19 a 43 px mais baixo, mas mudava o desenho da ficha antes do celular. A comparação passou a 11 pares (mais 760, 1024, 1180 e 1200 px), sem diferença, com dois controles acusados; varrido de 10 em 10 px, de 760 a 1300, o rodapé não quebra a ficha nem rola para o lado.
- **Prévia de um link (25/12/2026):** o endereço de uma página, enviado numa conversa ou numa rede social, aparecia só com texto. Toda página indexada passa a ter as marcas do Open Graph, com o título e a descrição dela, e o `twitter:card`.
  - **Imagem:** uma por idioma, porque ela tem texto, e a mesma em todas as páginas do idioma: `previa-pt.png` e `previa-en.png`, de 1280 × 640 px. Ficam em `/estaticos/<impressão>/`, como os outros estáticos. O endereço é inteiro, porque quem o busca é outro serviço.
  - **Peso (RNF-05):** a página não carrega a imagem, que não entra na conta. As marcas somam cerca de 1 kB por página, antes da compressão.
  - **Conferência:** o site é recusado se uma página indexada não tiver uma imagem, e só uma, ou se ela não for um arquivo do próprio site. A página de erro fica sem prévia.
  - **Alternativa:** uma imagem por falha, com o nome do produto. Pediria gerar imagem a cada publicação, com uma dependência de runtime que o projeto não tem.

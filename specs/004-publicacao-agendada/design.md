---
feature: Publicação agendada, com cabeçalhos, conferência no ar e aviso de dado velho
status: concluído
date: 2026-12-01
related:
  - 001-coleta-e-classificacao/requirements.md
  - 003-paginas/requirements.md
origin: concepção
---

# 004 — Publicação agendada — design

## Visão geral da abordagem

Um workflow novo, `publicar.yml`, com três gatilhos: o agendamento, o push na `main` que muda o que vai ao ar e o disparo à mão. Ele roda o portão de qualidade no próprio commit e, num segundo job, coleta, gera, compara com o que está no ar, envia e confere. Um terceiro job mede o desempenho. Nenhum dado passa de uma execução para outra.

O que tem lógica fica em Python, no pacote, com teste: os arquivos da hospedagem (`paginas/hospedagem.py`), a comparação (`publicacao/comparacao.py`) e a conferência no ar (`publicacao/no_ar.py`). O workflow só encadeia comandos. O aviso de dado velho é HTML de toda página, escondido, que o `preparo.js` mostra antes da primeira pintura.

## Desenho

O aviso é uma faixa entre o cabeçalho e o `<main>`, igual nas cinco páginas.

| Item           | Valor                                                                            |
| -------------- | -------------------------------------------------------------------------------- |
| Lugar          | logo abaixo do cabeçalho, da largura da página, com o texto na coluna de 1160 px |
| Fundo          | `--realce` (`#D6DFD2` no claro, `#1E2924` no escuro)                             |
| Borda          | embaixo, 1 px, `--linha`                                                         |
| Espaço interno | 12 px em cima e embaixo, `--margem` dos lados (40 px; 16 px no celular)          |
| Letra          | 16 px, entrelinha 1,5, `--tinta`; a data em negrito; `text-wrap: pretty`         |
| Ligação        | no texto, sublinhada, na cor dele                                                |
| Altura         | 73 px a 1280 px e 121 px a 390 px, com a linha de baixo                          |
| Papel          | `role="status"`                                                                  |

O texto em português: "**Sem atualização desde {data}.** A coleta automática não está funcionando, e falhas mais novas podem não aparecer aqui. Consulte também o catálogo KEV, da CISA." Em inglês: "**Not updated since {data}.** The automatic collection is not running, and newer flaws may be missing here. Check the CISA KEV catalog as well." A ligação é "catálogo KEV" ("CISA KEV catalog").

Decisões:

- **"Sem atualização desde", e não "Dados parados desde".** A data da faixa é a da coleta. A do painel e a do rodapé ("Dados de…") são a da publicação do catálogo, quase sempre anterior, e as duas na mesma tela se contradiriam.
- **O catálogo KEV é uma ligação.** É o que o leitor precisa fazer quando o dado parou.
- **Sem botão de fechar.** O aviso vale enquanto o dado estiver parado, e guardar a dispensa pediria mais um dado no navegador.
- **Sem a cor de sinal.** Ela marca a ação de cada falha; a faixa fala do site, não de uma delas.

## Layout de módulos

```text
.github/
  dependabot.yml                  + npm, em /hospedagem, mensal
  lighthouse/
    celular.json, computador.json limites da medição no ar
  workflows/
    publicar.yml                  portão, publicação e medição
falhaviva/
  __main__.py                     + `comparar`, `conferir` e `coletar --anotar`
  erros.py                        + as etapas COMPARACAO e NO_AR
  rede.py                         + `Visitante`, o cliente do próprio site
  publicacao/
    __init__.py
    comparacao.py                 as páginas que sumiriam
    no_ar.py                      a conferência do que está no ar
  paginas/
    hospedagem.py                 cabeçalhos, exclusões e security.txt
    enderecos.py                  + caminhos dos arquivos da hospedagem
    gerador.py                    + os três arquivos no mapa do site
    moldura.py                    + a faixa e o momento da coleta na marca do preparo
    interface.py                  + as chaves do aviso
    estaticos/preparo.js          + a idade do dado
    estaticos/estilo.css          + a faixa
  textos/interface.toml           + o aviso, nos dois idiomas
hospedagem/
  package.json, package-lock.json o wrangler, com a árvore travada
  wrangler.json                   domínio, pasta e opções
docs/publicacao.md                o guia de quem mantém ou faz um fork
```

## Modelo de dados

`moldura.Site` ganha `coletado_em: datetime` (UTC), do campo que o modelo já tem. O formato do modelo não muda.

- **`rede.Visita`** (dataclass congelada): `status: int`, `cabecalhos: Mapping[str, str]` (nomes em minúsculas), `corpo: bytes`.
- **`comparacao.Comparacao`**: `no_ar: int`, `sumiram: tuple[str, ...]` (caminhos de página de falha, já conferidos).
- **`no_ar.Verificacao`**: `nome: str`, `problemas: tuple[str, ...]`, `tentativas: int`.

## Componentes

### Arquivos da hospedagem

`hospedagem.py` monta, a partir da medição (sim ou não) e do momento da coleta:

- **`/_headers`**: a regra `/*` com os cabeçalhos da tabela em "Interfaces", e a `/estaticos/*` com o cache longo. A política vem de `politica.politica`. Um valor com quebra de linha ou acima de 2.000 caracteres é recusado.
- **`/.assetsignore`**: a marca `.falhaviva`, que a hospedagem não deve receber.
- **`/.well-known/security.txt`** (RF-14): `Contact`, `Policy`, `Preferred-Languages: pt, en`, `Canonical` e `Expires`, 90 dias depois da coleta.

Os três entram no mapa de `montar_site` como os demais arquivos: são determinísticos e passam pela gravação inteira ou nada.

### Aviso

`moldura.py` põe a faixa em toda página, com a data por extenso, e `data-coleta` (ISO 8601, UTC) na marca do `preparo.js`. O preparo calcula `Date.now() - Date.parse(coleta)` e, acima de 48 horas, acrescenta a classe `parado` ao `<html>`. A folha esconde a faixa e só a mostra com essa classe. Data ilegível dá `NaN`, e relógio anterior à coleta dá negativo: nos dois a comparação é falsa, sem tratamento à parte. A faixa tem `data-nosnippet`, para um buscador não a mostrar como resumo da página.

### Visita ao site

`rede.Visitante` é a segunda saída da rede, sem token, e usa o mesmo `montar_abridor()`. O endereço é fixo no domínio de `enderecos.SITE`; só o caminho entra por parâmetro, e começa por uma barra só. Um status fora do 200 não é falha: é parte da resposta. O corpo tem teto de 2 MB e prazo, e a leitura em blocos é a mesma do `Cliente`, extraída para uma função comum. Uma exceção à parte, `visitar_sem_tls`, monta um abridor só com HTTP para a verificação do redirecionamento (RF-07), e lê apenas o status e o `Location`.

### Comparação

`comparar --site PASTA` lê o mapa do site no ar e o gerado, e extrai os caminhos de página de falha: só os que têm a forma fechada de `caminho_da_falha`, em qualquer idioma, com a CVE conferida. O resto do arquivo é ignorado e nunca é impresso. Se mais de 5 sumirem, falha e lista. Um mapa ausente, com status diferente de 200, sem nenhuma página de falha ou acima do teto é falha, e não "site vazio".

Conta páginas, e não CVEs: assim também pega um idioma inteiro que deixe de ser gerado, por faltar o texto de um verbete.

### Conferência no ar

`conferir --site PASTA` roda a lista de verificações do RF-07 e do RF-08, e imprime uma linha por verificação. Antes, espera o domínio responder (até 5 minutos, de 15 em 15 segundos: o certificado de um domínio novo demora). Um corpo diferente é conferido de novo, num orçamento de 3 minutos dividido por todas; status e cabeçalho errados reprovam na hora, menos um erro do servidor e um 404 (desvios 22 e 23). O corpo é comparado com o arquivo da pasta, byte a byte.

| Verificação                                      | O que se espera                                               |
| ------------------------------------------------ | ------------------------------------------------------------- |
| Inicial, lista, glossário e a falha mais recente | 200, corpo, cabeçalhos da regra geral e revalidação           |
| RSS, mapa do site e `security.txt`               | 200, corpo e revalidação                                      |
| `robots.txt`                                     | 200, e termina com o texto gerado                             |
| Cada estático                                    | 200, corpo, cabeçalhos e cache longo                          |
| Endereço que não existe, em cada idioma gerado   | 404, o corpo da página de erro e os cabeçalhos da regra geral |
| Página sem a barra do fim                        | 307 ou 308, para o endereço canônico                          |
| `/_headers`, `/.assetsignore` e `/.falhaviva`    | 404                                                           |
| `http://`                                        | 301 ou 308, para o mesmo endereço em `https`                  |

O `robots.txt` é a única folga: a zona pode pôr um bloco na frente dele. As mensagens nunca repetem o corpo nem um cabeçalho recebido; dizem o nome do cabeçalho e o tamanho do corpo.

### Anotação das pendências

`coletar --anotar` imprime, depois do relatório, uma linha `::warning title=Pendências::` com a contagem de cada tipo que tem alguma, só números e textos fixos. A lista continua no log, onde `_linha` já impede que um dado de fonte seja lido como comando. Sem a opção, nada muda para quem coleta à mão.

### Workflow

| Job        | Depende de | O que faz                                                                      |
| ---------- | ---------- | ------------------------------------------------------------------------------ |
| `portao`   |            | os mesmos passos do job `Qualidade` do CI, no mesmo commit                     |
| `publicar` | `portao`   | no ambiente `producao`; os passos abaixo                                       |
| `medir`    | `publicar` | Lighthouse no endereço real, celular e desktop; relatório guardado por 14 dias |

Os passos de `publicar`, nesta ordem:

1. Confere que `GA_MEASUREMENT_ID` existe e tem a forma (RF-09).
2. Baixa o commit, instala o uv e o Python.
3. Coleta, com o `GITHUB_TOKEN` só no ambiente desse passo, e `--anotar`.
4. Gera, com o identificador.
5. Compara com o que está no ar; pulado se a execução à mão pediu `sem-comparacao`.
6. Confere a ponta: baixa a `main` e compara as pastas que vão ao ar. Se diferem, avisa e pula o resto (RF-04).
7. Instala o wrangler (`npm ci --ignore-scripts`), sem credencial.
8. Envia, com `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID` só no ambiente desse passo.
9. Confere no ar.

Todos os jobs só rodam no repositório de origem e na `main`.

## Interfaces

### Comandos

```bash
python -m falhaviva coletar --saida CAMINHO [--anotar]
python -m falhaviva comparar --site PASTA
python -m falhaviva conferir --site PASTA
```

Códigos: 0 no sucesso, 1 na falha, 2 no argumento errado. Os dois comandos novos usam a rede, e nenhum lê variável de ambiente.

### Cabeçalhos

| Cabeçalho                      | Valor                                                                                                                     |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| `Content-Security-Policy`      | o de `politica.py`                                                                                                        |
| `Strict-Transport-Security`    | `max-age=31536000`                                                                                                        |
| `X-Content-Type-Options`       | `nosniff`                                                                                                                 |
| `Referrer-Policy`              | `no-referrer`                                                                                                             |
| `Permissions-Policy`           | câmera, microfone, localização, pagamento, USB, Bluetooth, serial, acelerômetro, giroscópio e magnetômetro, todos negados |
| `Cross-Origin-Opener-Policy`   | `same-origin`                                                                                                             |
| `Cross-Origin-Resource-Policy` | `same-origin`                                                                                                             |
| `Cache-Control`, em estáticos  | `public, max-age=31536000, immutable`                                                                                     |

Fora dos estáticos, o `Cache-Control` é o padrão da hospedagem, `public, max-age=0, must-revalidate`: uma regra geral se somaria à dos estáticos na mesma resposta.

### Hospedagem

`hospedagem/wrangler.json`: só arquivos, sem código; `custom_domain` com o domínio de `enderecos.SITE` (um teste confere que são o mesmo); `workers_dev` e `preview_urls` desligados; `observability` desligada; `not_found_handling: "404-page"`, que serve o `404.html` mais próximo e por isso responde no idioma do endereço; `html_handling: "auto-trailing-slash"`.

### Gatilhos e entradas

| Gatilho             | Detalhe                                                                   |
| ------------------- | ------------------------------------------------------------------------- |
| `schedule`          | `17 8,20 * * *`, em UTC: 5h17 e 17h17 em Brasília, fora do início da hora |
| `push` na `main`    | `falhaviva/**`, `hospedagem/**`, `.python-version` e o próprio workflow   |
| `workflow_dispatch` | `sem-comparacao` (booleano, padrão falso), lido por variável de ambiente  |
| Concorrência        | um grupo só, sem cancelar o que está em andamento                         |

### Ambiente `producao`

Segredos `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID`, variável `GA_MEASUREMENT_ID`, e só a `main` como origem. O token edita Workers e as rotas deles, numa conta e numa zona só.

## ADRs

### ADR-1 — Um workflow à parte, com o portão dentro

**Decisão.** `publicar.yml` dispara por `push` com filtro de caminhos e roda o portão no próprio commit.
**Alternativas.** (a) `workflow_run` depois do CI. (b) Um job de publicação no `ci.yml`. (c) Consultar pela API se o CI do commit passou.
**Porquê.** O `workflow_run` não filtra por caminho, e o zizmor o aponta como gatilho perigoso. Dentro do CI, uma coleta que falha deixaria o CI vermelho. Com a consulta à API, o `push` e o CI correriam juntos. Com o portão dentro, a execução agendada também o confere.
**Trade-off.** Os passos do portão ficam em dois workflows; um teste confere que são os mesmos. Uma falha só da auditoria de dependências ou de workflows, que não vão ao ar, não impede a publicação.

### ADR-2 — A ponta é comparada pelo conteúdo que vai ao ar

**Decisão.** Antes de enviar, comparar com `git diff` as pastas do filtro entre o commit da execução e a ponta da `main`.
**Alternativas.** (a) Comparar o SHA.
**Porquê.** Um commit só de documentação muda o SHA e não dispara outra publicação. Com o SHA, ele impediria a anterior, e ninguém publicaria a mudança até a próxima execução agendada.
**Trade-off.** A lista de caminhos existe no filtro e no passo; um teste confere que são iguais.

### ADR-3 — O wrangler com lock próprio

**Decisão.** `hospedagem/package.json` com a versão exata, `package-lock.json` e `npm ci --ignore-scripts`, atualizados pelo Dependabot com 7 dias de espera, uma vez por mês.
**Alternativas.** (a) `npx` com versão fixa e a espera de 7 dias na árvore. (b) Falar com a API da Cloudflare em Python. (c) A Action oficial.
**Porquê.** No mesmo passo em que está a credencial, roda uma árvore de terceiros. O lock a fixa por hash, deixa a mudança visível num pull request e não executa script de instalação. A API de envio tem sessões e lotes, e seria código a manter. A Action instala o wrangler por conta própria.
**Trade-off.** Um lock e um ecossistema a mais, e alertas do Dependabot sobre a árvore do wrangler.

### ADR-4 — Comparação e conferência em Python

**Decisão.** Dois comandos do pacote, sobre a `rede.py`.
**Alternativas.** (a) Scripts em Node. (b) `curl` no workflow.
**Porquê.** O pacote já tem o abridor sem redirecionamento, a leitura com teto e prazo, a forma fechada dos endereços e um servidor de teste. Em `curl`, nada disso teria teste.
**Trade-off.** A `rede.py` deixa de falar com um endereço só. Cada saída tem o endereço fixo e a sua classe, e só uma leva o token.

### ADR-5 — A comparação usa o mapa do site no ar

**Decisão.** O estado anterior é o que o próprio site publica.
**Alternativas.** (a) Guardar um artefato da execução anterior. (b) Um número mínimo fixo de itens.
**Porquê.** O que importa é o endereço que alguém pode ter guardado, e o mapa é essa lista. Um artefato expira e depende da execução anterior. Um mínimo fixo envelhece, e não pega um idioma que some.
**Trade-off.** Se o site estiver fora do ar, a publicação não sai sozinha: alguém dispara à mão, sem a comparação.

### ADR-6 — O aviso é calculado no navegador

**Decisão.** A página traz o momento da coleta, e o preparo compara com o relógio de quem lê.
**Alternativas.** (a) Um segundo workflow que republica com o aviso. (b) Código no servidor.
**Porquê.** O aviso existe para quando a publicação parou: não pode depender dela. O servidor só devolve arquivos (decisão 1 dos requisitos).
**Trade-off.** Sem script ou com o relógio errado, o aviso pode faltar. A data dos dados continua escrita na página.

### ADR-7 — Conferir depois de enviar, sem desfazer

**Decisão.** Uma diferença no ar deixa a execução vermelha, e o envio fica.
**Alternativas.** (a) Voltar à versão anterior automaticamente. (b) Enviar a um endereço de pré-visualização e conferir antes.
**Porquê.** A versão anterior teria os mesmos cabeçalhos ou a mesma zona, e quase toda diferença vem deles. Uma pré-visualização seria outro endereço público, com outra configuração.
**Trade-off.** Por alguns minutos, uma página errada pode estar no ar; o conteúdo já passou pela conferência da geração.

### ADR-8 — O portão da medição só reprova o que é estável

**Decisão.** Acessibilidade, deslocamento, erros de console e boas práticas são erro; a nota de desempenho é aviso.
**Alternativas.** (a) Tudo como erro. (b) Tudo como aviso.
**Porquê.** A nota varia com a máquina da execução, e um vermelho frequente e sem motivo ensinaria a ignorar o vermelho que importa.
**Trade-off.** Uma queda só da nota precisa ser vista no relatório.

## Impacto no código existente

- **`moldura.Site`** ganha um campo obrigatório: todo teste que monta um muda.
- **`tests/paginas.py` e as conferências de site** passam a ver três arquivos novos.
- **`rede.py`**: a leitura do corpo sai do `Cliente` para uma função comum; o comportamento dele não muda.
- **`preparo.js`** muda a impressão dos estáticos: todos os endereços deles mudam uma vez.
- **`test_workflows.py`** passa a conferir `publicar.yml`; a regra de concorrência de pull request não o alcança.
- **Documentação:** README nos dois idiomas, `CLAUDE.md`, `CONTRIBUTING.md`, `docs/stack.md` e `docs/publicacao.md`.

## Estratégia de testes

- **Hospedagem:** os textos inteiros, com e sem medição; a política é a de `politica.py`; valor com quebra de linha ou longo demais é recusado, e o vizinho na forma passa; `Expires` muda com a coleta e só com ela.
- **Aviso:** no `node --test`, com `Date` injetado: 48 horas exatas (não), um milissegundo depois (sim), data ilegível, ausente e futura (não). Na moldura: em toda página, nos dois idiomas, com a data certa e a ligação. A cada "não", o controle é o mesmo preparo com o relógio adiantado.
- **Visitante:** com o servidor de teste: 200, 404 e 307 sem seguir, corpo acima do teto, conexão cortada, prazo; nenhum pedido leva `Authorization` (controle: o `Cliente`, no mesmo servidor, leva).
- **Comparação:** 5 somem (passa), 6 somem (falha), idioma que some, mapa vazio, 500, endereço fora da forma (ignorado, e ausente da saída).
- **Conferência:** cada linha da tabela com a resposta certa e com uma quebrada; corpo velho que muda na segunda tentativa; orçamento que acaba; domínio que só responde na terceira. O relógio e a espera são injetados.
- **Anotação:** com e sem pendência; um nome de produto com `::` não aparece na linha.
- **Workflow:** gatilhos, caminhos iguais no filtro e no passo, portão igual ao do CI, permissões só de leitura, um `secrets.` só no passo que envia, nenhuma expressão dentro de `run:`, versões fixas e domínio igual ao de `enderecos.py`.
- **Tela:** cada página com o aviso contra a seção "Desenho", a 390 e a 1280 px, nos dois temas, com zero diferença; axe nos dois temas; CLS abaixo de 0,1 com o aviso presente.
- **No ar:** o site, num navegador real, pelo último critério do RF-17.

Cada guarda é vista falhando: quebra-se a linha, roda-se o teste, desfaz-se.

## Desvios

1. **Altura da faixa (Desenho):** os 73 px a 1280 px são os do português. Em inglês, o texto cabe em uma linha, e a faixa tem 49 px, como no desenho. A 390 px, são 121 px nos dois idiomas.
2. **Ligação no meio do texto (RF-11):** `Interface` ganha `em_volta`, que dá o que um texto tem antes e depois do único campo dele. Um pedaço de texto não pode começar por espaço no arquivo, e o inglês tem palavras depois da ligação.
3. **Testes (RF-17):** a regra da folha é conferida em `test_estaticos.py`, e o que o preparo lê da marca dele, em `test_scripts.py`. O `data-nosnippet` é o único atributo de dados que nenhum script lê.
4. **Recusa de um cabeçalho (RF-06):** o limite de 2.000 caracteres é o da linha inteira, com o nome e o recuo, que é como a hospedagem conta. Além da quebra de linha, é recusado todo caractere que não seja ASCII visível ou espaço.
5. **Validade do `security.txt` (RF-14):** uma coleta a menos de 90 dias da última data que o Python representa derruba a geração com uma mensagem, em vez de um erro sem tratamento.
6. **Visita por HTTP (RF-07):** `visitar_sem_tls` devolve um tipo próprio, `VisitaSemTLS` (`status` e `destino`), e não uma `Visita` com o corpo vazio: quem a lê não confunde "não li" com "veio vazio".
7. **Visita que falha (RF-08):** conexão cortada, prazo, teto e certificado levantam `ErroDeVisita`, sem etapa e sem nova tentativa. A etapa e a insistência são da comparação e da conferência, que sabem se adianta repetir.
8. **Caminho (RF-08):** além da barra única no começo, o caminho tem forma fechada (letras, números, `.`, `_` e `-` entre barras simples). Consulta, âncora, barra dupla e qualquer outro caractere são recusados antes do pedido.
9. **Mapa que não serve (RF-05):** as recusas valem para os dois mapas, o do ar e o gerado, e há mais uma: o mapa que não termina em `</urlset>`. Uma conexão sem tamanho declarado pode acabar no meio, e um mapa cortado pareceria um site menor. O gerado é lido antes da rede.
10. **Insistência (RF-05):** a comparação pede o mapa uma vez só. Uma falha passageira para a publicação sem mudar nada no ar, e a coleta seguinte é no mesmo dia.
11. **Etapa (RF-05):** `erros.py` ganha só `COMPARACAO` nesta etapa; `NO_AR` chega com quem a usa, na etapa 5.
12. **Cabeçalho da versão anterior (RF-08):** o cabeçalho errado só reprova na hora quando o corpo já é o gerado. Com o corpo diferente, a resposta pode ser a da versão anterior, com os cabeçalhos dela: é pedida de novo, e só a última conta. O código errado reprova na hora em qualquer caso.
13. **Domínio que responde (RF-08):** um código a partir de 500 ainda é espera, porque vem da borda que não achou o site. Se o prazo acabar, a conferência falha sem nenhuma verificação.
14. **Visita que falha (RF-08):** conexão cortada, prazo e certificado são pedidos de novo no orçamento da propagação, como um corpo diferente.
15. **Cabeçalhos esperados (RF-08):** a conferência não lê variável de ambiente. Ela descobre se há medição pelo `_headers` da pasta, que tem de ser, inteiro, o que esta versão do projeto gera.
16. **Páginas por idioma (RF-08):** a inicial, a lista, o glossário, a falha mais recente, o RSS e a lista sem a barra são conferidos em cada idioma gerado. A falha mais recente é a primeira do mapa, que segue a ordem do modelo. O `http://` é conferido numa página de dentro, a lista: um redirecionamento de tudo para a inicial também reprova.
17. **Espera das dependências indiretas (RF-10):** `hospedagem/` ganha um `.npmrc`, com a espera de 7 dias, sem script de instalação e com versão exata. O lock fixa a árvore; sem o arquivo, quem o refaz resolveria as indiretas sem espera.
18. **Versão do `ws` (RF-10):** o `package.json` teve um `overrides`, porque a versão que o wrangler fixava tinha uma vulnerabilidade conhecida e reprovaria a revisão de dependências. O envio não usa o pacote. O `overrides` saiu com o wrangler 4.171.0, que já traz o `ws` 8.23.1.
19. **Ponta que mudou (RF-04):** a publicação que pula o envio também pula a medição, por uma saída do job: o endereço mediria outra versão.
20. **Job que publica (RF-10):** sem cache e sem o grupo de desenvolvimento. O passo instala só o Python, e nada que outra execução gravou entra na que tem a credencial.
21. **Limites da medição (RF-15):** além dos do ADR-8, são erro a nota de SEO e, por si sós, contraste, alvo de toque e imagem sem medida, que a nota de 95 deixaria passar; o peso é aviso. O `robots-txt` do Lighthouse fica de fora: ele o pede por script, e a política o barra. Sem isso, a nota de SEO cai a 0,92. O arquivo é conferido nos testes da geração.
22. **Erro do servidor (RF-08):** um código a partir de 500 é pedido de novo no orçamento da propagação, e não reprova na hora. Na primeira publicação, a borda respondeu 500 a uma parte dos pedidos por cerca de um minuto depois de a inicial já responder. Os demais códigos continuam reprovando na hora.
23. **Página que ainda não chegou (RF-08):** um 404 onde se esperava outro código é pedido de novo no orçamento da propagação, como o erro do servidor. Todo endereço conferido que não espera 404 está no site gerado, e uma página nova responde 404 até a versão nova chegar à borda que atendeu. Na primeira publicação com o inglês, uma falha em inglês respondeu 404 depois de a inicial em inglês já responder, e um minuto depois respondia 200. O 410 e os demais códigos continuam reprovando na hora.

## Notas de implementação

- **Etapa 1:** 38 sabotagens no Python, nos textos e na folha e 12 em `preparo.js`, todas vistas falhando. Os testes novos foram vistos falhando, por caso.
- **Desenho:** a faixa em 40 pares (as cinco páginas em português e quatro em inglês, 390 e 1280 px, dois temas, e o foco na ligação), sem diferença nela. Nos pares do glossário em português a 390 px, a única é a quebra de "Script injetado na página (XSS)", já registrada e aceita na spec 003. Um controle com três valores trocados na folha foi acusado. Sem o aviso, os pares da spec 003 continuam como estavam: 142 com o banner fechado e 16 com ele aberto.
- **Navegador:** 467 conferências sem erro, com o preparo de verdade e o momento da coleta trocado na resposta. Em dez páginas, de 320 a 1280 px e nos dois temas, a faixa aparece, o axe não acha nada, nada rola para o lado e o deslocamento fica abaixo de 0,1. Com 47 horas, data futura, ilegível ou ausente e sem script, ela não aparece nem na árvore de acessibilidade, e o rodapé continua com a data. Com o banner aberto em cinco telas, de 320 × 256 a 1280 × 900, a ligação da faixa e o fim da página não ficam cobertos. No alto contraste, texto, borda e sublinhado usam as cores do sistema.
- **Peso (RNF-05 da spec 003):** com medição e só em português, a página mais pesada continua a lista, com 105.517 bytes.
- **Etapa 2:** 44 sabotagens, todas vistas falhando; todo teste novo falhou em pelo menos uma. O `.assetsignore` só precisa da marca: no código do wrangler, o `_headers` e o próprio `.assetsignore` já ficam de fora, e a pasta `.well-known` não. Com medição, a maior linha do `_headers` tem 377 caracteres.
- **Etapa 3:** 78 sabotagens, todas vistas falhando; todo teste novo falhou em pelo menos uma. Uma passou na primeira rodada, a da ordem dos valores de um cabeçalho repetido, e o teste foi corrigido. O corpo de um 404 chega dentro de um `HTTPError`, que fecha a resposta ao ser descartado: ele é lido antes, na função que as três saídas usam. Um cabeçalho repetido vale por todos os valores dele, para uma segunda política não passar despercebida.
- **Etapa 4:** 66 sabotagens; 63 vistas falhando e 3 equivalentes, em que outra conferência já recusa o mesmo endereço (a barra a mais no fim, o espaço dentro do `<loc>` e a volta do endereço só pelo final). Todo teste novo falhou em pelo menos uma. O mapa é lido por expressão regular, sobre os bytes, e não por um leitor de XML: só interessa o `<loc>` em ASCII visível, e cada endereço é conferido pela volta, da CVE ao endereço inteiro.
- **Etapa 5:** 59 sabotagens, todas vistas falhando; todo teste novo falhou em pelo menos uma. A lista de verificações é montada inteira antes da rede: um arquivo que falta na pasta é dito na hora, sem esperar o domínio. A inicial é a primeira, e a espera pela versão nova acontece nela: toda página traz o momento da coleta, e o corpo muda a cada publicação. Os títulos das pendências passaram a ter uma lista só, que o relatório e a anotação usam. O endereço de um estático muda com o conteúdo, e por isso ele só é pedido depois das páginas.
- **Etapa 6:** 56 sabotagens no workflow, na hospedagem, nas medições e no Dependabot, todas vistas falhando; todo teste novo falhou em pelo menos uma. O `npm ci --ignore-scripts` deixa o `wrangler` usável: os binários do esbuild e do workerd vêm em pacotes próprios. Os três passos em bash foram rodados fora do workflow, o da ponta em dez repositórios descartáveis (cada caminho mudado, um arquivo apagado, um de fora da lista e um de nome parecido). O `wrangler dev`, com o site gerado, serviu os cabeçalhos, o 404 e o redirecionamento do design.
- **Medição na máquina:** Lighthouse 13.6.0 contra o `wrangler dev`, uma vez por página e aparelho: acessibilidade, boas práticas e SEO em 1, deslocamento 0 e desempenho de 0,99 a 1. No glossário, no celular, o traço do Chrome não foi gravado (`NO_NAVSTART`), e só as três primeiras notas foram lidas.
- **Primeira publicação (01/12/2026):** a execução do merge parou na comparação, sem site no ar, e nada foi enviado. A primeira, sem a comparação, enviou 118 arquivos; a conferência reprovou 4 das 24 verificações, todas com 500, e 76 segundos depois do envio não houve mais nenhum em 192 pedidos (desvio 22). A segunda, com a comparação, passou inteira: 100 páginas no mapa no ar, nenhuma a menos, e três verificações leram a versão anterior na primeira tentativa. Do começo ao fim, com a medição, levou cinco minutos e meio. O envio criou o domínio.
- **Erro do servidor:** 10 sabotagens, todas vistas falhando, e os testes novos falham na versão anterior.
- **Página que ainda não chegou:** duas sabotagens, vistas falhando. Com a regra anterior, só o erro do servidor pedido de novo, falham os 30 casos novos ou mudados; com todo código a partir de 400 pedido de novo, falham 63 casos do 410, do 499 e dos endereços que esperam 404.
- **Medição no ar:** Lighthouse 13.6.0 no runner, três vezes por página e aparelho: desempenho, acessibilidade, boas práticas e SEO em 1 nas 24, deslocamento 0, e a maior página com 116.836 bytes. O limite do peso, só de aviso, desceu de 512.000 para 204.800 bytes.
- **Navegador no ar:** as quatro páginas e a de erro, a 390 e a 1280 px e nos dois temas, sem violação da política, sem nada do axe, sem rolagem para o lado e sem nenhum pedido para fora nem cookie antes da resposta. A recusa grava só o `cookies-accepted`, no domínio-pai, e outro site do mesmo domínio o lê; nada sai para fora. Depois do aceite, saem só o `gtag.js` e a coleta, com anúncio negado, e a política não barra nenhum dos dois.
- **Publicação sem a comparação (02/12/2026):** com o erro do servidor pedido de novo, passou inteira, com as 24 verificações certas. Do começo ao fim, com a medição, levou cinco minutos. A segunda medição no ar repetiu a primeira: as quatro notas em 1 e deslocamento 0 nas 24 medições, e a maior página com 115 KiB.
- **Volta atrás pelo painel (02/12/2026):** a reversão para a versão anterior, como descreve `docs/publicacao.md`, chegou ao endereço real antes da primeira visita, que já trazia o momento da coleta anterior, com as páginas em 200. A promoção da versão nova de volta apareceu em menos de 10 segundos.
- **Execuções agendadas (03/12/2026):** o agendamento entrou na `main` em 01/12, às 21h03 UTC. Das três janelas seguintes, o agendador do GitHub não iniciou as duas de 02/12, a segunda durante um incidente do GitHub Actions (das 16h26 às 20h51 UTC), e iniciou a das 8h17 UTC de 03/12 às 10h20, com 2 horas e 3 minutos de atraso. Essa execução passou inteira: 202 páginas de falha no mapa no ar, nenhuma a menos, as 31 verificações certas e a medição nos dois aparelhos, em 7 minutos e 42 segundos do começo ao fim.

## Adendos

- **A data da coleta também no painel e no rodapé (03/12/2026, issue #53):** a linha do painel passou de "Dados de…", com a publicação do catálogo, para "Conferido em…", com o dia e o mês da coleta, e o rodapé ganhou "Última conferência" depois de "Versão dos dados". Com o catálogo alguns dias sem mudar, a página não dizia quando as fontes tinham sido consultadas. A faixa e as duas linhas novas usam a mesma data, a do dia em UTC, e por isso não se contradizem; a versão dos dados continua sendo a da publicação do catálogo, agora só no rodapé. A linha do painel vai sem o ano: com ele, mede 232 px, e a 360 px de largura só cabem 225 px ao lado do botão "Limpar", que desceria para baixo do título.

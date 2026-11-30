---
feature: Coleta dos dados públicos e classificação do que atinge quem programa
status: concluído
date: 2026-11-30
related: []
origin: conception
---

# 001 — Coleta e classificação — design

## Visão geral da abordagem

Um comando, `python -m falhaviva coletar --saida CAMINHO`, baixa o catálogo KEV, consulta o GHSA uma vez por CVE do período coberto, classifica cada item e grava um JSON. O fluxo é uma linha só, e só as duas pontas tocam o mundo de fora:

```text
rede.py ──► kev.py ──► ghsa.py ──► classificacao.py ──► modelo.py ──► arquivo
(bytes)     (itens)    (pacotes)   (com mapa.py)        (JSON)
```

`kev.py` e `ghsa.py` recebem bytes e devolvem dados conferidos; `classificacao.py` e `modelo.py` trabalham só com dados conferidos. A rede, o relógio, a espera e o disco entram por parâmetro em `coleta.py` (RNF-05).

## Layout de módulos

```text
falhaviva/
  __main__.py         comando: argumentos, GITHUB_TOKEN, relatório e código de saída
  campos.py           conferência de campo: tipo, tamanho e caractere de controle
  classificacao.py    motivos e tecnologias de um item; itens a conferir
  coleta.py           encadeia as etapas
  erros.py            ErroDeColeta, com a etapa e a mensagem
  ghsa.py             lê a resposta do GHSA
  identificador.py    ganha as formas de GHSA e CWE
  kev.py              lê o catálogo KEV
  mapa.py             regras de inclusão e de exclusão por fabricante e produto
  modelo.py           dataclasses do modelo, serialização e gravação
  rede.py             cliente HTTPS restrito à API do GitHub
  tecnologias.py      códigos das tecnologias e ecossistemas de cada uma
tests/
  conftest.py         barra conexões e esperas reais
  construtores.py     monta respostas mínimas do KEV e do GHSA
  test_*.py           um por módulo
```

## Modelo de dados

Dataclasses congeladas, com `slots`. O JSON usa os mesmos nomes:

| Objeto    | Campos                                                                                                                                                           |
| --------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Modelo`  | `formato: int` (1), `cobertura_desde: date`, `coletado_em: datetime` (UTC), `catalogo: Catalogo`, `itens: tuple[Item, ...]`                                      |
| `Catalogo`| `versao: str`, `publicado_em: datetime` (UTC)                                                                                                                    |
| `Item`    | `cve`, `entrada: date`, `fabricante`, `produto`, `nome`, `descricao`, `cwes`, `ransomware: bool`, `links`, `avisos`, `atinge: bool`, `motivos`, `tecnologias`, `pacotes` |
| `Pacote`  | `ecossistema`, `nome`, `faixas: tuple[Faixa, ...]`                                                                                                               |
| `Faixa`   | `versoes: str` (a expressão do GHSA), `corrigida: str \| None`                                                                                                   |

`atinge` é derivado: verdadeiro quando há motivo. `avisos` guarda os endereços `https://github.com/advisories/GHSA-…`. Uma CVE com mais de um aviso revisado tem os pacotes reunidos por ecossistema e nome, com as faixas repetidas removidas. `ransomware` é verdadeiro para `Known` e falso para `Unknown`; outro valor é falha.

Ordem fixa: itens por entrada decrescente e CVE crescente (ano e sequência como números); tecnologias na ordem da tabela do RF-07; motivos, `mapa` antes de `pacote`; pacotes por ecossistema e nome; faixas, links e CWEs na ordem da fonte. O arquivo sai em UTF-8, com `\n`, recuo de 2 e nova linha no fim.

## Componentes

### Conferência de campos

`campos.py` tem as funções que tiram um campo de um objeto JSON: existe, tem o tipo esperado, cabe no tamanho e não tem caractere das categorias Unicode Cc, Cf, Cs, Co, Zl e Zp (controle, direção de texto, substitutos, uso privado e separadores de linha). Ela recusa; nunca corta, limpa nem converte. No catálogo inteiro lido em 30/11/2026, nenhum item do período tem esses caracteres.

| Campo                             | Maior medido | Teto   |
| --------------------------------- | ------------ | ------ |
| `vendorProject`                   | 32           | 100    |
| `product`                         | 92           | 300    |
| `vulnerabilityName`               | 161          | 300    |
| `shortDescription`                | 821          | 4.000  |
| `notes`                           | 1.099        | 8.000  |
| CWEs por item                     | 5            | 50     |
| Nome do pacote (GHSA)             | 39           | 300    |
| Faixa de versões (GHSA)           | 27           | 200    |
| Versão corrigida (GHSA)           | —            | 100    |
| Faixas por aviso (GHSA)           | 84           | 2.000  |

### Leitura do KEV

`kev.py` lê o JSON, confere `count`, a lista não vazia e as CVEs sem repetição (RF-01), depois o identificador e a data de todos os itens e os demais campos só dos que estão no período (RF-02). O mapa é conferido contra o catálogo inteiro (RF-08), então o fabricante e o produto dos itens antigos são lidos também, com a mesma conferência de texto.

Os links saem das notas: trechos separados por espaço ou `;` que começam por `https://`, com endereço analisável e sem usuário, senha ou porta. Notas com texto antes do endereço são comuns e não impedem a leitura.

### Leitura do GHSA

`ghsa.py` lê a lista de avisos. Uma lista com 100 avisos, o tamanho da página, é falha, porque poderia haver outra página. Aviso que não é `reviewed`, que foi retirado ou cujo `cve_id` é outro não conta. Os campos usados dos que contam são conferidos (RF-04). `references`, `description`, `credits` e os demais não são lidos.

### Mapa e tecnologias

Uma regra é uma `NamedTuple` com o fabricante, o começo do nome do produto (vazio vale para todos) e a tecnologia, ou `None` na exclusão. A comparação ignora maiúsculas e trata qualquer espaço como um espaço comum, só para comparar; o texto do modelo é o da fonte. O catálogo tem, por exemplo, "Commerce and Magento" com um espaço especial.

Quando mais de uma regra casa, vence a de produto mais longo: `Apache` é Java, e `Apache: Airflow` é Python. O ecossistema leva à tecnologia pela tabela do RF-07; os 13 do GHSA são conhecidos, e um que apareça de fora vai para `outras` com aviso no relatório.

### Cliente HTTPS

`rede.py` monta um `OpenerDirector` só com o tratador de HTTPS e os de erro: sem redirecionamento, sem `http`, sem `file`. Todo pedido vai a `https://api.github.com`, com `GET` e os cabeçalhos `Authorization`, `Accept`, `X-GitHub-Api-Version: 2026-03-10` e `User-Agent: falhaviva`. A resposta é lida em blocos até o teto (10 MB para o KEV, de 1,9 MB medidos; 2 MB para o GHSA, de 24 KB medidos), com prazo total de 30 segundos.

O token entra na construção do cliente, conferido antes como texto ASCII imprimível sem espaço, porque o erro do `http.client` para um cabeçalho inválido repete o valor. Ele fica fora do `repr`, e as exceções da rede viram `ErroDeColeta` sem encadear a original.

| Resposta                                                  | O que faz                                             |
| --------------------------------------------------------- | ----------------------------------------------------- |
| 200                                                       | Lê o corpo                                            |
| Tempo esgotado, conexão interrompida, 5xx                 | Nova tentativa: 4 no total, esperas de 2, 4 e 8 s     |
| 429 ou 403 com `Retry-After` de até 60 s                  | Espera o que foi pedido e tenta de novo               |
| 429 sem `Retry-After` e com cota restante                 | Espera 60 s e tenta de novo                           |
| Cota zerada sem `Retry-After`, ou `Retry-After` maior     | Falha                                                 |
| 3xx, 401, 403 sem `Retry-After`, 404 e qualquer outra     | Falha na hora                                         |

### Comando e gravação

`__main__.py` lê o token, chama a coleta e grava num arquivo temporário da mesma pasta, trocado pelo destino com `os.replace`. A falha vai para a saída de erros, com a etapa, e o código é 1; argumento errado é 2. No relatório, cada linha com dado de fonte começa por `- `, para um valor não ser lido como comando pelo log do CI.

## Interfaces

| Fonte | Pedido                                                                                                                         |
| ----- | ------------------------------------------------------------------------------------------------------------------------------ |
| KEV   | `GET /repos/cisagov/kev-data/contents/known_exploited_vulnerabilities.json?ref=develop`, `Accept: application/vnd.github.raw+json` |
| GHSA  | `GET /advisories?cve_id=CVE-…&type=reviewed&per_page=100`, `Accept: application/vnd.github+json`                               |

A CVE só entra no endereço depois de passar por `eh_identificador_cve`.

## Mapa inicial

São 238 regras (124 de inclusão e 114 de exclusão), conferidas contra o catálogo de 27/11/2026: nenhuma fica sem uso, e nenhum dos 344 itens do período fica a conferir. "Fabricante: produto" vale só para os produtos que começam por esse texto.

| Tecnologia | Inclusão |
| ---------- | -------- |
| `php`      | Adobe: Commerce; Balbooa; Craft CMS; Drupal; Fuel CMS; iCagenda; Joomla!; Joomlack; JoomShaper; Laravel; Mirasvit; October CMS; ownCloud; PEAR; PHP; PHP Group; PHPUnit; Roundcube; ThinkPHP; Widget Factory; WordPress; Yiiframework; vBulletin |
| `java`     | Apache; Liferay; Oracle: ADF Faces; Oracle: Fusion Middleware; Oracle: Java; Oracle: WebLogic; OSGeo; Primetek; Red Hat: JBoss; TIBCO: JasperReports; VMware: Spring; VMware Tanzu; WSO2; XStream; XWiki; ZK Framework; dotCMS |
| `python`   | Apache: Airflow; Apache: Superset; BerriAI; Google: Brotli; GPUStack; IBM: Langflow; Kludex; Langflow; Marimo; MLflow; Project MONAI; Ray-Project |
| `js`       | JQuery; Meta: React; n8n; Npm package; Nx; Prettier; React Native Community; Strapi; TanStack; Vite |
| `dotnet`   | Ajax.NET Professional; DotNetNuke (DNN); Idunno; Kentico; Microsoft: .NET; Progress: ASP.NET AJAX; Progress: Telerik; Sitecore; Telerik |
| `ci`       | Aquasecurity; Atlassian; Docker; Git; Gitea; GitLab; Gogs; Grafana Labs; Jenkins; JetBrains; JFrog; Kestra; Perforce; reviewdog; SaltStack; Sonatype; tj-actions |
| `linux`    | Apache: HTTP Server; Artifex; Exim; FreeType; GNU; IETF: HTTP/2; ImageMagick; ISC; Linux; LiteSpeed; Microsoft: HTTP; Microsoft: Internet Information Services; OpenBSD; OpenSSL; Oracle: HTTP Server; ProFTPD; Red Hat; Samba; Sudo; Vates; WebPros; Webmin |
| `dados`    | Adminer; Apache: CouchDB; Elastic; Metabase; Microsoft: SQL Server; MinIO; MongoDB; phpMyAdmin; Redis |
| `outras`   | Adobe: ColdFusion; Erlang; Perl; Rails; Spreadsheet::ParseExcel |

**Exclusão:** Acronis; Adobe: Acrobat; Adobe: Flash Player; Adobe: Reader; Ahsay; Android; Apple; Arista; Array Networks; ASUS; Barracuda Networks; BeyondTrust; Broadcom: Brocade; Broadcom: VMware Aria; Broadcom: VMware ESX; Broadcom: VMware vCenter; Check Point; Cisco; Citrix; Collabora; ConnectWise; D-Link; Daemon; Danfoss; DD-WRT; Dell; Digiever; EG Secure Solutions; F5; Fortinet; Gladinet; Google: Chrome; Google: Chromium; Google: Dawn; Google: Pixel; Google: Skia; Hewlett Packard Enterprise (HPE); Hikvision; IBM: Aspera; Ivanti; Juniper; KNX Association; Lantronix; Microsoft: Active Directory; Microsoft: Configuration Manager; Microsoft: Defender; Microsoft: DirectX; Microsoft: Edge; Microsoft: Excel; Microsoft: Exchange Server; Microsoft: Internet Explorer; Microsoft: Internet Key Exchange; Microsoft: Microsoft; Microsoft: Office; Microsoft: SharePoint; Microsoft: Visual Basic for Applications; Microsoft: Win32k; Microsoft: Windows; Microsoft: Word; MikroTik; Mitel; Mozilla; N-able; NETGEAR; Notepad++; Omnissa; ONLYOFFICE; OpenPLC; Openwave Messaging Limited; Optimizely; Oracle: E-Business Suite; Oracle: PeopleSoft; Palo Alto Networks; PaperCut; Plex; Progress: Kemp LoadMaster; Progress: LoadMaster; Progress: MOVEit; Progress: WhatsUp Gold; PTC; QNAP; Qualcomm; Quest; RARLAB; Rockwell; Samsung; Sangoma; SAP; Siemens; Sierra Wireless; SignalWire; SimpleHelp; SmarterTools; SolarWinds; Soliton Systems K.K; SonicWall; Sophos; Splunk; Synacor; Synology; TeamT5; TP-Link; Trend Micro; TrueConf; Ubiquiti; UnrealIRCd; Vanderbilt University; Versa; VMware: ESX; VMware: vCenter; WatchGuard; Wing FTP Server; Zammad GmbH; Zyxel.

Resultado nos 344 itens: 100 atingem quem programa, em 37 semanas (34 com mapa e pacote, 66 só com mapa). Por tecnologia: `php` 23, `linux` 20, `python` 16, `ci` 16, `java` 10, `js` 8, `dotnet` 3, `dados` 3, `outras` 1. Os requisitos citam 97, do mapa candidato medido antes deste.

## ADRs

### ADR-1 — O KEV vem do espelho oficial, pela API do GitHub

**Decisão.** Baixar o catálogo do repositório `cisagov/kev-data` pela API de conteúdo, com o mesmo token.
**Alternativas.** (a) O JSON de cisa.gov. (b) O arquivo em raw.githubusercontent.com.
**Porquê.** Os bytes são idênticos aos de cisa.gov, e a coleta fala com um endereço só, autenticada. Há relato de cisa.gov recusar acesso automatizado com 403, e uma recusa derrubaria a coleta.
**Trade-off.** O espelho atrasa: de 52 minutos a 7 horas e 20 nas últimas 12 publicações. Para uma coleta diária, é aceitável.

### ADR-2 — Pedir só avisos revisados e conferir de novo

**Decisão.** Consultar com `type=reviewed` e, ainda assim, descartar na leitura o que não for revisado.
**Alternativas.** (a) Sem o parâmetro: a consulta por CVE trouxe também os 296 não revisados. (b) Confiar só no parâmetro.
**Porquê.** A resposta fica pequena, e a conferência não depende de um padrão da API.
**Trade-off.** A regra existe em dois lugares.

### ADR-3 — O mapa é um módulo Python

**Decisão.** Regras em `mapa.py`, tipadas.
**Alternativas.** (a) TOML. (b) JSON.
**Porquê.** O mypy confere a tecnologia de cada regra, sem leitor nem validador próprios, e o diff de uma regra é uma linha.
**Trade-off.** Quem contribui com uma regra edita Python.

### ADR-4 — A regra mais específica vence

**Decisão.** Entre as regras que casam, vale a de produto mais longo, seja de inclusão ou de exclusão.
**Alternativas.** (a) A ordem no arquivo. (b) Proibir regras sobrepostas.
**Porquê.** A ordem no arquivo é frágil numa lista alfabética, e proibir obrigaria a listar todos os produtos da Apache.
**Trade-off.** O resultado de um item depende de mais de uma linha. Uma regra repetida é falha de teste.

### ADR-5 — Os links da diretiva federal ficam de fora

**Decisão.** Não levar ao modelo os links das notas para `https://www.cisa.gov/news-events/directives/`. Ajusta o RF-09.
**Alternativas.** (a) Levar todos os links.
**Porquê.** As notas repetem links da BOD 26-04, regra para órgãos federais dos EUA, já fora do escopo.
**Trade-off.** Uma exceção por endereço a manter.

### ADR-6 — Biblioteca-padrão na rede, com tratadores escolhidos

**Decisão.** `urllib.request` com um `OpenerDirector` montado à mão.
**Alternativas.** (a) O `urlopen` padrão, que segue redirecionamento, proxy e `file:`. (b) `http.client` direto.
**Porquê.** O que não foi posto no objeto não existe, e o redirecionamento vira erro sem código a mais (RNF-01, RNF-02).
**Trade-off.** Uma conexão nova por consulta, perto de meio segundo cada.

### ADR-7 — O teto de CVEs é 900

**Decisão.** Falhar com mais de 900 CVEs no período. Ajusta o RNF-04, que dizia 1.000.
**Alternativas.** (a) 1.000, exatamente a cota.
**Porquê.** A cota de 1.000 por hora vale para o repositório inteiro, o catálogo gasta uma consulta e as novas tentativas gastam outras.
**Trade-off.** Com a média de 344 itens por ano, o teto chega por volta de julho de 2028.

### ADR-8 — Sem banco e sem cache

**Decisão.** Cada coleta parte do zero e gera o arquivo inteiro.
**Alternativas.** (a) Guardar o GHSA e consultar só o novo.
**Porquê.** Um aviso muda depois de publicado (revisão, versão corrigida), e três minutos por dia são baratos.
**Trade-off.** Gasta quase toda a cota de uma hora quando o período cresce.

## Impacto no código existente

- [README.md](../../README.md) e [README.en.md](../../README.en.md): o comando de coleta e o `GITHUB_TOKEN`.
- [CLAUDE.md](../../CLAUDE.md): comandos, arquitetura, variável de ambiente e armadilhas.
- [CONTRIBUTING.md](../../CONTRIBUTING.md): como propor uma regra do mapa.
- [docs/stack.md](../../docs/stack.md): `urllib` e as fontes.
- `.gitignore`: a pasta `dados/`, destino sugerido da saída.
- [specs/README.md](../README.md): a tabela de specs.

Nada é renomeado nem removido; `eh_identificador_cve` continua igual.

## Estratégia de testes

- **Rede:** o `conftest.py` troca o `socket.socket.connect`, o `socket.create_connection`, o `socket.getaddrinfo` e o `time.sleep` por funções que falham. O cliente é testado com um abridor falso, e a montagem do abridor real é conferida pelos tratadores que tem. Um teste abre conexão de propósito e vê a barreira agir.
- **Dados:** respostas mínimas montadas por `construtores.py`; nenhum catálogo real é versionado.
- **Recusas:** parametrizadas, com um campo trocado por vez a partir da mesma resposta válida, que é o controle positivo. Cada uma confere a mensagem, para a recusa ser a esperada.
- **Arquivo intacto:** falha injetada na coleta, na serialização e no `os.replace`; o arquivo anterior segue com os mesmos bytes e não sobra temporário.
- **Token:** um valor reconhecível passa por todos os caminhos de erro, e o teste procura esse valor na saída, nas mensagens, no encadeamento das exceções e no `repr`; o controle confere que ele chegou ao cabeçalho.
- **Mapa:** tecnologia existente, regra sem repetição, inclusão e exclusão sem contradição, precedência com regras de exemplo.
- **Sabotagem:** cada guarda é quebrada uma vez antes do commit, e o teste correspondente é visto falhando.

## Desvios

1. **Layout de módulos (RF-04, RF-09):** `Pacote` e `Faixa` nascem em `ghsa.py`, e os itens e o cabeçalho do catálogo em `kev.py` (`ItemKev`, `CatalogoKev`, `Produto`). Cada leitor devolve os próprios tipos, e `modelo.py` os reúne, sem importação circular.
2. **Layout de testes (RF-12):** `tests/` virou um pacote, com `__init__.py`, para os testes importarem `tests.construtores` do mesmo jeito no pytest e no mypy.
3. **Barreira (RF-12):** o `conftest.py` barra também o `socket.socket.connect_ex`, que não estava na lista e abre conexão.
4. **Conferência de campos (RF-02, RF-04):** um texto em branco conta como campo que falta. A exceção são as notas do KEV, que podem ser vazias.
5. **Links (RF-09):** os endereços das notas são únicos e têm host com ponto e só os caracteres da RFC 3986. O que não casa fica de fora, como o design já previa para o endereço que não é analisável.
6. **Ordem do mapa (RF-06):** a ordem alfabética de cada grupo ignora maiúsculas, e um teste a confere; `dotCMS` e `vBulletin` ficam entre os vizinhos da letra, e não no fim como na tabela.
7. **Ordem dos itens (RF-09):** o texto da CVE desempata duas sequências iguais a menos dos zeros à esquerda, que a forma aceita permite. Sem isso, a ordem delas seria a da fonte.
8. **Momentos no JSON (RF-09):** saem em UTC, com milissegundos e `Z` (`2026-11-27T18:03:12.573Z`), sempre da mesma largura; o resto da fração é cortado.
9. **Gravação (RF-10):** o arquivo temporário nasce com nome aleatório, e um nome que já existe é recusado em vez de sobrescrito. A pasta de destino precisa existir.
10. **Conexão que não se completa (RF-11):** toda falha de conexão é passageira (nome não resolvido, recusa, corte, TLS interrompido), e não só a interrupção e o tempo esgotado. A exceção é o certificado recusado, que falha na hora. Um corpo menor que o `Content-Length` conta como conexão interrompida.
11. **Prazo (RNF-02):** os 30 segundos são conferidos a cada bloco lido, e cada operação da conexão tem limite próprio de 10 segundos, porque a biblioteca-padrão não interrompe uma leitura pelo prazo total. Os cabeçalhos gastam o prazo, mas ele só é conferido quando o corpo começa.
12. **`Retry-After` e cota (RF-11):** só vale o `Retry-After` em segundos; uma data falha na hora, como a espera maior que o teto. Um 429 que não informa a cota espera 60 segundos, e a espera pedida vale mesmo com a cota zerada. Num 5xx, valem as esperas crescentes.
13. **Teste da rede (RF-12):** no lugar do abridor falso, só a conexão é trocada (`tests/servidor.py`). O abridor, os tratadores e o `http.client` são os de verdade, e o token é conferido no pedido que sairia da máquina.
14. **Etapa de preparo (RF-10):** o `ErroDeColeta` ganhou a etapa `preparo`, do token e do caminho de saída. A pasta de destino é conferida antes da primeira consulta, e a falta dela é código 1.
15. **Relatório (RF-08):** além do `- ` no começo, um `##[` num dado de fonte sai como `## [`. O runner do GitHub Actions lê `##[` como comando em qualquer ponto da linha; o modelo leva o texto da fonte, sem essa troca.
16. **Layout da coleta (RF-10):** `coleta.py` devolve o modelo e as pendências, e a gravação fica em `__main__.py`. O momento da coleta é o de antes da primeira consulta.

## Notas de implementação

- **Etapa 1:** 57 sabotagens (barreira, identificadores, campos e tecnologias), todas vistas falhando.
- **Etapa 2:** 105 sabotagens (catálogo, período, datas, CWEs, tetos, links e avisos). Quatro passaram na primeira rodada: três viraram casos de teste (fuso com segundos, nome de pacote em branco, faixa em branco) e uma é equivalente (`match` no lugar de `fullmatch` na data de entrada, porque o `date.fromisoformat` recusa qualquer sobra). A quinta falha da rodada era um erro de sintaxe na própria sabotagem, refeita e vista falhando.
- **Etapas 1 e 2, por teste:** um cruzamento mostrou oito testes novos que nenhuma dessas sabotagens derrubava; cada um ganhou a sua e foi visto falhando. São 80 testes novos, todos vistos falhando.
- **Dados reais, lidos fora da suíte em 30/11/2026:** 1.808 itens no catálogo, 344 no período e 34 CVEs com 89 pacotes, sem nenhuma recusa; a leitura do catálogo leva 0,14 s. Dos endereços das notas, fora os das diretivas, 854 entram e 2 ficam de fora (um `http` e um com aspas no fim).
- **Etapas 3 e 4:** 148 sabotagens (comparação, precedência e regras do mapa, classificação, pendências, montagem, serialização e gravação), todas vistas falhando; o cruzamento por teste não achou nenhum dos 98 testes novos que elas não derrubem.
- **Defeito achado antes do commit:** na primeira versão da gravação, a limpeza do temporário apagava um arquivo de outro com o mesmo nome. O teste que pede a recusa pegou, e a limpeza passou a valer só para o arquivo que a própria gravação criou.
- **Classificação dos dados reais, fora da suíte, em 30/11/2026:** as 238 regras dão as contagens da seção "Mapa inicial" (100 itens em 37 semanas, 34 com os dois motivos e 66 só com o mapa), sem item a conferir, regra sem uso nem ecossistema desconhecido. Classificar leva 0,18 s, levantar as pendências, 0,16 s, e o modelo tem 339 KB.
- **Etapas 5 e 6:** 150 sabotagens (abridor, pedido, julgamento da resposta, novas tentativas, teto, prazo, token, encadeamento, comando e relatório), todas vistas falhando. O cruzamento por teste mostrou dois que as 148 primeiras não derrubavam, o do token no tempo esgotado e o do token no certificado recusado; as duas últimas sabotagens são para eles. Os 166 testes novos foram vistos falhando.
- **Etapa 7, coleta real em 30/11/2026, pelo comando e fora da suíte:** código 0 em 147 segundos, com um token fine-grained sem nenhuma permissão. O modelo tem 339.246 bytes, com 344 itens; 100 atingem quem programa, em 37 semanas (34 com os dois motivos, 66 só com o mapa), e 34 CVEs trazem 89 pacotes. As contagens por tecnologia são as da seção "Mapa inicial", sem item a conferir, regra sem uso nem ecossistema desconhecido. O token não aparece no modelo nem no relatório, e `[project]` segue sem dependência.

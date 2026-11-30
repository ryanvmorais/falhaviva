---
feature: Explicações em português do que atinge quem programa
status: concluído
date: 2026-11-30
related:
  - 001-coleta-e-classificacao/requirements.md
origin: conception
---

# 002 — Explicações — design

## Visão geral da abordagem

Os textos ficam em dois arquivos TOML versionados: o glossário e os resumos. O comando `coletar` os lê e confere antes da primeira consulta. Depois da classificação, uma função sem rede liga cada item que atinge quem programa aos verbetes dele, ao resumo e à ação, e o modelo ganha esses campos:

```text
textos/*.toml ──► textos.py ─────────┐
                                     ▼
rede.py ──► kev.py ──► ghsa.py ──► classificacao.py ──► explicacao.py ──► modelo.py ──► arquivo
```

Nada é gerado na coleta: o que não tem texto sai sem texto, e o relatório o aponta.

## Layout de módulos

```text
falhaviva/
  textos/
    glossario.toml    os verbetes e os CWEs sem verbete
    resumos.toml      um resumo por CVE
  textos.py           lê e confere os dois arquivos
  explicacao.py       tipos, resumo, ação e marca de um item; pendências de texto
  coleta.py           recebe os textos e encadeia a explicação
  erros.py            ganha a etapa `textos`
  modelo.py           ganha os campos por item e o glossário
  __main__.py         carrega os textos no preparo; relatório com as pendências
tests/
  construtores.py     ganha os dois arquivos mínimos
  test_textos.py      leitura, recusas e os arquivos versionados
  test_explicacao.py  tipos, resumo, ação, marca e pendências
```

## Modelo de dados

### Nos arquivos de texto

`glossario.toml`:

```toml
sem_verbete = ["CWE-19", "CWE-669"]

[[verbete]]
codigo = "travessia-de-diretorio"
cwes = ["CWE-22", "CWE-23", "CWE-24", "CWE-35"]

[verbete.pt]
nome = "travessia de diretório"
o_que_e = "O programa monta um caminho de arquivo com um dado recebido e não confere se o resultado continua dentro da pasta prevista."
o_que_permite = "Ler ou gravar arquivos fora dessa pasta, como configurações e chaves; quando dá para gravar, pode chegar à execução de código."
como_evitar = "Resolva o caminho completo e recuse o que sair da pasta base. Sempre que der, use um identificador próprio em vez do nome recebido."
```

`resumos.toml`, com uma tabela por CVE:

```toml
[CVE-2026-123158]
descricao = "55c7635bcaff1f18"
pt = "No Linux, um retorno tratado de forma errada pode permitir acesso sem autenticação."

[CVE-2026-45321]
descricao = "33790297f99302cd"
maliciosa = true
pt = "Versões maliciosas dos pacotes do TanStack foram publicadas no npm para espalhar um programa que rouba credenciais."
```

| Campo       | O que é                                                                                                                                                                                   |
| ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `descricao` | Impressão da descrição de que o resumo partiu: os 16 primeiros dígitos hexadecimais do SHA-256 do texto em UTF-8, com cada sequência de espaços trocada por um espaço e sem os das pontas |
| `maliciosa` | Só `true`, e só quando a fonte diz que uma versão maliciosa foi publicada sem dar o CWE-506; ausente nos demais                                                                           |
| `pt`        | O resumo                                                                                                                                                                                  |

### No pacote

Dataclasses congeladas, com `slots`:

| Classe              | Campos                                                                                                  |
| ------------------- | ------------------------------------------------------------------------------------------------------- |
| `Verbete`           | `codigo`, `cwes: tuple[str, ...]`, `nome`, `o_que_e`, `o_que_permite`, `como_evitar`                    |
| `Resumo`            | `descricao` (a impressão), `maliciosa: bool`, `texto`                                                   |
| `Textos`            | `verbetes: tuple[Verbete, ...]`, `sem_verbete: frozenset[str]`, `resumos: Mapping[str, Resumo]` por CVE |
| `Explicacao`        | `tipos: tuple[str, ...]`, `resumo: str \| None`, `acao: Acao \| None`, `sem_suporte: bool`              |
| `PendenciasDeTexto` | `a_explicar` e `a_rever: tuple[ItemKev, ...]`, `cwes_sem_decisao` e `resumos_sem_item: tuple[str, ...]` |

`Acao` é um `StrEnum` com os quatro códigos do RF-05: `conter`, `atualizar`, `sem-correcao` e `aviso`.

### No JSON

Cada item ganha, depois de `pacotes`:

| Campo         | Item que atinge quem programa              | Os demais |
| ------------- | ------------------------------------------ | --------- |
| `tipos`       | códigos dos verbetes, o principal primeiro | `[]`      |
| `resumo`      | `{"pt": "…"}`, ou `{}` sem resumo          | `{}`      |
| `acao`        | um dos quatro códigos                      | `null`    |
| `sem_suporte` | `true` ou `false`                          | `false`   |

A raiz ganha, depois de `itens`, o `glossario`: só os verbetes usados, em ordem de código, cada um com `codigo`, `cwes` e `pt` (um objeto com `nome`, `o_que_e`, `o_que_permite` e `como_evitar`). A versão do formato continua 1.

## Componentes

### Leitura dos textos

Atende o RF-01, o RF-03 e o RF-08.

`textos.py` tem `ler_glossario` e `ler_resumos`, que recebem bytes, e `carregar_textos`, que lê os arquivos do pacote e junta os dois. A leitura usa o `tomllib`, que já recusa a tabela repetida, e o `Leitor` de `campos.py`, que já confere presença, tipo, tamanho e caracteres. Um arquivo que falta ou não é TOML em UTF-8 é falha da etapa `textos`.

Além do que o `Leitor` confere, a leitura recusa:

- chave que o projeto não conhece, porque aqui a fonte é o próprio repositório e uma chave estranha é erro de digitação;
- `<`, `>`, `://` ou `www.` em qualquer texto;
- espaço nas pontas, ou mais de um espaço seguido;
- CVE ou CWE fora da forma fechada, e impressão que não tem 16 dígitos hexadecimais minúsculos;
- código de verbete fora de `[a-z]+(-[a-z]+)*` ou repetido, e verbete sem CWE;
- CWE em dois verbetes, repetido, ou com verbete e na lista dos sem verbete;
- verbetes fora da ordem de código, CWEs fora da ordem numérica e resumos fora da ordem de CVE (ano e sequência como números);
- `maliciosa` com valor diferente de `true`.

| Texto                                     | Teto |
| ----------------------------------------- | ---- |
| `nome`                                    | 40   |
| `o_que_e`, `o_que_permite`, `como_evitar` | 300  |
| `pt` do resumo                            | 220  |

Doze resumos escritos como exemplo tiveram de 67 a 121 caracteres.

### Explicação de um item

Atende do RF-02 ao RF-05.

`explicar` recebe o item do KEV, os pacotes dele, se atinge quem programa e os textos. Um item que não atinge recebe a explicação vazia.

- **Tipos:** os CWEs na ordem da fonte, trocados pelo código do verbete; os sem verbete caem e os repetidos contam uma vez.
- **Resumo:** o do arquivo, quando a impressão da descrição coletada é igual à registrada.
- **Ação:** as condições do RF-05, na ordem. A marca `maliciosa` vale mesmo quando o resumo foi descartado: a mudança de uma frase não torna segura uma versão maliciosa.
- **`sem_suporte`:** a descrição, com os espaços normalizados, contém `could be end-of-life (EoL)`. Esse trecho é comum às quatro variações da frase nos 14 itens do período que a têm, sete deles entre os 100.

### Pendências e relatório

`levantar_pendencias_de_texto` devolve o que o RF-07 lista. O relatório ganha quatro blocos, depois dos da spec 001. As linhas de "a explicar" e "a rever" trazem a impressão a registrar, para quem escreve o texto não ter de calculá-la:

```text
A explicar, sem resumo: 1
- CVE-2026-120705: OSGeo: GeoServer (4d37979cbd1f05ba)
```

Todas passam por `_linha`.

## Interfaces

Nenhuma consulta nova. O comando e os argumentos são os mesmos.

## Glossário inicial

São 41 verbetes para 59 CWEs, e dois CWEs sem verbete: CWE-19, uma categoria, e CWE-669, uma classe genérica demais.

| Verbete                     | CWEs          | Verbete                        | CWEs           |
| --------------------------- | ------------- | ------------------------------ | -------------- |
| `alocacao-descontrolada`    | 1325          | `falta-de-autenticacao`        | 306            |
| `assinatura-nao-conferida`  | 347           | `inclusao-de-codigo`           | 98, 829        |
| `autenticacao-falha`        | 287, 290      | `inicializacao-ausente`        | 456, 824, 1419 |
| `autorizacao-incorreta`     | 639, 862, 863 | `injecao-de-codigo`            | 94, 95         |
| `canal-sem-protecao`        | 420           | `injecao-de-comando`           | 77, 78, 88     |
| `codigo-dinamico`           | 913           | `injecao-de-sql`               | 89             |
| `codigo-malicioso`          | 506           | `injecao-de-template`          | 1336           |
| `condicao-de-corrida`       | 362, 367      | `injecao-de-xml`               | 91             |
| `condicao-nao-verificada`   | 252, 394, 754 | `link-simbolico`               | 61             |
| `conflito-de-interpretacao` | 436           | `lista-de-bloqueio-incompleta` | 184            |
| `contrabando-de-requisicao` | 444           | `origem-nao-conferida`         | 346            |
| `controle-de-acesso-falho`  | 284           | `privilegio-excessivo`         | 266            |
| `csrf`                      | 352           | `reflexao-insegura`            | 470            |
| `dados-sem-cifra`           | 311, 312      | `ssrf`                         | 918            |
| `desserializacao-insegura`  | 502           | `tamanho-inconsistente`        | 130            |
| `entidade-externa-de-xml`   | 611           | `travessia-de-diretorio`       | 22, 23, 24, 35 |
| `entrada-nao-validada`      | 20, 1287      | `upload-perigoso`              | 434            |
| `erro-mal-tratado`          | 755           | `uso-apos-liberacao`           | 416            |
| `escrita-fora-dos-limites`  | 787           | `xss`                          | 79             |
| `estouro-de-inteiro`        | 190           |                                |                |
| `exposicao-de-dados`        | 200, 552      |                                |                |
| `falha-que-nao-bloqueia`    | 636           |                                |                |

Resultado esperado nos 100 itens de 30/11/2026: 91 com tipo, sete sem CWE e dois só com CWE sem verbete. Ação: `aviso` 65, `atualizar` 28, `conter` 4 e `sem-correcao` 3.

## ADRs

### ADR-1 — Os textos ficam em TOML

**Decisão.** Dois arquivos TOML, lidos com o `tomllib`.
**Alternativas.** (a) Módulos Python, como o mapa (spec 001, ADR-3). (b) JSON. (c) Um arquivo Markdown por CVE.
**Porquê.** São prosa, e não regras: em Python, cada frase seria quebrada em pedaços de 100 colunas, e corrigir uma palavra mudaria várias linhas do diff. O TOML aceita a frase numa linha e comentários, e quem contribui não edita código.
**Trade-off.** O mypy não confere os textos; a leitura confere, na coleta e na suíte.

### ADR-2 — O resumo guarda a impressão da descrição

**Decisão.** Guardar 16 dígitos do SHA-256 da descrição com os espaços normalizados.
**Alternativas.** (a) Guardar a descrição inteira. (b) Guardar a data da revisão. (c) Comparar sem normalizar.
**Porquê.** A impressão cabe numa linha e detecta qualquer mudança de conteúdo. As mudanças medidas em três meses foram todas de espaço no fim, e sem a normalização 11 das 223 descrições contariam como mudadas. Não é uma defesa contra adulteração: só aponta mudança.
**Trade-off.** O repositório não mostra o que mudou; quem revisa compara com a fonte.

### ADR-3 — O verbete agrupa CWEs e tem código próprio

**Decisão.** Código próprio e estável por verbete, com um ou mais CWEs.
**Alternativas.** (a) Um verbete por CWE. (b) Usar o CWE pai como código.
**Porquê.** Para quem programa, CWE-22, CWE-23, CWE-24 e CWE-35 são o mesmo erro, com a mesma prevenção. O CWE pai costuma ser abstrato demais para explicar.
**Trade-off.** O agrupamento é decisão do projeto, e mudar um código quebra quem o guardou, como nas tecnologias.

### ADR-4 — A ação é calculada, com uma só exceção escrita à mão

**Decisão.** A ação sai dos pacotes e dos CWEs; a única marca escrita é `maliciosa`.
**Alternativas.** (a) Escrever a ação de cada item. (b) Detectar versão maliciosa pelo texto da fonte ou por faixas de uma versão só.
**Porquê.** A versão corrigida muda depois de publicada, e a ação calculada acompanha. Para a versão maliciosa, "atualize" seria um conselho perigoso, e adivinhar pelo texto erraria: "malicious" aparece em seis descrições, e só quatro tratam disso.
**Trade-off.** Uma versão maliciosa sem CWE-506 sai como `atualizar` ou `aviso` até alguém a marcar. Nos 100 itens, é um caso em quatro.

### ADR-5 — Texto malformado derruba a coleta antes da rede

**Decisão.** Os textos são lidos e conferidos no preparo, na coleta e na suíte, pela mesma função.
**Alternativas.** (a) Conferir só na suíte. (b) Pular o texto malformado.
**Porquê.** Uma função só, sem chance de as duas conferências divergirem, e a falha aparece antes de gastar a cota. Pular esconderia o erro. O que falta é pendência (RNF-05); o que está errado é falha.
**Trade-off.** Um texto errado que passasse pelo portão pararia a publicação, e não só aquele texto.

### ADR-6 — O idioma é uma chave do texto

**Decisão.** No TOML e no JSON, o texto do projeto fica sob `pt`.
**Alternativas.** (a) Um arquivo e um modelo por idioma. (b) Sufixo no nome do campo.
**Porquê.** Outro idioma entra como outra chave, ao lado do texto que traduz, sem mudar o formato nem separar o que precisa mudar junto.
**Trade-off.** O leitor do JSON escolhe a chave em vez de ler o campo direto.

## Impacto no código existente

- `coleta.coletar` passa a receber os textos, e `Coleta` ganha as pendências de texto; `modelo.montar_modelo` passa a receber as explicações e o glossário. Os testes da spec 001 que chamam essas funções mudam junto, sem perder conferência.
- O JSON só ganha campos (RF-06).
- [CONTRIBUTING.md](../../CONTRIBUTING.md): a seção "Propondo um resumo ou um verbete" (RF-09).
- [CLAUDE.md](../../CLAUDE.md): arquitetura, mapa de leitura e armadilhas (a impressão, o código estável do verbete, a marca `maliciosa`).
- [docs/stack.md](../../docs/stack.md): `tomllib` e o CWE como referência.
- [README.md](../../README.md) e [README.en.md](../../README.en.md): o que o modelo passou a trazer.

## Estratégia de testes

- **Recusas do RF-08:** parametrizadas, um campo trocado por vez a partir do mesmo arquivo válido, que é o controle positivo; cada uma confere a mensagem.
- **Arquivos versionados:** lidos por `carregar_textos`, com a conferência prévia de que há verbetes e resumos. As contagens do período não entram na suíte, porque o modelo real não é versionado; são conferidas à mão e registradas nas notas.
- **RF-04:** a mesma descrição, a descrição com outros espaços (usa o resumo) e com uma palavra trocada (descarta e aponta). A impressão de um texto conhecido é comparada com um valor fixo no teste, para uma mudança no cálculo aparecer.
- **RF-05:** um item por ação e os vizinhos que conferem a precedência: CWE-506 com pacote corrigido, marca com pacote corrigido, marca com resumo descartado, faixa corrigida ao lado de faixa sem correção, nenhum pacote.
- **`sem_suporte`:** as quatro variações da frase, e o vizinho com outra frase da fonte (`Users should discontinue product utilization.`), que não marca.
- **Formato:** o teste da ordem fixa dos campos ganha os novos; outro confere que os da spec 001 continuam no mesmo lugar e com o mesmo valor. Duas gravações dão os mesmos bytes.
- **Falha antes da rede:** com um texto malformado, o comando termina com código 1, o arquivo anterior fica intacto e nenhum pedido sai; o controle é o mesmo comando com o texto válido, que faz os pedidos.
- **Relatório:** um `##[` no produto de um item "a explicar" sai desfeito.
- **Sabotagem:** cada guarda é quebrada uma vez antes do commit, e o teste correspondente é visto falhando, com o cruzamento dos testes que nenhuma sabotagem derrubou.

## Desvios

1. **Ordem dos resumos (RF-08):** no exemplo da seção "Nos arquivos de texto", as duas CVEs estão na ordem do texto. No arquivo, a CVE-2026-45321 vem antes da CVE-2026-123158, que é a ordem numérica que a leitura exige.
2. **Espaços (RF-08):** a recusa alcança também o espaço que não é o comum (como o sem quebra), que não se distingue na revisão.
3. **Resumo duplicado (RF-08):** a tabela repetida é recusada pelo `tomllib` antes de haver um registro a citar; a mensagem aponta o arquivo e a linha, e não repete a chave.
4. **Teto do código (ADR-3):** o código de um verbete tem no máximo 40 caracteres, o que o design não fixava.
5. **Layout (RF-08):** `ordem_da_cve` e `ordem_do_cwe` ficam em `identificador.py`, e `modelo.py` passa a usar a primeira, que já estava escrita lá.
6. **Resumo de exemplo (RNF-01):** o da CVE-2026-123158 dizia que a falha pode permitir acesso sem autenticação. A fonte fala em contornar a autenticação, e o resumo passa a dizer isso.

## Notas de implementação

- **Etapas 1 e 2:** 221 sabotagens (impressão, leitura do TOML, chaves, tetos, marcação, endereço, espaços, códigos, CWEs, ordens, arquivos, tipos, resumo, ação, suporte e pendências), todas vistas falhando. Duas passaram na primeira rodada e apertaram os testes: a ordem dos códigos sem contar o hífen e a impressão comparada só pelo primeiro dígito. O cruzamento por teste mostrou um que elas não derrubavam, o do item sem CWE, que ganhou a sua. Os 257 testes novos foram vistos falhando.
- **Dados reais, lidos fora da suíte em 30/11/2026, com os textos de exemplo:** as ações são as da seção "Glossário inicial" (`aviso` 65, `atualizar` 28, `conter` 4 e `sem-correcao` 3), sete itens têm a marca `sem_suporte`, e os dois resumos valem, com as impressões do design.
- **Etapa 3:** 119 sabotagens nos três módulos (campos do item, glossário, ordem, serialização, encadeamento, consulta a mais, preparo, pendência que derruba a coleta e cada bloco do relatório, com e sem o `_linha`), todas vistas falhando. No cruzamento por teste, os únicos que elas não derrubaram são da spec 001 e não mudaram.
- **Modelo de 30/11/2026 remontado fora da suíte, com os textos de exemplo:** sem os campos novos, o JSON é igual ao anterior, byte a byte. Com eles, o arquivo passa de 339.246 para 370.837 bytes, o glossário tem o único verbete versionado, usado por sete itens, e o relatório aponta 98 itens a explicar, nenhum a rever, 55 CWEs sem decisão e nenhum resumo sem item.
- **Etapa 4:** nenhum teste novo, porque as contagens do período não entram na suíte. O teste dos arquivos versionados, que até aqui lia um verbete só, foi visto falhando com oito sabotagens do glossário completo (CWE em dois verbetes, CWE com verbete e na lista dos sem verbete, ordem, código repetido, marcação, os dois tetos e campo ausente).
- **Texto próprio (RNF-02):** os verbetes foram comparados com as páginas de 26 dos 59 CWEs, as menos comuns, e os demais foram relidos sem elas. Os "o que é" de 20 verbetes foram reescritos, 19 por seguirem de perto a frase da lista e um, o da CWE-636, por deixar de fora o modo mais fraco.
- **Glossário contra o modelo de 30/11/2026, fora da suíte:** os 41 verbetes têm os códigos e os CWEs da seção "Glossário inicial", e os 41 são usados. Os 61 CWEs estão decididos, sem nenhum CWE a mais no glossário. Dos 100 itens, 91 têm tipo, sete não têm CWE e dois só têm CWE sem verbete; as ações continuam as do design. O nome mais longo tem 37 caracteres, e o texto mais longo, 206.
- **Etapa 5:** nenhum teste novo. O dos arquivos versionados, que até aqui lia dois resumos, foi visto falhando com onze sabotagens do arquivo completo (CVE repetida, fora de ordem e malformada, impressão, `maliciosa` com `false`, marcação, endereço, teto, espaços, chave desconhecida e texto ausente).
- **Fidelidade (RNF-01):** cada resumo foi relido contra a descrição do KEV, e uma segunda leitura dos 100 pares, feita à parte, corrigiu seis: um efeito que faltava, uma certeza a mais, o do desvio 6 e três frases ambíguas. A descrição da CVE-2026-54420 não diz o que a falha permite; o resumo usa também o aviso do fabricante.
- **Resumos contra o modelo de 30/11/2026, fora da suíte:** 100 itens com resumo (25, 30 e 45 por período), nenhum a explicar, a rever ou sem item, e as ações do design (`aviso` 65, `atualizar` 28, `conter` 4 e `sem-correcao` 3). A marca `maliciosa` coube só à CVE-2026-45321; os outros três itens de `conter` têm o CWE-506. Os resumos têm de 56 a 210 caracteres, e a metade, até 129.
- **Etapa 6, documentação:** nenhum teste novo. O comando do guia que calcula a impressão foi rodado com cinco descrições do catálogo, quatro delas com caracteres fora do ASCII, e deu as impressões registradas. A armadilha do `__init__.py` na pasta `textos/` foi provada: com o arquivo, `carregar_textos` deixa de ser importável.
- **Etapa 6, coleta real em 30/11/2026, pelo comando e fora da suíte:** código 0 em 142 segundos (147 na da spec 001), com um token fine-grained sem nenhuma permissão. O modelo tem 417.359 bytes, com os mesmos 344 itens e 100 que atingem quem programa; os campos da spec 001 têm o mesmo valor e a mesma ordem da coleta anterior, que leu o mesmo catálogo. Os 100 itens têm resumo, 91 têm tipo, sete não têm CWE e dois só têm CWE sem verbete; sete têm a marca `sem_suporte`, e o glossário traz os 41 verbetes. As ações são as do design (`aviso` 65, `atualizar` 28, `conter` 4 e `sem-correcao` 3), os 244 demais itens não têm explicação, e os quatro blocos de texto do relatório saíram vazios. O token não aparece no modelo nem no relatório, e `[project]` segue sem dependência.

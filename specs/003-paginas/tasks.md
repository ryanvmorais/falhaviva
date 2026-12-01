---
feature: Páginas do painel, com escolha de tecnologias, dois idiomas e medição só com consentimento
status: concluído
date: 2026-11-30
related:
  - 001-coleta-e-classificacao/requirements.md
  - 002-explicacoes/requirements.md
origin: conception
---

# 003 — Páginas — tarefas

O portão de cada etapa são estes comandos, nesta ordem, com o resultado anotado na própria tarefa. O último entra na etapa 8, com o primeiro teste de JavaScript:

```bash
uv run ruff check .
uv run black --check .
uv run mypy
uv run pytest --cov
node --test "tests/js/*.test.js"
```

Todo teste novo é visto falhando uma vez antes de a tarefa ser marcada: quebre a linha que ele protege, rode, desfaça. O que foi quebrado vai para as notas de implementação do `design.md`.

Cada etapa é um pull request. Até a etapa 7 não há comando: as páginas são funções testadas sozinhas, e nada do que existe muda de comportamento.

## Etapa 1 — Marcação e datas

- [x] `falhaviva/paginas/__init__.py` e `falhaviva/paginas/marcacao.py`: `Marcado`, `html` e `xml`, com o escape de todo valor, as listas de `Marcado` e a recusa de tipo e de posição. — RF-02, RNF-01, ADR-1
- [x] `tests/test_marcacao.py`: um valor hostil por contexto (texto, atributo, lista, XML) com o inofensivo como controle; valor sem aspas, em nome de marca e em nome de atributo recusados; `Marcado` que não escapa duas vezes. — RF-02, RF-21
- [x] `falhaviva/paginas/idiomas.py` e `falhaviva/paginas/calendario.py`: semana, semana de referência, meses e os textos por extenso nos dois idiomas, sem `locale`. — RF-03, RF-07, RF-11
- [x] `tests/test_calendario.py`: virada de mês e de ano, o dia 1º, domingo e segunda-feira, e a mais tardia das duas datas de referência, cada uma com a vizinha que dá outro resultado. — RF-03, RF-21
- [x] Portão de qualidade. Verde: 1156 testes, com 100% de linhas e ramos do pacote.

## Etapa 2 — Leitura do modelo

- [x] `falhaviva/textos.py` e `falhaviva/modelo.py`: `[verbete.en]` aceito e gravado quando existe, com as mesmas conferências do português. — RF-15
- [x] `tests/test_textos.py` e `tests/test_modelo.py`: as recusas do inglês com o controle positivo, e os mesmos bytes de antes sem ele. — RF-15, RF-21
- [x] `falhaviva/erros.py`: as etapas de `gerar`. — RF-01
- [x] `falhaviva/campos.py`, `falhaviva/kev.py` e `falhaviva/paginas/leitura.py`: `ler_modelo`, com a forma de cada campo, o formato, as repetições, os tipos sem verbete, a ação sem tecnologia e os endereços. — RF-02, ADR-8
- [x] `tests/construtores.py`, `tests/test_campos.py` e `tests/test_leitura.py`: o modelo mínimo, que é o controle, e uma recusa por campo, com a mensagem; o que `serializar` grava é o que `ler_modelo` devolve. — RF-02, RF-21
- [x] Conferência fora da suíte: o modelo de 30/11/2026 é lido inteiro, com os 888 endereços. Lido: 344 itens, 100 que atingem, 41 verbetes e os 888 endereços; regravado, dá os mesmos bytes. — RF-02
- [x] Portão de qualidade. Verde: 1619 testes, com 100% de linhas e ramos do pacote.

## Etapa 3 — Textos, frases e registro

- [x] `falhaviva/textos/interface.toml` e `falhaviva/paginas/interface.py`: os textos nos dois idiomas, a leitura com a paridade de chaves e de campos, o plural e os idiomas completos para um modelo. — RF-15, RNF-07, ADR-7
- [x] `tests/test_interface.py`: cada recusa com o controle, o arquivo versionado, chave não usada, e o idioma a que falta um verbete. — RF-15, RF-21
- [x] `falhaviva/paginas/enderecos.py`: o endereço do site, o de cada página por idioma e os de fora, com a CVE conferida antes. — RF-02, RF-15, RF-16
- [x] `falhaviva/paginas/frases.py`: nome, frase e forma curta da ação, passos de `conter`, aviso, faixas e comando de versão. — RF-07, RF-08, RF-09
- [x] `tests/test_frases.py` e `tests/test_enderecos.py`: cada caso da tabela de ações com o vizinho que dá outra frase, a faixa sem correção ao lado de uma corrigida, os nomes da regra do RF-07, e nomes hostis por ecossistema com o controle aceito. — RF-07, RF-08, RF-09, RF-21
- [x] `falhaviva/paginas/registro.py`: o traço de 26 semanas, a escala e o trecho antes da cobertura. — RF-04, RF-07
- [x] `tests/test_registro.py`: semana sem falha, a maior contagem, o mínimo da escala, e a cobertura que começa no meio, antes e depois da janela. — RF-04, RF-21
- [x] Conferência fora da suíte: nomes, frases e comandos dos 100 itens, lidos um a um. Lidos: os 100 nomes e frases, os 86 comandos, e as 27 páginas com trecho sem dados. — RF-07, RF-08, RF-09
- [x] Portão de qualidade. Verde: 2022 testes, com 100% de linhas e ramos do pacote.

## Etapa 4 — Estáticos e moldura

- [x] O desenho mostra o que a spec fixou depois dele: o menu, a frase da semana, o nome, os alvos, o verbete e os textos. — RF-03, RF-07, RF-10, RF-14
- [x] `falhaviva/paginas/estaticos/fontes/`: Archivo e Spline Sans Mono reduzidas, `OFL.txt` e `LEIAME.md` com a origem, o hash e o comando da redução; `.gitattributes`: `*.woff2` como binário. — RNF-02, RNF-06
- [x] `falhaviva/paginas/estaticos/estilo.css` e `icone.svg`: cores nos dois temas, leiaute, foco, alto contraste, movimento reduzido e uma regra por tecnologia. — RF-04, RNF-04, ADR-3
- [x] `falhaviva/paginas/politica.py`: a política, com e sem medição. — RNF-03
- [x] `falhaviva/paginas/moldura.py` e `falhaviva/paginas/estaticos.py`: cabeça com as marcas de busca e de idioma, cabeçalho, rodapé e banner, e a impressão dos estáticos. — RF-14, RF-16, RF-17, RF-18, RNF-02, ADR-6
- [x] `tests/test_moldura.py`, `tests/test_politica.py` e `tests/test_estaticos.py`: com e sem medição, com e sem o outro idioma, página de erro sem indexação, hash e licença das fontes, contraste das cores calculado, e as tecnologias do CSS iguais às de `tecnologias.py`. — RF-14, RF-16, RF-17, RF-21, RNF-04, RNF-06
- [x] Cabeçalho, rodapé e banner iguais ao desenho, a 390 e a 1280 px, nos dois temas, elemento por elemento e com os mesmos dados. Sem diferença em 34 pares. — RF-14, RF-18, RNF-04
- [x] Portão de qualidade. Verde: 2140 testes, com 100% de linhas e ramos do pacote.

## Etapa 5 — Inicial e falha

- [x] `falhaviva/textos/interface.toml` e `falhaviva/paginas/estaticos/estilo.css`: os textos, as cores e o leiaute das duas páginas. — RF-03, RF-07, RNF-04
- [x] `falhaviva/paginas/inicio.py`: contagem da semana, registro, três semanas e ligação para as anteriores, com os atributos que o script usa. — RF-03, RF-04, RF-06
- [x] `tests/test_inicio.py`: semana vazia, item sem resumo, `outras` com e sem item, nenhuma falha anterior, e nenhum controle visível sem script. — RF-03, RF-04, RF-06, RF-21
- [x] `falhaviva/paginas/falha.py`: as seções na ordem do RF-07, com os pacotes que abrem, os tipos, as fontes e as outras falhas do produto. — RF-07, RF-08, RF-09
- [x] `tests/paginas.py`: o site de exemplo e a leitura do HTML, compartilhados com os testes da moldura. — RF-21
- [x] `tests/test_falha.py`: cada ação, sem tipo e com vários, quatro e cinco pacotes, ransomware, sem suporte, sem resumo, primeira semana da cobertura, e cada um com o vizinho sem a marca. — RF-07, RF-08, RF-09, RF-21
- [x] Inicial e falha, em cada ação, iguais ao desenho, a 390 e a 1280 px, nos dois temas, elemento por elemento e com os mesmos dados. Sem diferença em 57 pares. — RF-03, RF-04, RF-07, RF-08
- [x] Portão de qualidade. Verde: 2287 testes, com 100% de linhas e ramos do pacote.

## Etapa 6 — Demais páginas

- [x] `falhaviva/textos/interface.toml`, `falhaviva/paginas/estaticos/estilo.css` e `falhaviva/paginas/dobra.py`: os textos, o leiaute das três páginas e o bloco que abre, da lista e do glossário. — RF-10, RF-11, RF-12, RNF-04
- [x] `falhaviva/paginas/lista.py`: um bloco por mês, as falhas, a tabela dos demais e a faixa da escolha. — RF-11
- [x] `falhaviva/paginas/glossario.py`: os verbetes na ordem, com todas as falhas de cada um. — RF-10
- [x] `falhaviva/paginas/erro.py`: uma por idioma. — RF-12
- [x] `falhaviva/paginas/feed.py`: RSS, mapa do site e `robots.txt`. — RF-13, RF-16
- [x] `tests/test_dobra.py`, `tests/test_lista.py`, `tests/test_glossario.py`, `tests/test_erro.py` e `tests/test_feed.py`: ordens, empates, mês só com itens que não atingem, o limite de 50 do RSS, XML lido por um leitor, e o mapa sem a página de erro. — RF-10, RF-11, RF-12, RF-13, RF-16, RF-21
- [x] Lista, glossário e erro iguais ao desenho, a 390 e a 1280 px, nos dois temas, elemento por elemento e com os mesmos dados. Sem diferença em 45 de 49 pares; nos outros 4, só a quebra de linha de um título, pela fonte reduzida. — RF-10, RF-11, RF-12
- [x] Portão de qualidade. Verde: 2419 testes, com 100% de linhas e ramos do pacote.

## Etapa 7 — Conferência e comando

- [x] `falhaviva/paginas/conferencia.py`: as regras do design, com o peso. — RF-16, RNF-02, RNF-03, RNF-05, ADR-4
- [x] `tests/test_conferencia.py`: cada regra com a página que a viola e a mesma sem a violação, e a contagem de páginas lidas. — RF-21, RNF-03, RNF-05
- [x] `falhaviva/paginas/gerador.py`: o encadeamento, os idiomas completos, a pasta marcada e a troca. — RF-01, RF-15, ADR-4, ADR-5
- [x] `falhaviva/__main__.py`: o comando `gerar`, a variável da medição e o relatório; `.gitignore`: `site/`. — RF-01, RF-15, RF-17
- [x] `tests/test_gerador.py` e `tests/test_comando.py`: o site de teste nos dois idiomas e o sem inglês, o escape de ponta a ponta, o determinismo com outro `PYTHONHASHSEED`, a pasta alheia intacta, a falha em cada passo da troca, e o identificador ausente, inválido e válido. — RF-01, RF-02, RF-15, RF-17, RF-21
- [x] Conferência fora da suíte: o site do modelo de 30/11/2026, com o número de páginas, o tempo e o peso anotados. 104 páginas, 1 segundo e 93.993 bytes na mais pesada. — RF-01, RNF-05
- [x] Portão de qualidade. Verde: 2674 testes, com 100% de linhas e ramos do pacote.

## Etapa 8 — Escolha

- [x] `falhaviva/paginas/estaticos/preparo.js` e `escolha.js`: leitura, limpeza e gravação da escolha, com o armazenamento injetado. — RF-04, RF-05, ADR-2, ADR-3
- [x] `falhaviva/paginas/estaticos/painel.js`: botões, contagens, estados vazios, "Limpar", a faixa da lista e o verbete que abre pela âncora. — RF-04, RF-05, RF-10, RF-11
- [x] `falhaviva/paginas/conferencia.py`: o módulo que um script importa tem de existir e entra no peso. — RNF-05
- [x] `tests/js/escolha.test.js`: código desconhecido, valor adulterado, nenhum código válido, armazenamento ausente e que lança erro, e o controle de cada um; `preparo.js` e `escolha.js` com a mesma resposta para as mesmas entradas. — RF-05, RF-21
- [x] `.githooks/pre-commit` e `.github/workflows/ci.yml`: `node --test`, com o `setup-node` por SHA, sem mudar o nome do job; `.github/workflows/codeql.yml`: `javascript-typescript`; `tests/test_workflows.py` acompanha, e confere que há arquivo para o padrão do `node --test`, que termina com sucesso quando não acha nenhum. — RF-21, ADR-2
- [x] Seletor marcado, lista filtrada e estados vazios iguais ao desenho, a 390 e a 1280 px, nos dois temas, elemento por elemento e com os mesmos dados. Sem diferença nos 46 pares da etapa. — RF-04, RF-05, RF-11
- [x] Portão de qualidade. Verde: 2720 testes, com 100% de linhas e ramos do pacote, e 76 no `node --test`.

## Etapa 9 — Consentimento

- [x] `falhaviva/paginas/estaticos/consentimento.js`: a escolha nos três lugares, o cookie, o Consent Mode e a remoção dos `_ga*`, com tudo injetado. — RF-18, RF-19, ADR-2
- [x] `falhaviva/paginas/estaticos/medicao.js`: banner, foco, "Gerenciar Cookies" e o `gtag.js` só depois do aceite. — RF-18, RF-19
- [x] `tests/js/consentimento.test.js`: negado por padrão, aceite que concede só um campo, recusa, revogação, cookie que não grava, armazenamento que lança erro, cookie que vence o armazenamento, e uma visualização por página. — RF-19, RF-21
- [x] Banner aberto igual ao desenho, a 390 e a 1280 px, nos dois temas, elemento por elemento e com os mesmos dados. Nos 16 pares da etapa, só a diferença já aceita. — RF-18
- [x] Portão de qualidade. Verde: 2736 testes, com 100% de linhas e ramos do pacote, e 140 no `node --test`.

## Etapa 10 — Documentação e navegador

- [x] `README.md` e `README.en.md`, juntos: como gerar o site e abri-lo. — RF-20
- [x] `CONTRIBUTING.md`: os textos da interface e a paridade. — RF-15, RF-20
- [x] `CLAUDE.md`: comando, arquitetura, mapa de leitura e armadilhas. — RF-20, ADR-1, ADR-3, ADR-5
- [x] `docs/stack.md`: t-strings, `node --test`, as fontes e a medição. — RF-20, ADR-1, ADR-2
- [x] Conferência em navegador real, anotada nas notas de implementação: axe de 320 a 1280 px nos dois temas, sem script, teclado, leitor de tela, alto contraste, deslocamento de leiaute com a escolha guardada e com o banner, e nenhum pedido para fora antes do aceite, com o aceite como controle. Três achados, corrigidos (desvios 60 a 62). — RF-06, RF-18, RF-19, RF-21, RNF-02, RNF-04, RNF-05
- [x] Nenhuma dependência em `[project]`. Continua vazia. — RNF-01
- [x] Rastreabilidade: todo RF, RNF e ADR citado existe, e o `status` é o mesmo nos três arquivos e no índice. — RF-20
- [x] Portão de qualidade. Verde: 2738 testes, com 100% de linhas e ramos do pacote, e 140 no `node --test`.

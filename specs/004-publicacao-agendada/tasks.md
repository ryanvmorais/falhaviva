---
feature: Publicação agendada, com cabeçalhos, conferência no ar e aviso de dado velho
status: concluído
date: 2026-12-01
related:
  - 001-coleta-e-classificacao/requirements.md
  - 003-paginas/requirements.md
origin: conception
---

# 004 — Publicação agendada — tarefas

O portão de cada etapa são estes comandos, nesta ordem, com o resultado anotado na própria tarefa:

```bash
uv run ruff check .
uv run black --check .
uv run mypy
uv run pytest --cov
node --test "tests/js/*.test.js"
```

Da etapa 6 em diante, também a auditoria dos workflows: `uvx --exclude-newer "7 days" zizmor .github/workflows`.

Todo teste novo é visto falhando uma vez antes de a tarefa ser marcada: quebre a linha que ele protege, rode, desfaça. O que foi quebrado vai para as notas de implementação do `design.md`.

Cada etapa é um pull request. Até a etapa 5 nada é publicado: são funções e comandos testados sozinhos.

## Etapa 1 — Aviso de dado velho

- [x] `falhaviva/textos/interface.toml` e `falhaviva/paginas/interface.py`: as chaves do aviso, nos dois idiomas. — RF-11
- [x] `falhaviva/paginas/moldura.py` e `falhaviva/paginas/gerador.py`: `Site.coletado_em`, a faixa entre o cabeçalho e o conteúdo, e `data-coleta` na marca do preparo. — RF-11, RNF-05, ADR-6
- [x] `falhaviva/paginas/estaticos/preparo.js` e `estilo.css`: a classe `parado` acima de 48 horas, e a faixa, escondida sem ela. — RF-11, RNF-06
- [x] `tests/js/escolha.test.js` ou um arquivo novo ao lado: o limite exato, um milissegundo depois, data ilegível, ausente e futura, cada recusa com o relógio adiantado como controle. — RF-11, RF-17
- [x] `tests/test_moldura.py`, `tests/test_interface.py` e `tests/test_gerador.py`: a faixa em toda página, inclusive a de erro, nos dois idiomas, com a data e a ligação certas. — RF-11, RF-17
- [x] A faixa igual à seção "Desenho" do design, elemento por elemento, nas cinco páginas, a 390 e a 1280 px, nos dois temas, com zero diferença. — RF-17
- [x] Conferência em navegador: axe nos dois temas, CLS abaixo de 0,1 com a faixa, sem script ela não aparece, e com o banner aberto nada fica coberto. — RF-11, RNF-06
- [x] Portão de qualidade: 2.752 testes do pytest e 151 do `node --test`, todos passando.

## Etapa 2 — Arquivos da hospedagem

- [x] `falhaviva/paginas/hospedagem.py` e `falhaviva/paginas/enderecos.py`: `_headers`, `.assetsignore` e `security.txt`, com a recusa de valor com quebra de linha ou longo demais. — RF-06, RF-07, RF-14
- [x] `falhaviva/paginas/gerador.py`: os três no mapa do site. — RF-06, RNF-05
- [x] `tests/test_hospedagem.py` e `tests/test_gerador.py`: os textos inteiros, com e sem medição, a política igual à de `politica.py`, a validade de 90 dias, as recusas com o controle, e os mesmos bytes em duas gerações. — RF-06, RF-14, RF-17, RNF-05
- [x] Portão de qualidade: 2.776 testes do pytest e 151 do `node --test`, todos passando.

## Etapa 3 — Visita ao site

- [x] `falhaviva/rede.py`: a leitura do corpo numa função comum, `Visita`, `Visitante` com o endereço fixo, e a visita sem TLS que só lê o status e o destino. — RF-08, RNF-01, ADR-4
- [x] `tests/test_rede.py` e `tests/servidor.py`: 200, 404 e 307 sem seguir, corpo acima do teto, conexão cortada, prazo, caminho fora da forma, e nenhum `Authorization`, com o `Cliente` como controle. — RF-08, RF-17
- [x] Portão de qualidade: 2.902 testes do pytest e 151 do `node --test`, todos passando.

## Etapa 4 — Comparação com o que está no ar

- [x] `falhaviva/erros.py` e `falhaviva/publicacao/comparacao.py`: os caminhos de falha dos dois mapas, com a forma fechada, e o limite de 5. — RF-05, ADR-5
- [x] `falhaviva/__main__.py`: o comando `comparar`, com o relatório. — RF-05
- [x] `tests/test_comparacao.py` e `tests/test_comando.py`: 5 e 6 páginas, um idioma que some, mapa vazio, ausente, com outro status e acima do teto, e um endereço hostil que não aparece na saída. — RF-05, RF-17
- [x] Portão de qualidade: 2.972 testes do pytest e 151 do `node --test`, todos passando.

## Etapa 5 — Conferência no ar e anotação

- [x] `falhaviva/publicacao/no_ar.py`: a espera do domínio, o orçamento da propagação e cada verificação da tabela do design. — RF-07, RF-08, ADR-7
- [x] `falhaviva/__main__.py`: o comando `conferir`, uma linha por verificação, e `coletar --anotar`. — RF-08, RF-12
- [x] `tests/test_no_ar.py`: cada verificação com a resposta certa e a quebrada, o corpo que muda na segunda tentativa, o orçamento que acaba e o domínio que só responde na terceira, com relógio e espera injetados. — RF-08, RF-17
- [x] `tests/test_comando.py`: a anotação com e sem pendência, e o nome com `::` que não aparece nela. — RF-12, RF-17
- [x] Portão de qualidade: 3.534 testes do pytest e 151 do `node --test`, todos passando.

## Etapa 6 — Workflow e hospedagem

- [x] `hospedagem/package.json`, `package-lock.json` e `wrangler.json`, e o npm mensal em `.github/dependabot.yml`. Conferir que o `npm ci --ignore-scripts` deixa o `wrangler` usável. — RF-07, RF-10, RNF-03, ADR-3
- [x] `.github/workflows/publicar.yml`: os jobs `portao`, `publicar` e `medir`, com os gatilhos, a concorrência, o ambiente e os passos do design. — RF-01, RF-02, RF-03, RF-04, RF-05, RF-09, RF-10, RNF-02, RNF-04, ADR-1, ADR-2
- [x] `.github/lighthouse/celular.json` e `computador.json`: as mesmas páginas nos dois, e os limites. — RF-15, ADR-8
- [x] `tests/test_workflows.py`: gatilhos, caminhos iguais no filtro e no passo, portão igual ao do CI, permissões, credencial só no passo que envia, nenhuma expressão em `run:`, versões fixas, domínio igual ao de `enderecos.py`, e as páginas e as asserções da medição. — RF-03, RF-10, RF-15, RF-17, RNF-02
- [x] `docs/publicacao.md`: gatilhos, o que cada passo confere, os nomes e as permissões que o ambiente precisa ter, como publicar um fork e como voltar atrás. — RF-10, RF-13, RF-16
- [x] Portão de qualidade: 3.568 testes do pytest e 151 do `node --test`, todos passando, e zizmor sem achado.

## Etapa 7 — Site no ar

- [x] Conferência no ar verde, com e sem a comparação, e anotada nas notas de implementação. — RF-05, RF-08
- [x] `falhaviva/publicacao/no_ar.py`: o erro do servidor é pedido de novo, visto na primeira publicação. — RF-08
- [x] `falhaviva/publicacao/no_ar.py`: o 404 onde se esperava outro código é pedido de novo, visto na primeira publicação com o inglês. — RF-08
- [x] Conferência em navegador real, anotada nas notas de implementação: nenhum erro da política, nenhum pedido para fora antes do aceite, e o cookie no domínio-pai. — RF-07, RF-17
- [x] O atraso das execuções agendadas e a primeira medição do Lighthouse, anotados, com os limites ajustados a ela. — RF-01, RF-15, RNF-04
- [x] Portão de qualidade e zizmor: 3.708 testes do pytest e 151 do `node --test`, todos passando; zizmor sem achado.

## Etapa 8 — Documentação e fechamento

- [x] `README.md` e `README.en.md`: o endereço do site e a frequência da coleta. — RF-16
- [x] `CLAUDE.md`, `CONTRIBUTING.md` e `docs/stack.md`: os comandos, os módulos, as armadilhas, o wrangler, a Cloudflare e o Lighthouse CI. — RF-16
- [x] Notas de implementação e desvios no `design.md`; `specs/README.md` e os três arquivos com o status final. — RF-16
- [x] Portão de qualidade e zizmor: 3.708 testes do pytest e 151 do `node --test`, todos passando; zizmor sem achado.

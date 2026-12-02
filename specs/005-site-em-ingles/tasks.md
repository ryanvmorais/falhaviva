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

# 005 — Site em inglês — tarefas

O portão de cada etapa são estes comandos, nesta ordem, com o resultado anotado na própria tarefa:

```bash
uv run ruff check .
uv run black --check .
uv run mypy
uv run pytest --cov
node --test "tests/js/*.test.js"
```

Nas etapas 3 e 4, também a auditoria dos workflows: `uvx --exclude-newer "7 days" zizmor .github/workflows`.

Todo teste novo é visto falhando uma vez antes de a tarefa ser marcada: quebre a linha que ele protege, rode, desfaça. O que foi quebrado vai para as notas de implementação do `design.md`.

A etapa 1 é um pull request só de teste, e não muda o site. As etapas 2 e 3 vão juntas no seguinte: o merge publica o inglês, e a recusa do verbete sem inglês e a medição das páginas novas precisam chegar com ele. A etapa 4 é um pull request de documentação, depois da primeira publicação com o inglês.

## Etapa 1 — A página em inglês sem português

- [x] `tests/test_gerador.py`: o site de teste nos dois idiomas, e nenhuma página em inglês com um texto em português do modelo de teste (verbetes, resumos e textos da interface com mais de 12 caracteres que diferem do inglês), fora da ligação marcada como português; o controle confere cada texto na página em português e que uma ligação saiu. — RF-03, RF-08
- [x] Portão de qualidade: 3.669 testes do pytest e 151 do `node --test`, todos passando.

## Etapa 2 — Os verbetes em inglês

- [x] `falhaviva/textos/glossario.toml`: o `[verbete.en]` dos verbetes de `alocacao-descontrolada` a `dados-sem-cifra` (14), revisados contra o português. — RF-01, RNF-02, ADR-2
- [x] `falhaviva/textos/glossario.toml`: de `desserializacao-insegura` a `injecao-de-comando` (14). — RF-01, RNF-02, ADR-2
- [x] `falhaviva/textos/glossario.toml`: de `injecao-de-sql` a `xss` (13), e o cabeçalho do arquivo diz que `pt` e `en` são obrigatórios. — RF-01, RNF-02, ADR-2
- [x] `tests/test_textos.py`: todo verbete do glossário real tem o inglês, com a lista dos códigos que faltam na falha, e a mesma conferência num glossário montado à mão, com um verbete sem inglês e outro com os dois idiomas. — RF-01, RF-02, RF-08, ADR-1
- [x] `dados/` e `site/`: uma coleta nova com os textos, e o site gerado dela: o relatório sem verbete que falta, uma página em `/en/` para cada uma do português, e o tamanho e o tempo da geração anotados. — RF-03, RNF-03
- [x] Site gerado, em navegador: as cinco páginas em inglês (inicial, lista, glossário, uma falha e a de erro) a 390 e a 1280 px, nos dois temas, com o banner aberto e fechado: sem rolagem horizontal nem texto cortado, e o axe sem violação. — RNF-01
- [x] Site gerado, `/en/glossary/`: os 41 verbetes lidos um a um, contra o português. — RF-01
- [x] Portão de qualidade: 3.673 testes do pytest e 151 do `node --test`, todos passando.

## Etapa 3 — Medição e documentação

- [x] `.github/lighthouse/celular.json` e `computador.json`: as quatro páginas em inglês depois das quatro em português. — RF-06, ADR-3
- [x] `tests/test_workflows.py`: cada página medida em português tem a equivalente em inglês, nos dois arquivos. — RF-06, RF-08
- [x] `CONTRIBUTING.md`: o `[verbete.en]` obrigatório, com as mesmas regras e limites, e a recusa do portão. — RF-07
- [x] `CLAUDE.md`: o item "Todo verbete tem o inglês" em "Não regredir". — RF-07, ADR-1
- [x] Portão de qualidade e zizmor: 3.673 testes do pytest e 151 do `node --test`, todos passando; zizmor sem achado.

## Etapa 4 — Inglês no ar e fechamento

- [x] `.github/workflows/publicar.yml`, na primeira publicação com o inglês: a comparação sem perda, a conferência no ar verde nos dois idiomas e a medição das oito páginas dentro dos limites, anotadas nas notas de implementação. — RF-04, RF-05, RF-06
- [x] Notas de implementação e desvios no `design.md`; `specs/README.md` e os três arquivos com o status final. — RF-07
- [x] Portão de qualidade e zizmor: 3.702 testes do pytest e 151 do `node --test`, todos passando; zizmor sem achado.

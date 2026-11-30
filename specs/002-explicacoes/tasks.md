---
feature: Explicações em português do que atinge quem programa
status: concluído
date: 2026-11-30
related:
  - 001-coleta-e-classificacao/requirements.md
origin: conception
---

# 002 — Explicações — tarefas

O portão de cada etapa são quatro comandos, nesta ordem, com o resultado anotado na própria tarefa:

```bash
uv run ruff check .
uv run black --check .
uv run mypy
uv run pytest --cov
```

Todo teste novo é visto falhando uma vez antes de a tarefa ser marcada: quebre a linha que ele protege, rode, desfaça. O que foi quebrado vai para as notas de implementação do `design.md`.

Os textos entram depois do código, para cada um já nascer sob a conferência. Até lá, os dois arquivos trazem só os exemplos do design.

## Etapa 1 — Leitura dos textos

- [x] `falhaviva/erros.py`: a etapa `textos`. — ADR-5
- [x] `falhaviva/textos/glossario.toml` e `falhaviva/textos/resumos.toml`: os exemplos do design, com um comentário que aponta o guia de contribuição. — RF-01, RF-03, ADR-1, ADR-6
- [x] `falhaviva/textos.py`: `Verbete`, `Resumo` e `Textos`; `ler_glossario`, com os códigos, os CWEs, a lista dos sem verbete e as ordens. — RF-01, RF-08, RNF-04, ADR-3
- [x] `falhaviva/textos.py`: `ler_resumos`, com a CVE, a impressão, a marca `maliciosa` e a ordem; a impressão de uma descrição. — RF-03, RF-04, RF-08, ADR-2
- [x] `falhaviva/textos.py`: a conferência comum dos textos (tetos, marcação, endereço, espaços e chave desconhecida) e `carregar_textos`. — RF-08, ADR-5
- [x] `tests/construtores.py` e `tests/test_textos.py`: cada recusa com a mensagem esperada e o controle positivo, os limites de cada teto, a impressão de um texto conhecido e os arquivos versionados, com a conferência de que não estão vazios. — RF-08, RF-10
- [x] Portão de qualidade. — 824 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 2 — Explicação

- [x] `falhaviva/explicacao.py`: `Acao`, `Explicacao` e os tipos de um item, na ordem da fonte e sem repetição. — RF-02
- [x] `falhaviva/explicacao.py`: o resumo, usado só com a impressão igual. — RF-03, RF-04, ADR-2
- [x] `falhaviva/explicacao.py`: a ação, na ordem das condições, e a marca `sem_suporte`. — RF-05, ADR-4
- [x] `falhaviva/explicacao.py`: `PendenciasDeTexto` e o que o relatório aponta. — RF-07, RNF-05
- [x] `tests/test_explicacao.py`: uma ação por condição e os vizinhos da precedência, a marca `maliciosa` com o resumo descartado, as quatro variações da frase de suporte e a vizinha que não marca, os espaços que não descartam e a palavra que descarta, cada pendência com o item que não a causa, e o item que não atinge sem explicação. — RF-02, RF-03, RF-04, RF-05, RF-07, RF-10
- [x] Portão de qualidade. — 887 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 3 — Modelo e comando

- [x] `falhaviva/modelo.py`: os quatro campos por item e o glossário dos verbetes usados, com a versão do formato em 1. — RF-06, ADR-6
- [x] `tests/test_modelo.py`: a ordem fixa com os campos novos, os da spec 001 no mesmo lugar e com o mesmo valor, só os verbetes usados, e os bytes iguais em duas gravações. — RF-06, RF-10
- [x] `falhaviva/coleta.py`: recebe os textos e devolve as pendências de texto, sem consulta nova. — RF-07, RNF-03
- [x] `falhaviva/__main__.py`: carrega os textos no preparo e mostra os quatro blocos no relatório, com a impressão a registrar. — RF-07, ADR-5
- [x] `tests/test_coleta.py` e `tests/test_comando.py`: o mesmo número de consultas, a coleta bem-sucedida com cada pendência, o texto malformado que falha sem nenhum pedido e com o arquivo anterior intacto (e o controle, que faz os pedidos), e o `##[` desfeito. — RF-07, RF-10, RNF-03, RNF-05, ADR-5
- [x] Portão de qualidade. — 909 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 4 — Glossário

- [x] `falhaviva/textos/glossario.toml`: os 41 verbetes da seção "Glossário inicial" do design, escritos sem copiar nem traduzir a lista CWE, e os dois CWEs sem verbete. — RF-01, RNF-01, RNF-02, ADR-3
- [x] Conferência fora da suíte, contra o modelo de 30/11/2026: os 61 CWEs decididos e 91 itens com tipo. — RF-01, RF-02
- [x] Portão de qualidade. — 909 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 5 — Resumos

Cada resumo parte da descrição do KEV e é relido contra ela: sem condição a mais, sem certeza a mais e sem passo de ataque.

- [x] `falhaviva/textos/resumos.toml`: os 25 itens de outubro e novembro de 2026. — RF-03, RNF-01
- [x] `falhaviva/textos/resumos.toml`: os 30 itens de agosto e setembro de 2026. — RF-03, RNF-01
- [x] `falhaviva/textos/resumos.toml`: os 45 itens de dezembro de 2025 a julho de 2026, com a marca `maliciosa` onde couber. — RF-03, RF-05, RNF-01
- [x] Conferência fora da suíte, contra o modelo de 30/11/2026: 100 itens com resumo, nenhum a rever, e as ações nas contagens do design. — RF-03, RF-04, RF-05
- [x] Portão de qualidade. — 909 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 6 — Documentação e conferência

- [x] `CONTRIBUTING.md`: a seção "Propondo um resumo ou um verbete". — RF-09, RNF-01, RNF-02
- [x] `README.md` e `README.en.md`, juntos: o que o modelo passou a trazer. — RF-06
- [x] `CLAUDE.md`: arquitetura, mapa de leitura e armadilhas. — ADR-2, ADR-3, ADR-4
- [x] `docs/stack.md`: `tomllib` e o CWE como referência. — ADR-1, RNF-02
- [x] Coleta real, uma vez, fora da suíte: pendências, contagens, tempo e tamanho do arquivo anotados nas notas de implementação, e nenhuma dependência em `[project]`. — RF-06, RF-07, RNF-03, RNF-04
- [x] Rastreabilidade conferida e `status: concluído` nos três arquivos e em `specs/README.md`. — RF-10
- [x] Portão de qualidade. — 909 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

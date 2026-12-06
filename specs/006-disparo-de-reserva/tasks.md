---
feature: Disparo de reserva da publicação, de fora do agendador do GitHub
status: concluído
date: 2026-12-03
related:
  - 004-publicacao-agendada/requirements.md
origin: concepção
---

# 006 — Disparo de reserva — tarefas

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

As etapas 1 e 2 vão num pull request só: código e teste, sem nada do disparo no ar, porque o workflow ainda não o envia. O merge dele dispara uma publicação comum, porque a pasta `hospedagem/` está no filtro. A etapa 3 é o pull request seguinte, e o merge dele põe o disparo no ar. A etapa 4 fecha a spec com o que foi visto no ar.

## Etapa 1 — A decisão

- [x] `design.md`, notas de implementação: a versão da API do GitHub a fixar no cabeçalho e a ordem da lista de execuções, lidas na documentação oficial antes de escrever os pedidos. — ADR-3, ADR-4
- [x] `hospedagem/reserva/decisao.js`: as constantes (os dois limites de tempo, os dois tetos, o prazo e os três endereços), a `Falha` com os motivos fixos e sem exceção encadeada, e nenhum `import`. — RF-05, RNF-01, RNF-03
- [x] `hospedagem/reserva/decisao.js`: a leitura da página: sem redirecionamento, com prazo, só o código 200, em blocos até o primeiro `</head>` ou o teto, a marca uma vez só, na forma e com data que existe. — RF-01, RF-04, RNF-04, ADR-2
- [x] `hospedagem/reserva/decisao.js`: `conferir`: a idade, o "em dia" sem falar com o GitHub, a falta do token, a execução mais recente (só `status` e `created_at`, na forma), a dispensa e o pedido com o corpo fixo. — RF-02, RF-03, RF-04, RF-05, ADR-3, ADR-4
- [x] `hospedagem/reserva/decisao.js`: a linha de cada resultado, com o momento já conferido, as idades em horas e minutos e o código da resposta. — RF-07
- [x] `tests/js/reserva.test.js`: a decisão, com relógio e rede falsos: 13 horas exatas e um milissegundo depois; execução na fila, em andamento, terminada há 2 h 59 min 59,999 s e há 3 horas exatas; lista vazia; no máximo três pedidos por conferência. — RF-02, RF-03, RF-11, RNF-02
- [x] `tests/js/reserva.test.js`: o pedido, byte a byte (método, endereço, corpo e cabeçalhos), e o token só nos pedidos ao GitHub, com o pedido da página como controle. — RF-02, RF-05, RF-11, RNF-03
- [x] `tests/js/reserva.test.js`: as recusas da página (503, 301 sem segundo pedido, teto, prazo, marca ausente, duas marcas, forma errada, 31 de fevereiro e momento futuro) e a marca depois do `</head>`, ignorada; cada uma com o mesmo caso na forma aceita. — RF-04, RF-11, RNF-04, ADR-2
- [x] `tests/js/reserva.test.js`: as recusas do GitHub (sem token; 401, 403 e 404 na lista e no pedido; JSON quebrado; `status` que não é texto; `created_at` fora da forma), e nenhuma mensagem nem linha com o token, com um trecho de corpo ou com um cabeçalho da resposta; o código aparece. — RF-04, RF-05, RF-07, RF-11
- [x] `tests/test_reserva.py`: os dois padrões de `decisao.js`, lidos do arquivo, aplicados à página inicial gerada pelo pacote, nos dois idiomas, e a uma página com uma descrição de fonte que repete a marca. — RF-11, ADR-2
- [x] `tests/test_reserva.py`: o endereço do site é o de `enderecos.SITE`, o repositório é o da condição dos jobs do `publicar.yml`, e o arquivo do workflow existe. — RF-09, RF-11, RNF-03
- [x] Portão de qualidade. — 3722 passed, cobertura de 100%; 218 no `node --test`; ruff, black e mypy verdes.

## Etapa 2 — O Worker

- [x] `hospedagem/reserva/reserva.js`: só o tratador `scheduled`: chama `conferir` com `Date.now`, o `fetch` da plataforma e `env.TOKEN_DO_DISPARO`, escreve a linha, lança de novo a `Falha` e troca qualquer outra exceção por "erro inesperado". — RF-05, RF-06, RF-07
- [x] `hospedagem/reserva/wrangler.json`: o nome, a entrada, a data de compatibilidade do site, o relógio `47 * * * *`, o registro ligado, `workers_dev` e `preview_urls` desligados, e nenhuma rota, arquivo, variável nem ligação. — RF-01, RF-06, RNF-05, ADR-1
- [x] `tests/js/reserva.test.js`: a entrada, com `fetch` e `console` trocados: a linha de cada resultado, a `Falha` lançada de novo, e a exceção qualquer que vira "erro inesperado" sem a mensagem original. — RF-05, RF-07, RF-11
- [x] `tests/test_reserva.py`: a configuração do disparo igual à esperada, campo a campo, com a data de compatibilidade do site; `TOKEN_DO_DISPARO` em nenhum workflow, e em `reserva.js` como controle; `reserva.js` sem tratador `fetch`. — RF-05, RF-06, RF-11, RNF-05 — o tratador ficou no `node --test` (desvio 7).
- [x] `hospedagem/`, na máquina: `npm ci --ignore-scripts` e `npx wrangler deploy --dry-run --config reserva/wrangler.json` empacotam os dois arquivos sem credencial; o tamanho do pacote vai para as notas de implementação. — RF-08, RNF-01, ADR-6
- [x] Ensaio com a rede de verdade, uma vez, na máquina: `conferir` com o relógio 14 horas adiantado e um token criado conforme o RF-05 pede a publicação, o GitHub a aceita e a execução aparece pelo gatilho manual; repetida em seguida, é dispensada. Anotado nas notas de implementação. — RF-02, RF-03, RF-05, ADR-4
- [x] Portão de qualidade. — 3725 passed, cobertura de 100%; 226 no `node --test`; ruff, black e mypy verdes.

## Etapa 3 — O envio e a documentação

- [x] `.github/workflows/publicar.yml`: o passo "Envia o disparo de reserva", o último do job `publicar`, com a condição da ponta e a credencial só nele e no envio do site; o cabeçalho do arquivo cita o disparo. — RF-08, RNF-06, ADR-5
- [x] `tests/test_workflows.py`: o passo novo, linha a linha, e a ordem; `secrets.` só nos dois passos que enviam; a lista de citações de token com a segunda linha da credencial; os gatilhos, as permissões e a trava como estavam. — RF-08, RF-11, RNF-06
- [x] `docs/publicacao.md`: o disparo de reserva entre os gatilhos (quando age e o que lê), o segredo `TOKEN_DO_DISPARO` com o alcance e a validade do token, o que acontece quando ele vence, a simulação do envio do disparo e as linhas do fork. — RF-09, RF-10
- [x] `docs/referencia/arquitetura.md`, `docs/stack.md` e `CLAUDE.md`: a pasta `hospedagem/reserva/`, o gatilho de relógio da hospedagem, e os itens de "Não regredir" (a leitura só do `<head>`, o token fora dos workflows e o pedido sem `inputs`). — RF-10
- [x] `README.md` e `README.en.md`: a frase do status cita o disparo de reserva, nos dois idiomas. — RF-10
- [x] Portão de qualidade e zizmor. — 3725 passed, cobertura de 100%; 226 no `node --test`; ruff, black, mypy e zizmor verdes.

## Etapa 4 — No ar e fechamento

- [x] `.github/workflows/publicar.yml`, na primeira publicação com o passo: o envio do disparo verde, o Worker sem endereço nenhum, o relógio registrado, e uma conferência com a linha "em dia" e o tempo de processamento dentro do limite do plano; anotados nas notas de implementação. — RF-06, RF-07, RF-08, RNF-02
- [x] No ar, depois de um segundo envio: o segredo continua gravado. — RF-08
- [x] No ar: a primeira conferência que encontra a coleta com mais de 13 horas pede a publicação, e a seguinte não repete o pedido; anotadas com a janela que o agendador perdeu. — RF-02, RF-03, RF-07 — conferido pelo ensaio da etapa 2 (desvio 8).
- [x] Notas de implementação e desvios no `design.md`; `specs/README.md` e os três arquivos com o status final. — RF-10
- [x] Portão de qualidade e zizmor. — 3769 passed, cobertura de 100%; 234 no `node --test`; ruff, black, mypy e zizmor verdes.

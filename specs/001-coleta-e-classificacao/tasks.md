---
feature: Coleta dos dados públicos e classificação do que atinge quem programa
status: concluído
date: 2026-11-30
related: []
origin: conception
---

# 001 — Coleta e classificação — tarefas

O portão de cada etapa são quatro comandos, nesta ordem, com o resultado anotado na própria tarefa:

```bash
uv run ruff check .
uv run black --check .
uv run mypy
uv run pytest --cov
```

Todo teste novo é visto falhando uma vez antes de a tarefa ser marcada: quebre a linha que ele protege, rode, desfaça. O que foi quebrado vai para as notas de implementação do `design.md`.

## Etapa 1 — Base sem rede

- [x] `tests/conftest.py`: barra `socket.socket.connect`, `socket.create_connection`, `socket.getaddrinfo` e `time.sleep`, com um teste que abre conexão e outro que espera de propósito, e veem a barreira agir. — RF-12
- [x] `falhaviva/erros.py`: `ErroDeColeta`, com a etapa e a mensagem. — RF-10
- [x] `falhaviva/identificador.py`: acrescenta as formas fechadas de GHSA e de CWE, sem mudar `eh_identificador_cve`; testes em `tests/test_identificador.py`. — RF-02, RF-04
- [x] `falhaviva/campos.py`: conferência de presença, tipo, tamanho e caractere de controle; `tests/test_campos.py` com cada recusa e o controle positivo. — RF-02, RF-04, RNF-05
- [x] `falhaviva/tecnologias.py`: os nove códigos, na ordem da tabela, e os 13 ecossistemas do GHSA; `tests/test_tecnologias.py`. — RF-05, RF-07
- [x] Portão de qualidade. — 179 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 2 — Leitura das fontes

- [x] `tests/construtores.py`: respostas mínimas válidas do KEV e do GHSA, com um campo trocável por vez. — RF-12
- [x] `falhaviva/kev.py`: `count`, lista não vazia, CVE repetida, identificador e data de todos os itens. — RF-01, RF-02
- [x] `falhaviva/kev.py`: campos dos itens do período, CWEs, uso em ransomware e recorte pela data inicial; fabricante e produto dos itens antigos, para conferir o mapa. — RF-02, RF-03, RF-08
- [x] `falhaviva/kev.py`: links `https` das notas, sem usuário, senha nem porta e sem os das diretivas federais. — RF-09, ADR-5
- [x] `tests/test_kev.py`: cada recusa com a mensagem esperada, o campo desconhecido ignorado e os limites da data inicial (30 de novembro, 1º e 2 de dezembro de 2025). — RF-01, RF-02, RF-03, RF-12
- [x] `falhaviva/ghsa.py`: descarta o não revisado, o retirado e o de outra CVE; reúne pacotes e faixas; monta o endereço do aviso; recusa a lista de 100 avisos. — RF-04, ADR-2
- [x] `tests/test_ghsa.py`: cada descarte com o controle positivo, cada recusa, e nenhuma referência externa no resultado. — RF-04, RF-12
- [x] Portão de qualidade. — 366 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 3 — Classificação

- [x] `falhaviva/mapa.py`: as 238 regras da seção "Mapa inicial" do design, em ordem alfabética por grupo, e a escolha da regra mais específica. — RF-06, ADR-3, ADR-4
- [x] `tests/test_mapa.py`: tecnologias existentes, nenhuma regra repetida nem contraditória, comparação sem maiúsculas e com espaço especial, precedência com regras de exemplo. — RF-06, RF-12, ADR-4
- [x] `falhaviva/classificacao.py`: motivos e tecnologias pelo pacote e pelo mapa, com a regra acima do ecossistema e a exclusão sem esconder pacote. — RF-05, RF-06, RF-07
- [x] `falhaviva/classificacao.py`: itens a conferir, regras sem uso e ecossistemas desconhecidos, para o relatório. — RF-05, RF-08
- [x] `tests/test_classificacao.py`: todas as combinações de regra (nenhuma, inclusão, exclusão) e pacote (nenhum, um ecossistema, vários, desconhecido). — RF-05, RF-06, RF-07, RF-08
- [x] Portão de qualidade. — 439 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 4 — Modelo e gravação

- [x] `falhaviva/modelo.py`: dataclasses, ordem fixa e serialização em UTF-8 com `\n`. — RF-09
- [x] `falhaviva/modelo.py`: gravação por arquivo temporário na mesma pasta e `os.replace`. — RF-10
- [x] `tests/test_modelo.py`: bytes iguais em duas gravações com a entrada embaralhada, ordem de CVEs com sequências de tamanhos diferentes, e o arquivo anterior intacto, sem temporário, com falha na serialização e na troca. — RF-09, RF-10, RF-12
- [x] Portão de qualidade. — 464 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 5 — Rede

- [x] `falhaviva/rede.py`: abridor só com HTTPS e erros, token conferido e fora do `repr`, cabeçalhos, teto de bytes e prazo total. — RNF-02, RNF-03, ADR-6
- [x] `falhaviva/rede.py`: a tabela de respostas do design (novas tentativas, `Retry-After`, cota zerada), com relógio e espera por parâmetro. — RF-11, RNF-05
- [x] `tests/test_rede.py`: cada linha da tabela, com as esperas pedidas conferidas; redirecionamento, resposta grande e resposta lenta recusados; tratadores do abridor real. — RF-11, RF-12, RNF-02
- [x] `tests/test_rede.py`: o token de teste não aparece em mensagem, encadeamento de exceção nem `repr`, e chega ao cabeçalho. — RNF-03, RF-12
- [x] Portão de qualidade. — 590 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 6 — Comando

- [x] `falhaviva/coleta.py`: encadeia as etapas, com o teto de 900 CVEs antes da primeira consulta ao GHSA. — RF-01, RF-04, RF-10, RNF-04, ADR-1, ADR-7, ADR-8
- [x] `falhaviva/__main__.py`: `coletar --saida`, `GITHUB_TOKEN`, relatório, contagens e códigos de saída. — RF-08, RF-10
- [x] `tests/test_coleta.py` e `tests/test_comando.py`: fluxo inteiro com respostas montadas, uma consulta por CVE em sequência, 900 aceitas e 901 recusadas sem consulta, token ausente sem consulta, falha em cada etapa com o arquivo anterior intacto, e o token fora da saída. — RF-10, RF-12, RNF-03, RNF-04
- [x] Portão de qualidade. — 630 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

## Etapa 7 — Documentação e conferência

- [x] `.gitignore`: a pasta `dados/`. — RF-10
- [x] `README.md` e `README.en.md`, juntos: o comando de coleta e o `GITHUB_TOKEN`. — RF-10
- [x] `CLAUDE.md`: comandos, arquitetura, variável de ambiente e armadilhas. — RNF-02, RNF-03
- [x] `CONTRIBUTING.md`: como propor uma regra do mapa. — RF-06
- [x] `docs/stack.md`: `urllib`, a API do GitHub e as fontes. — ADR-1, ADR-6
- [x] `specs/README.md`: a tabela de specs, com a 001. — RF-09
- [x] Coleta real, uma vez, fora da suíte: contagens comparadas com as do design, tempo e tamanho do arquivo anotados nas notas de implementação, e nenhuma dependência em `[project]`. — RF-10, RNF-01, RNF-04
- [x] Rastreabilidade conferida e `status: concluído` nos três arquivos. — RF-12
- [x] Portão de qualidade. — 630 passed; ruff/black/mypy verdes; 100% de linhas e ramos de `falhaviva/`

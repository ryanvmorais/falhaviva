# FalhaViva: painel de vulnerabilidades (CVEs) exploradas

**Português (Brasil)** · [English](README.en.md)

![Python](https://img.shields.io/badge/Python-3.15+-3776AB?logo=python&logoColor=white)
[![CI](https://img.shields.io/github/actions/workflow/status/ryanvmorais/falhaviva/ci.yml?label=CI&logo=githubactions&logoColor=white)](https://github.com/ryanvmorais/falhaviva/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache%202.0-blue?logo=apache&logoColor=white)

**O FalhaViva é um painel das vulnerabilidades que já estão sendo exploradas e atingem quem programa**, com explicação em português e em inglês, a partir de dados públicos.

> **Status:** em construção. O repositório coleta, classifica e explica os dados e gera as páginas; o painel não está no ar.

## De onde vêm os dados

| Fonte                                                                                 | O que ela diz                              | Licença                                                  |
| ------------------------------------------------------------------------------------- | ------------------------------------------ | -------------------------------------------------------- |
| [Catálogo KEV, da CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Quais vulnerabilidades já foram exploradas | [CC0](https://github.com/cisagov/kev-data)               |
| [GitHub Advisory Database](https://github.com/advisories)                             | Quais pacotes cada vulnerabilidade atinge  | [CC BY 4.0](https://github.com/github/advisory-database) |
| [Programa CVE](https://www.cve.org/)                                                  | O identificador de cada vulnerabilidade    | [Termos de uso](https://www.cve.org/Legal/TermsOfUse)    |

O projeto não tem vínculo com a CISA, o GitHub nem a MITRE. Ele só lê fontes públicas: não escaneia sistemas e não publica código de exploração. CVE e CWE são marcas da MITRE.

## Coletar os dados

O comando `coletar` baixa o catálogo KEV, consulta o GitHub Advisory Database uma vez por vulnerabilidade, classifica cada uma, explica as que atingem quem programa e grava um arquivo JSON. Ele cobre o que entrou no catálogo desde 1º de dezembro de 2025, e a coleta leva alguns minutos.

Ele precisa de um token do GitHub na variável `GITHUB_TOKEN`. Basta um [token de acesso fine-grained](https://github.com/settings/personal-access-tokens/new) sem nenhuma permissão: todo token já lê os repositórios públicos.

```bash
# Leia o token sem mostrá-lo na tela nem gravá-lo no histórico
read -rs GITHUB_TOKEN && export GITHUB_TOKEN

# Crie a pasta de destino: o comando grava o arquivo, mas não cria a pasta
mkdir -p dados

# Colete, classifique e grave o modelo
uv run python -m falhaviva coletar --saida dados/modelo.json
```

No fim, o comando mostra as contagens por tecnologia e o que há a conferir no mapa de fabricantes e nos textos. Se uma etapa falhar, nada é gravado, e o arquivo que já existia fica como estava.

| Código de saída | O que quer dizer                                                         |
| --------------- | ------------------------------------------------------------------------ |
| `0`             | O modelo foi gravado, mesmo com itens a conferir ou a explicar           |
| `1`             | Uma etapa falhou; a mensagem diz qual, e o arquivo anterior fica intacto |
| `2`             | Argumento errado na linha de comando                                     |

## O que o modelo explica

Cada vulnerabilidade que atinge quem programa traz, além dos dados das fontes, quatro campos:

| Campo         | O que traz                                                                                           |
| ------------- | ---------------------------------------------------------------------------------------------------- |
| `tipos`       | Os tipos da falha, o principal primeiro; vazio quando a fonte não dá um CWE que o glossário explique |
| `resumo`      | O que a falha permite, em português; vazio sem um resumo escrito para a descrição atual da fonte     |
| `acao`        | O que fazer, num dos quatro códigos da tabela seguinte                                               |
| `sem_suporte` | Se a fonte avisa que o produto pode estar sem suporte                                                |

| Ação           | O que quer dizer                                                                       |
| -------------- | -------------------------------------------------------------------------------------- |
| `conter`       | Remover a versão maliciosa, trocar as credenciais expostas e só então atualizar        |
| `atualizar`    | Atualizar o pacote para a versão corrigida                                             |
| `sem-correcao` | Conferir o aviso: o GitHub Advisory Database não registra correção para o pacote       |
| `aviso`        | Procurar as versões corrigidas, se houver, no aviso indicado pela fonte: não há pacote |

O arquivo traz também o `glossario`, com um verbete para cada tipo de falha usado: o que é, o que permite a quem ataca e como evitar no código.

Os resumos e os verbetes são escritos para o projeto e revisados antes de entrar; nada é gerado nem traduzido durante a coleta. Para propor ou corrigir um, veja [Propondo um resumo ou um verbete](CONTRIBUTING.md#propondo-um-resumo-ou-um-verbete).

## Gerar o site

O comando `gerar` lê o arquivo que o `coletar` gravou e escreve o site inteiro numa pasta, em cerca de um segundo e sem usar a rede. São páginas prontas: para publicá-las, basta um servidor de arquivos.

```bash
# Gere as páginas a partir do modelo
uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site

# Sirva a pasta e abra http://127.0.0.1:8000 no navegador
uv run python -m http.server 8000 --bind 127.0.0.1 -d site
```

As páginas precisam de um servidor, mesmo na sua máquina: abertas com dois cliques, ficam sem estilo e sem script, porque os endereços partem da raiz do site.

O site inteiro é montado na memória e conferido antes de ser gravado: ligações, âncoras, recursos de fora, política de segurança de conteúdo e peso. Se algo não passa, o comando diz o quê, sai com o código `1`, e a pasta anterior fica como estava; os códigos de saída são os mesmos do `coletar`. A pasta de saída só é substituída se estiver vazia ou se for de uma geração anterior.

| Idioma    | Endereço | Quando é gerado                                                                         |
| --------- | -------- | --------------------------------------------------------------------------------------- |
| Português | `/`      | Sempre                                                                                  |
| Inglês    | `/en/`   | Quando todos os verbetes usados têm texto em inglês; senão, o comando diz os que faltam |

A escolha de tecnologias fica só no navegador de quem a fez. Sem a variável `GA_MEASUREMENT_ID`, as páginas não têm medição nem banner. Com um identificador do Google Analytics 4 nela, as páginas pedem o consentimento, e o script do Google só é carregado depois do aceite.

Para corrigir um texto das páginas, veja [Propondo um texto da interface](CONTRIBUTING.md#propondo-um-texto-da-interface).

## Desenvolvimento

O projeto usa Python 3.15, [uv](https://docs.astral.sh/uv/) e, nos testes dos scripts das páginas, [Node](https://nodejs.org/) 26, sem pacote nenhum a instalar. O portão de qualidade roda antes de cada commit por um hook versionado:

```bash
# Crie o ambiente a partir do uv.lock
uv sync

# Ative o hook de pre-commit uma vez por clone
git config core.hooksPath .githooks

# Lint (o hook e o CI rodam os mesmos cinco passos, nesta ordem)
uv run ruff check .

# Confira a formatação
uv run black --check .

# Confira os tipos (modo estrito)
uv run mypy

# Rode os testes com cobertura
uv run pytest --cov

# Rode os testes dos scripts
node --test "tests/js/*.test.js"
```

Cada tecnologia da stack, e o motivo da escolha, está em [docs/stack.md](docs/stack.md). Toda funcionalidade nova é especificada em [specs/](specs/) antes de ser construída. O código e a documentação são em português.

Contribuições são bem-vindas: veja o [CONTRIBUTING.md](CONTRIBUTING.md). Para relatar uma vulnerabilidade no próprio FalhaViva, use o canal privado descrito no [SECURITY.md](SECURITY.md), nunca uma issue pública.

## Licença

Código e textos do projeto sob [Apache-2.0](LICENSE). Os dados seguem a licença de cada fonte, na tabela da seção [De onde vêm os dados](#de-onde-vêm-os-dados).

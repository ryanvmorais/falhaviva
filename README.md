# <img align="absmiddle" alt="Logotipo do FalhaViva: um tremor no registro" src="docs/imagens/falhaviva-exploited-cve-dashboard-logo.svg" width="30"> FalhaViva

**Português (Brasil)** · [English](README.en.md)

![Python](https://img.shields.io/badge/Python-3.15+-3776AB?logo=python&logoColor=white)
[![CI](https://img.shields.io/github/actions/workflow/status/ryanvmorais/falhaviva/ci.yml?label=CI&logo=githubactions&logoColor=white)](https://github.com/ryanvmorais/falhaviva/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-Apache%202.0-blue?logo=apache&logoColor=white)

**O FalhaViva é um painel das vulnerabilidades (CVEs) que já estão sendo exploradas e atingem quem programa: você marca a tecnologia que usa e vê, semana a semana, o que está sendo atacado nela, com o que cada falha permite e o que fazer, em português ou em inglês.**

**Use agora:** [falhaviva.ryanmorais.com.br](https://falhaviva.ryanmorais.com.br/), em português, e [/en/](https://falhaviva.ryanmorais.com.br/en/), em inglês. Não precisa instalar nada nem criar conta.

![O FalhaViva no desktop e no celular: no desktop, o título "As vulnerabilidades que já estão sendo exploradas e atingem quem programa" e o quadro "Marque o que você usa", com PHP e CMS e Java marcados e as linhas deles em rosa; no celular, a página de uma falha do Drupal Core, com o que ela permite e o registro de PHP e CMS](docs/imagens/falhaviva-exploited-cve-dashboard-hero.webp)

_O FalhaViva no ar, com os dados conferidos em 11 de dezembro de 2026: no desktop, a página inicial com PHP e CMS e Java marcados; no celular, a página de uma falha do Drupal._

<details>
<summary>Ver a página inteira</summary>

![A página inteira do FalhaViva com PHP e CMS e Java marcados: o quadro com as duas linhas em rosa e, abaixo, só as falhas dessas tecnologias em três semanas, cada uma com o produto, o CVE, o que a falha permite, o tipo e o que fazer](docs/imagens/falhaviva-exploited-cve-dashboard-full-page.png)

</details>

O catálogo de vulnerabilidades exploradas da CISA (KEV) é a lista mais citada de falhas que já estão sendo usadas em ataques. Ele é em inglês, reúne produtos de qualquer fabricante e, em cada item, a ação pedida costuma ser "aplique as mitigações conforme as instruções do fabricante". A maioria das falhas que entram nele não é de tecnologia de quem programa. Achar essas poucas, entender o que cada uma permite e decidir o que fazer custa tempo toda semana; o FalhaViva faz essa separação e explica cada uma.

Ele é feito para quem programa e mantém sistemas: um site em Drupal ou TYPO3, uma API em Python, Java ou .NET, um servidor Linux, o CI do time. Não é preciso saber segurança: cada tipo de falha tem um verbete com o que é, o que permite a quem ataca e como evitar no código.

> **Status:** no ar. Os dados são coletados e o site é publicado duas vezes por dia, às 5h17 e às 17h17 de Brasília, e a cada mudança no que vai ao ar. Se a coleta no ar passar de 13 horas, um disparo de reserva, fora do GitHub, pede a publicação. Se a atualização parar, cada página avisa o leitor 48 horas depois da última coleta.

## O que ele mostra

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/imagens/falhaviva-exploited-cve-dashboard-filter-still.png">
  <img alt="Quatro passos no quadro &quot;Marque o que você usa&quot;: o registro sem nada marcado, PHP e CMS marcado com a linha em rosa, Java marcado também e a lista só com as falhas dessas duas tecnologias, cada uma com o que fazer" src="docs/imagens/falhaviva-exploited-cve-dashboard-filter-demo.gif">
</picture>

_Prints reais do site no ar, com os dados conferidos em 11 de dezembro de 2026._

- **A semana:** quantas falhas entraram no catálogo de exploradas e quantas são de tecnologia de quem programa.
- **Marque o que você usa:** nove grupos (PHP e CMS, Python e IA, JavaScript, Java, .NET, Repositórios e CI, Linux, Bancos de dados e Outras linguagens), cada um com o registro das últimas 26 semanas. A escolha fica só no seu navegador.
- **Cada falha:** o produto, o CVE, o que ela permite em linguagem simples (no inglês, a descrição da fonte), o tipo de falha e o que fazer. A página dela traz o aviso do fabricante, o registro no NVD, a descrição original da fonte e as outras falhas do mesmo produto.
- **O que fazer**, sempre uma de quatro respostas: conter (versão maliciosa: remover, trocar as credenciais expostas e só então atualizar), atualizar para a versão corrigida, conferir o aviso quando não há correção registrada, ou procurar a correção no aviso quando a falha não é de um pacote.
- **Todas desde dezembro de 2025**, mês a mês. As que não atingem quem programa ficam numa tabela em cada mês, com a ligação para o registro no NVD.
- **Glossário:** um verbete para cada tipo de falha do painel, do mais visto ao menos visto.
- **RSS**, para acompanhar sem abrir a página.

### O que ele garante

- **Só dados públicos.** Ele lê o catálogo KEV, o GitHub Advisory Database e o Programa CVE. Não escaneia sistemas de ninguém e não pede nada sobre o seu.
- **Sem código de exploração.** As referências externas dos avisos, que podem apontar para código de ataque, não entram no modelo nem nas páginas.
- **Texto escrito e revisado.** Os resumos e os verbetes são escritos para o projeto e revisados antes de entrar; nada é gerado nem traduzido durante a coleta. Se a descrição da fonte muda, o resumo sai até ser relido, e a página continua mostrando a descrição original.
- **Dado fora da forma não vai ao ar.** Um campo das fontes fora do formato esperado para a coleta inteira, e o site no ar continua o de antes.
- **Avisa quando fica parado.** Se a coleta parar, cada página avisa o leitor 48 horas depois da última e aponta o catálogo KEV.

## De onde vêm os dados

| Fonte                                                                                 | O que ela diz                              | Licença                                                  |
| ------------------------------------------------------------------------------------- | ------------------------------------------ | -------------------------------------------------------- |
| [Catálogo KEV, da CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Quais vulnerabilidades já foram exploradas | [CC0](https://github.com/cisagov/kev-data)               |
| [GitHub Advisory Database](https://github.com/advisories)                             | Quais pacotes cada vulnerabilidade atinge  | [CC BY 4.0](https://github.com/github/advisory-database) |
| [Programa CVE](https://www.cve.org/)                                                  | O identificador de cada vulnerabilidade    | [Termos de uso](https://www.cve.org/Legal/TermsOfUse)    |

O projeto não tem vínculo com a CISA, o GitHub nem a MITRE. CVE e CWE são marcas da MITRE.

## Rodar na sua máquina

Para gerar o painel com uma coleta sua, ou conferir uma mudança antes de propô-la, são dois passos. Precisa do Python 3.15 e do [uv](https://docs.astral.sh/uv/).

1. **Colete os dados.** O comando `coletar` baixa o catálogo KEV, consulta o GitHub Advisory Database uma vez por vulnerabilidade, classifica e explica cada uma e grava um arquivo JSON. Ele cobre o que entrou no catálogo desde 1º de dezembro de 2025 e leva alguns minutos. Precisa de um token do GitHub na variável `GITHUB_TOKEN`: basta um [token de acesso fine-grained](https://github.com/settings/personal-access-tokens/new) sem nenhuma permissão, porque todo token já lê os repositórios públicos.

   ```bash
   # Leia o token sem mostrá-lo na tela nem gravá-lo no histórico
   read -rs GITHUB_TOKEN && export GITHUB_TOKEN

   # Crie a pasta de destino: o comando grava o arquivo, mas não cria a pasta
   mkdir -p dados

   # Colete, classifique e grave o modelo
   uv run python -m falhaviva coletar --saida dados/modelo.json
   ```

   No fim, o comando mostra as contagens por tecnologia e o que há a conferir no mapa de fabricantes e nos textos. Se uma etapa falhar, nada é gravado, e o arquivo que já existia fica como estava.

2. **Gere e sirva o site.** O comando `gerar` lê o modelo e escreve o site inteiro numa pasta, em cerca de um segundo e sem usar a rede.

   ```bash
   # Gere as páginas a partir do modelo
   uv run python -m falhaviva gerar --modelo dados/modelo.json --saida site

   # Sirva a pasta e abra http://127.0.0.1:8000 no navegador
   uv run python -m http.server 8000 --bind 127.0.0.1 -d site
   ```

   As páginas precisam de um servidor, mesmo na sua máquina: abertas com dois cliques, ficam sem estilo e sem script, porque os endereços partem da raiz do site.

### Códigos de saída

Os mesmos nos dois comandos.

| Código | O que quer dizer                                                          |
| ------ | ------------------------------------------------------------------------- |
| `0`    | O arquivo ou o site foi gravado, mesmo com itens a conferir ou a explicar |
| `1`    | Uma etapa falhou; a mensagem diz qual, e o que já existia fica intacto    |
| `2`    | Argumento errado na linha de comando                                      |

### O que a geração confere

O site inteiro é montado na memória e conferido antes de ser gravado: ligações, âncoras, recursos de fora, política de segurança de conteúdo e peso. A pasta de saída só é substituída se estiver vazia ou se for de uma geração anterior.

| Idioma    | Endereço | Quando é gerado                                                                         |
| --------- | -------- | --------------------------------------------------------------------------------------- |
| Português | `/`      | Sempre                                                                                  |
| Inglês    | `/en/`   | Quando todos os verbetes usados têm texto em inglês; senão, o comando diz os que faltam |

Sem a variável `GA_MEASUREMENT_ID`, as páginas não têm medição nem banner. Com um identificador do Google Analytics 4 nela, as páginas pedem o consentimento, e o script do Google só é carregado depois do aceite.

<details>
<summary>O modelo de dados</summary>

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

</details>

## Publicar o site

O workflow [`publicar.yml`](.github/workflows/publicar.yml) põe o site no ar, na Cloudflare: ele coleta, gera, compara com o que está no ar, envia, confere o endereço real e mede as páginas com o Lighthouse. Uma publicação que tiraria mais de 5 páginas do ar para antes do envio, e uma falha em qualquer passo anterior ao envio não muda o que está no ar. O que dispara cada execução, o que cada passo confere, como publicar um fork noutro domínio e como voltar atrás estão em [docs/publicacao.md](docs/publicacao.md).

## FalhaViva e outras fontes

|                      | FalhaViva                                                                                                   | [Catálogo KEV, da CISA](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | [Alertas do Dependabot](https://docs.github.com/pt/code-security/dependabot/dependabot-alerts/about-dependabot-alerts) |
| -------------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| O que entra          | As falhas do catálogo KEV que atingem quem programa, desde dezembro de 2025                                 | Toda vulnerabilidade com evidência de exploração, de qualquer fabricante              | Os avisos do GitHub Advisory Database que atingem as dependências do repositório, explorados ou não                    |
| Como separar         | Nove grupos de tecnologia, marcados por quem lê                                                             | Filtro por fabricante ou projeto                                                      | Filtro por pacote, ecossistema ou manifesto                                                                            |
| Explicação           | O que a falha permite, em linguagem simples (em português), e um verbete por tipo com como evitar no código | A descrição curta da fonte, em inglês                                                 | O aviso do GitHub Advisory Database                                                                                    |
| O que fazer          | Uma de quatro respostas: conter, atualizar, conferir o aviso ou procurar a correção nele                    | A ação exigida, como aplicar as mitigações do fabricante                              | Um pull request que atualiza para a versão mínima corrigida, quando consegue                                           |
| Confere a sua versão | Não                                                                                                         | Não                                                                                   | Sim, pelo manifesto e pelo lockfile                                                                                    |
| Formatos             | Páginas, glossário e RSS                                                                                    | Página, CSV e JSON                                                                    | Alertas e pull requests no repositório                                                                                 |

_Comparação conferida nas páginas oficiais da CISA e do GitHub em dezembro de 2026._

Use os alertas do Dependabot para saber se a versão que o seu projeto usa é vulnerável: o FalhaViva não sabe o que você instalou. Use o catálogo KEV para ver todos os produtos, também os que não são de quem programa, e os prazos de correção. Use o FalhaViva para acompanhar, semana a semana, o que está sendo explorado na tecnologia que você usa e entender cada falha.

## Escopo e limitações

O FalhaViva é um painel de leitura: mostra e explica o que as fontes públicas dizem. Para cada limite, o que usar no lugar.

- **Ele não sabe o que você instalou.** Não lê o seu projeto nem confere versão. _Em vez disso:_ ative os alertas do Dependabot ou rode o auditor do seu ecossistema (`pip-audit`, `npm audit`).
- **Só entra o que está no catálogo KEV.** Uma falha explorada que a CISA ainda não catalogou não aparece. _Em vez disso:_ acompanhe os avisos de segurança dos projetos que você usa.
- **A cobertura começa em 1º de dezembro de 2025.** A data é fixa. _Em vez disso:_ para as falhas anteriores, consulte o catálogo KEV.
- **Produto sem pacote depende do mapa do projeto.** Uma falha que o GitHub Advisory Database não liga a um pacote só entra se o fabricante estiver no mapa; a de um fabricante novo fica na tabela das outras do mês até ganhar uma regra. _Em vez disso:_ confira essa tabela, ou [proponha a regra](CONTRIBUTING.md#propondo-uma-regra-do-mapa).
- **Atualiza duas vezes por dia, não na hora.** _Em vez disso:_ para saber no mesmo instante, assine as atualizações por e-mail do catálogo KEV.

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
uv run ruff format --check .

# Confira os tipos (modo estrito)
uv run mypy

# Rode os testes com cobertura
uv run pytest --cov

# Rode os testes dos scripts
node --test "tests/js/*.test.js"
```

Cada tecnologia da stack, e o motivo da escolha, está em [docs/stack.md](docs/stack.md); o que faz cada arquivo, em [docs/referencia/arquitetura.md](docs/referencia/arquitetura.md). Toda funcionalidade nova é especificada em [specs/](specs/) antes de ser construída. O código e a documentação são em português.

Contribuições são bem-vindas: veja o [CONTRIBUTING.md](CONTRIBUTING.md), que explica como propor uma regra do mapa, um resumo, um verbete ou um texto da interface. Para relatar uma vulnerabilidade no próprio FalhaViva, use o canal privado descrito no [SECURITY.md](SECURITY.md), nunca uma issue pública.

## Licença

Código e textos do projeto sob [Apache-2.0](LICENSE). Os dados seguem a licença de cada fonte, na tabela da seção [De onde vêm os dados](#de-onde-vêm-os-dados).

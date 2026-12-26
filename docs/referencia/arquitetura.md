# Arquitetura

O que faz cada arquivo do repositório. As ferramentas e o porquê de cada uma estão em [docs/stack.md](../stack.md); as decisões de cada parte, nos blocos `### ADR-N` de `specs/*/design.md`.

```text
.githooks/pre-commit          portão local: a mesma sequência do job `qualidade` do CI
.github/
  dependabot.yml              uv + github-actions, semanal, e npm, mensal; cooldown de 7 dias
  lighthouse/                 as páginas e os limites da medição no ar
  workflows/
    ci.yml                    qualidade, seguranca (pip-audit) e workflows (zizmor)
    codeql.yml                CodeQL de actions, python e javascript-typescript
    dependency-review.yml     barra dependência vulnerável que o PR acrescenta
    pip-audit.yml             auditoria semanal do lock inteiro
    publicar.yml              portão, publicação, envio do disparo de reserva e medição no ar
falhaviva/
  __main__.py                 os comandos: ambiente, relatório e código de saída
  campos.py                   confere presença, tipo, tamanho e caracteres de um campo
  classificacao.py            decide o que atinge quem programa e levanta as pendências
  coleta.py                   encadeia as etapas, do catálogo ao modelo
  erros.py                    a falha que derruba um comando, com a etapa
  explicacao.py               tipos, resumo, ação e suporte de cada item; pendências de texto
  ghsa.py                     lê os avisos do GHSA já baixados
  identificador.py            reconhece identificadores CVE, GHSA e CWE (forma fechada)
  kev.py                      lê o catálogo KEV já baixado
  mapa.py                     as regras de inclusão e de exclusão por fabricante e produto
  modelo.py                   monta, serializa e grava o modelo de dados
  rede.py                     o cliente da API do GitHub e o visitante do próprio site
  tecnologias.py              os códigos das tecnologias e os ecossistemas do GHSA
  textos.py                   lê e confere os textos do projeto, antes da rede
  textos/
    glossario.toml            os verbetes dos tipos de falha e os CWEs sem verbete
    interface.toml            os textos das páginas, com os idiomas lado a lado
    resumos.toml              um resumo por CVE
  paginas/
    calendario.py             semanas, meses e datas por extenso
    conferencia.py            confere o site montado, antes de gravar
    dobra.py                  o bloco que abre e fecha, da lista e do glossário
    enderecos.py              o endereço do site, o de cada página e os de fora
    erro.py                   a página de erro
    estaticos.py              lê os arquivos que as páginas carregam e calcula a impressão
    falha.py                  a página de cada falha
    feed.py                   RSS, mapa do site e robots.txt
    frases.py                 nome, ação, aviso e comando de versão
    gerador.py                encadeia tudo e troca a pasta de saída
    glossario.py              a página do glossário
    hospedagem.py             os cabeçalhos, as exclusões e o security.txt
    idiomas.py                os códigos dos idiomas
    inicio.py                 a página inicial
    interface.py              declara as chaves dos textos, confere a paridade e junta o fim das frases
    leitura.py                lê o modelo gravado e o confere de novo
    lista.py                  a lista completa, por mês
    marcacao.py               t-string para HTML ou XML, com escape
    moldura.py                cabeça, cabeçalho (menu e seletor de idioma), aviso, rodapé e banner
    politica.py               a política de segurança de conteúdo
    registro.py               os traços do registro, em SVG
    estaticos/
      estilo.css              os estilos, nos dois temas
      preparo.js              marca a escolha e o dado parado antes da primeira pintura
      escolha.js              núcleo da escolha e das frases que o script monta, sem DOM
      painel.js               liga a escolha à página
      consentimento.js        núcleo do consentimento, sem DOM
      medicao.js              liga o banner e a medição à página
      menu.js                 fecha o menu do celular, que abre e fecha sem ele
      icone.svg               o ícone da aba
      previa-*.png            a imagem do link compartilhado, uma por idioma
      fontes/                 woff2 reduzidas, a OFL e a origem
  publicacao/
    comparacao.py             as páginas no ar que deixariam de existir
    no_ar.py                  a conferência do site publicado
hospedagem/                   o wrangler, com lock próprio, e a configuração do envio
  reserva/
    wrangler.json             o disparo de reserva: relógio, registro e nenhum endereço
    reserva.js                a entrada: liga o relógio, a rede e o segredo à decisão
    decisao.js                a leitura da coleta no ar e a decisão de pedir a publicação
scripts/
  auditoria_severidade.py     reprova o pip-audit só em severidade alta, crítica ou desconhecida
dados/                        destino sugerido da coleta, fora do git (gerado)
site/                         destino sugerido da geração, fora do git (gerado)
tests/                        pacote, paridade dos READMEs, o que os workflows prometem e a
                              impessoalidade dos arquivos versionados
  js/                         testes dos núcleos em JavaScript, do `node --test`
specs/                        convenções e specs (requirements, design, tasks)
docs/
  imagens/                    capa, GIF e página inteira dos READMEs (PT e EN) e a imagem social
  publicacao.md               o que dispara a publicação, o que ela confere e como voltar atrás
  referencia/arquitetura.md   este mapa
  stack.md                    o que cada ferramenta faz e por que está aqui
```

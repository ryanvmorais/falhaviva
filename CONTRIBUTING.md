# Contribuindo com o FalhaViva

Obrigado pelo interesse em melhorar o FalhaViva. Ao participar, você concorda em seguir o [Código de Conduta](CODE_OF_CONDUCT.md).

Contribuições são bem-vindas: correções, um dado incorreto, um texto que pode ficar mais claro e ideias novas. Se for algo grande, abra uma issue antes de escrever código, para combinarmos o caminho. Dúvida também pode ir numa issue, pelo formulário de ideia.

## Desenvolvimento

O projeto usa o [uv](https://docs.astral.sh/uv/). Os comandos para criar o ambiente, ligar o hook de pre-commit e rodar o portão de qualidade estão na seção [Desenvolvimento](README.md#desenvolvimento) do README.

## Antes de abrir um pull request

1. Faça um fork e crie uma branch a partir da `main`.
2. Rode o portão de qualidade inteiro e confira que ele está verde. O hook de pre-commit e o CI rodam a mesma sequência, e o pull request só entra com o CI verde.
3. Todo teste novo ou mudado precisa ter sido **visto falhando uma vez**: quebre de propósito a linha que ele protege, veja o teste falhar, desfaça. Diga no pull request o que você quebrou.
4. Abra o pull request descrevendo o que muda e por quê; o template já traz o checklist.

## Convenções

- **Idioma:** código, comentários, mensagens de commit e documentação são em português. O `README.en.md` é a tradução fiel do `README.md` e muda no mesmo pull request.
- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/pt-br/) (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `ci:`, `chore:`). Os pull requests são integrados com squash.
- **Issues e PRs:** um bug ou uma ideia começa como issue; o PR que a resolve diz `Closes #N`, para a issue fechar no merge. Uma correção trivial pode ir direto para um PR.
- **Mudanças de design:** funcionalidade nova é desenhada como spec em [specs/](specs/) antes da implementação (requirements, design, tasks).
- **Testes:** nenhum teste fala com a rede real, e nenhum espera de verdade (sleep, backoff, timeout).
- **Textos sobre vulnerabilidades:** descreva a falha, quem é atingido e a correção. Nunca inclua passo a passo de ataque, código de exploração nem dado real de vítima.

## Propondo uma regra do mapa

O mapa, em [falhaviva/mapa.py](falhaviva/mapa.py), diz quais fabricantes atingem quem programa (inclusão, com a tecnologia) e quais já foram descartados (exclusão, com `None`). Ele cobre o que não é publicado num registro de pacotes; um item com pacote revisado no GitHub Advisory Database já entra sozinho e não precisa de regra. Cada regra é uma linha:

```python
Regra("Drupal", "", Tecnologia.PHP),
Regra("Microsoft", "SQL Server", Tecnologia.DADOS),
Regra("Microsoft", "Windows", None),
```

- **Fabricante:** escrito como no campo `vendorProject` do [catálogo KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog). Maiúsculas e tipo de espaço não fazem diferença.
- **Produto:** o começo do campo `product`; vazio vale para todos os produtos do fabricante. Prefira o texto mais curto que ainda separa o que entra do que fica de fora.
- **Tecnologia:** um código de [falhaviva/tecnologias.py](falhaviva/tecnologias.py), ou `None` na exclusão.
- **Duas regras que casam:** vence a de produto mais longo (`Apache` é Java, e `Apache: Airflow` é Python).
- **Lugar:** no grupo da tecnologia, em ordem alfabética; `tests/test_mapa.py` confere a ordem, a repetição e a contradição.

No pull request, cite uma CVE do catálogo que a regra decide e diga por que o produto atinge, ou não, quem programa. Uma regra que não casa com nenhum item do catálogo aparece no relatório da coleta como regra sem uso.

## Propondo um resumo ou um verbete

Os textos que explicam as falhas ficam em dois arquivos TOML, e quem contribui com eles não edita código:

- **Resumo**, em [falhaviva/textos/resumos.toml](falhaviva/textos/resumos.toml): o que uma vulnerabilidade permite e em que condição. É um por CVE, em ordem de CVE, só para as que atingem quem programa.
- **Verbete**, em [falhaviva/textos/glossario.toml](falhaviva/textos/glossario.toml): um tipo de falha. Os verbetes ficam em ordem de código.

### O resumo

```toml
[CVE-2026-45321]
descricao = "33790297f99302cd"
maliciosa = true
pt = "Versões maliciosas dos pacotes do TanStack foram publicadas no npm para espalhar um programa que rouba credenciais."
```

- **`descricao`:** a impressão da descrição de que o resumo partiu. Quando a fonte muda a descrição, a impressão deixa de bater, e o resumo não é usado até alguém o rever.
- **`maliciosa`:** só `true`, e só quando a fonte diz que uma versão maliciosa foi publicada sem dar o CWE-506. Nos demais resumos, a chave não aparece.
- **`pt`:** o texto, com até 220 caracteres.

Para obter a impressão, rode o comando e cole, em uma linha só, a descrição da CVE (o campo `shortDescription` do [catálogo KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)):

```bash
uv run python -c "from falhaviva.textos import tirar_impressao; print(tirar_impressao(input()))"
```

O relatório da coleta também a mostra, ao lado de cada item a explicar ou a rever. Num item a rever, releia o resumo inteiro contra a descrição nova antes de trocar a impressão.

### O verbete

```toml
[[verbete]]
codigo = "travessia-de-diretorio"
cwes = ["CWE-22", "CWE-23", "CWE-24", "CWE-35"]

[verbete.pt]
nome = "travessia de diretório"
o_que_e = "…"
o_que_permite = "…"
como_evitar = "…"

[verbete.en]
nome = "path traversal"
o_que_e = "…"
o_que_permite = "…"
como_evitar = "…"
```

- **`codigo`:** letras minúsculas sem acento, com hífen entre as palavras e até 40 caracteres. É estável: depois de publicado, não muda.
- **`cwes`:** os CWEs que são o mesmo erro para quem programa, em ordem numérica. Cada CWE fica em um verbete só; um genérico demais para explicar algo vai para a lista `sem_verbete`, no começo do arquivo.
- **`nome`:** até 40 caracteres.
- **`o_que_e`, `o_que_permite` e `como_evitar`:** até 300 caracteres cada um.
- **`[verbete.en]`:** os mesmos quatro textos em inglês, logo depois do `[verbete.pt]`, com os mesmos limites e as mesmas regras de escrita. É obrigatório: o portão de qualidade recusa o verbete sem ele e diz o código. O texto parte do português do verbete, e não da lista CWE, e pode reescrever a frase em vez de a traduzir palavra por palavra. O nome é o termo que quem programa usa ("SQL injection", "path traversal"), em minúsculas, menos as siglas e os nomes próprios.

### As regras de escrita

- **Só o que a fonte afirma:** o resumo se apoia na descrição do KEV ou num aviso do fabricante ou do GitHub Advisory Database. "Sem login" só entra quando a fonte diz que não é preciso se autenticar, e o que é possibilidade na fonte continua possibilidade no resumo.
- **Nada que ensine o ataque:** sem passo a passo, carga, código de exploração ou link para um.
- **Texto próprio:** um verbete não copia nem traduz a lista CWE, nem segue a estrutura da frase dela. O que se cita é o código.
- **Forma:** uma linha só, sem `<`, `>` ou endereço, sem espaço nas pontas e sem espaço repetido ou diferente do comum.

O portão de qualidade confere a forma; para rodar só essa parte, use `uv run pytest tests/test_textos.py`. A revisão confere o conteúdo: no pull request, cite a fonte de cada resumo.

## Propondo um texto da interface

Os textos fixos das páginas (títulos, botões, frases da ação, avisos) ficam em [falhaviva/textos/interface.toml](falhaviva/textos/interface.toml), com os idiomas lado a lado:

```toml
[acao.atualizar.versao]
pt = "Atualize {pacote} para a {versao} ou mais nova"
en = "Update {pacote} to {versao} or newer"
```

- **Um texto por idioma:** toda chave tem `pt` e `en`, com até 400 caracteres cada um. Mudou um, confira o outro no mesmo pull request.
- **Os mesmos campos:** o que está entre chaves é preenchido pela página. Os nomes não se traduzem e são os mesmos nos dois idiomas; a ordem pode mudar.
- **Plural:** `[chave.um]` vale para 1, e `[chave.varios]`, para os demais; os dois trazem `{n}`.
- **Chave nova:** além do arquivo, ela é declarada em [falhaviva/paginas/interface.py](falhaviva/paginas/interface.py), e uma página tem de usá-la.
- **Forma:** a mesma dos verbetes, na seção anterior.
- **Sem exagero:** nenhum texto diz que o painel é completo, que a pessoa está segura ou que o site não usa rastreadores.

Uma chave a mais, uma a menos ou um campo diferente entre os idiomas faz o comando `gerar` falhar. Para rodar só essa parte do portão, use `uv run pytest tests/test_interface.py`; para ver o resultado, siga [Gerar o site](README.md#gerar-o-site). O resumo de cada falha não fica aqui: em português, é o de `resumos.toml`, e em inglês, a descrição original da fonte.

## Mudando um workflow

- toda Action fixada por **SHA completo**, com a versão num comentário (`# v7.0.1`), numa versão publicada há pelo menos 7 dias;
- `permissions:` no topo só de leitura, e cada job declara só o que usa;
- `timeout-minutes:` em todo job e `concurrency:` no workflow;
- texto que vem de fora (título de PR, nome de branch, corpo de issue) chega ao `run:` por variável de ambiente, nunca por `${{ }}` direto no comando;
- runner com versão fixa (`ubuntu-26.04`), nunca `ubuntu-latest`;
- todo `setup-uv` com `version: latest-known`, para o uv ser uma versão que a Action fixada já conhece; `tests/test_workflows.py` confere;
- no `publicar.yml`, a credencial da hospedagem só existe nos dois passos que enviam, o do site e o do disparo de reserva; o portão repete o job `Qualidade` do CI, passo a passo; e os caminhos do filtro de `push` são os mesmos do passo que confere a ponta da `main`: `tests/test_workflows.py` confere os três, e o [docs/publicacao.md](docs/publicacao.md) explica cada passo;
- o job do [zizmor](https://docs.zizmor.sh/) no CI passa sem achado.

## Relatando problemas de segurança

Não abra issue pública para vulnerabilidade no próprio FalhaViva: veja o [SECURITY.md](SECURITY.md).

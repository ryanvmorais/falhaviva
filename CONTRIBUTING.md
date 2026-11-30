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
- **Mudanças de design:** o que não é trivial é desenhado como spec em [specs/](specs/) antes da implementação (requirements, design, tasks).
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

## Mudando um workflow

- toda Action fixada por **SHA completo**, com a versão num comentário (`# v7.0.1`), numa versão publicada há pelo menos 7 dias;
- `permissions:` no topo só de leitura, e cada job declara só o que usa;
- `timeout-minutes:` em todo job e `concurrency:` no workflow;
- texto que vem de fora (título de PR, nome de branch, corpo de issue) chega ao `run:` por variável de ambiente, nunca por `${{ }}` direto no comando;
- runner com versão fixa (`ubuntu-26.04`), nunca `ubuntu-latest`;
- todo `setup-uv` com `version: latest-known`, para o uv ser uma versão que a Action fixada já conhece; `tests/test_workflows.py` confere;
- o job do [zizmor](https://docs.zizmor.sh/) no CI passa sem achado.

## Relatando problemas de segurança

Não abra issue pública para vulnerabilidade no próprio FalhaViva: veja o [SECURITY.md](SECURITY.md).

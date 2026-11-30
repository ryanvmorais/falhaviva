# Política de segurança

## O que recebe correção

O projeto não tem versões numeradas: a correção de segurança entra na `main`, que é a única versão suportada.

| O quê                      | Suportado |
| -------------------------- | --------- |
| `main`                     | sim       |
| commits anteriores e forks | não       |

## Como relatar uma vulnerabilidade

Relate problemas de segurança no próprio FalhaViva **em privado**, pelos avisos de segurança do GitHub: abra a aba **Security and quality** do repositório e escolha **Report a vulnerability**, ou vá direto ao [formulário de relato privado](https://github.com/ryanvmorais/falhaviva/security/advisories/new). Não abra issue nem pull request público para isso.

Inclua o necessário para reproduzir: o commit, o arquivo e a linha, o que esperava e o que aconteceu, e o impacto que você enxerga.

Nós nos comprometemos a **confirmar o recebimento em até 7 dias** e a enviar uma primeira avaliação em até 14.

## Política de divulgação

Seguimos a divulgação coordenada. A correção é preparada em privado, publicada, e só então o aviso é divulgado; o prazo máximo é de **90 dias** a partir do relato, menos quando a correção ficar pronta antes. Damos o crédito ao relator no aviso, a menos que ele peça para não aparecer.

## Escopo

O FalhaViva lê fontes públicas e não escaneia sistemas de ninguém.

**Relate aqui** (vulnerabilidade no próprio FalhaViva):

- um dado de fonte externa usado como caminho de arquivo, endereço ou comando sem conferência;
- um workflow que dê a um pull request vindo de fork acesso a segredo ou a uma permissão de escrita;
- uma Action que não esteja fixada por SHA completo;
- uma dependência do `uv.lock` com vulnerabilidade conhecida que a verificação do CI deixe passar.

**Não é vulnerabilidade no FalhaViva:**

- uma falha listada nos dados: relate a quem mantém o produto afetado;
- um erro ou um atraso no catálogo KEV ou no GitHub Advisory Database: relate à fonte;
- um dado incorreto ou uma explicação com erro neste projeto: abra uma issue comum.

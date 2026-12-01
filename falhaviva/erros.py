"""
Erros da coleta, da geração das páginas e da publicação.

Uma falha em qualquer etapa derruba o comando inteiro. A mensagem diz a etapa e o que não passou, e
nunca repete um valor que a conferência recusou: ele poderia levar caracteres de controle ao
terminal ou ao log.
"""

from enum import StrEnum

# ---------------------------------------------------------------------------
# Etapas
# ---------------------------------------------------------------------------


class Etapa(StrEnum):
    """
    Etapa da coleta, da geração ou da publicação em que a falha aconteceu.

    Attributes:
        PREPARO (str): Conferência do ambiente e do caminho de saída, antes de qualquer consulta.
        TEXTOS (str): Leitura dos textos do projeto, antes de qualquer consulta.
        CATALOGO (str): Consulta e leitura do catálogo KEV.
        AVISOS (str): Consultas e leitura dos avisos do GHSA.
        GRAVACAO (str): Gravação do modelo.
        MODELO (str): Leitura do modelo gravado, para gerar as páginas.
        INTERFACE (str): Leitura dos textos da interface.
        ESTATICOS (str): Leitura dos arquivos que as páginas carregam.
        MONTAGEM (str): Montagem das páginas, na memória.
        CONFERENCIA (str): Conferência do site montado.
        SITE (str): Gravação do site.
        COMPARACAO (str): Comparação do site gerado com o que está no ar.
        NO_AR (str): Conferência do site publicado.
    """

    PREPARO = "preparo"
    TEXTOS = "textos"
    CATALOGO = "catálogo KEV"
    AVISOS = "avisos do GHSA"
    GRAVACAO = "gravação do modelo"
    MODELO = "leitura do modelo"
    INTERFACE = "textos da interface"
    ESTATICOS = "arquivos das páginas"
    MONTAGEM = "montagem do site"
    CONFERENCIA = "conferência do site"
    SITE = "gravação do site"
    COMPARACAO = "comparação com o que está no ar"
    NO_AR = "conferência do site no ar"


# ---------------------------------------------------------------------------
# Exceção
# ---------------------------------------------------------------------------


class ErroDeColeta(Exception):
    """
    Falha que impede a coleta, a geração ou a publicação de terminar.

    Attributes:
        etapa (Etapa): Onde a falha aconteceu.
        mensagem (str): O que não passou, sem o valor recusado.
    """

    def __init__(self, etapa: Etapa, mensagem: str) -> None:
        """
        Guarda a etapa e a mensagem.

        Args:
            etapa (Etapa): Onde a falha aconteceu.
            mensagem (str): O que não passou, sem o valor recusado.
        """
        super().__init__(f"{etapa}: {mensagem}")
        self.etapa = etapa
        self.mensagem = mensagem

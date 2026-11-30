"""
Erros da coleta.

Uma falha em qualquer etapa derruba a coleta inteira. A mensagem diz a etapa e o que não passou, e
nunca repete um valor que a conferência recusou: ele poderia levar caracteres de controle ao
terminal ou ao log.
"""

from enum import StrEnum

# ---------------------------------------------------------------------------
# Etapas
# ---------------------------------------------------------------------------


class Etapa(StrEnum):
    """
    Etapa da coleta em que a falha aconteceu.

    Attributes:
        PREPARO (str): Conferência do ambiente e do caminho de saída, antes de qualquer consulta.
        TEXTOS (str): Leitura dos textos do projeto, antes de qualquer consulta.
        CATALOGO (str): Consulta e leitura do catálogo KEV.
        AVISOS (str): Consultas e leitura dos avisos do GHSA.
        GRAVACAO (str): Gravação do modelo.
    """

    PREPARO = "preparo"
    TEXTOS = "textos"
    CATALOGO = "catálogo KEV"
    AVISOS = "avisos do GHSA"
    GRAVACAO = "gravação do modelo"


# ---------------------------------------------------------------------------
# Exceção
# ---------------------------------------------------------------------------


class ErroDeColeta(Exception):
    """
    Falha que impede a coleta de produzir um modelo.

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

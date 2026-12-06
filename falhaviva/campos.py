"""
Conferência de campo de um JSON que veio de fora ou de um TOML do projeto.

Cada função confere a presença, o tipo, o tamanho e os caracteres de um valor, e recusa o que não
passa. Nada é cortado, limpo nem convertido: um dado fora da forma derruba o comando.
"""

import json
import unicodedata
from dataclasses import dataclass
from typing import NoReturn

from falhaviva.erros import ErroDeColeta, Etapa

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Categorias Unicode que um texto de vulnerabilidade não tem motivo para trazer: controle (Cc),
# direção e largura zero (Cf), substitutos (Cs), uso privado (Co) e separadores de linha e de
# parágrafo (Zl e Zp). Elas mudam o que aparece num terminal, num log ou numa página.
_CATEGORIAS_RECUSADAS = frozenset({"Cc", "Cf", "Cs", "Co", "Zl", "Zp"})


# ---------------------------------------------------------------------------
# Leitura do JSON
# ---------------------------------------------------------------------------


def _recusar_constante(_: str) -> NoReturn:
    """
    Recusa ``NaN`` e ``Infinity``, que o módulo ``json`` aceita e a RFC 8259 não.

    Args:
        _ (str): O nome da constante, sem uso.

    Raises:
        ValueError: Sempre.
    """
    raise ValueError


def ler_json(corpo: bytes, etapa: Etapa, o_que: str = "a resposta") -> object:
    """
    Lê um corpo JSON em UTF-8.

    Args:
        corpo (bytes): O conteúdo, como chegou.
        etapa (Etapa): A etapa citada na falha.
        o_que (str, optional): O que o corpo é, citado na falha. Padrão: ``"a resposta"``.

    Returns:
        object: O valor lido, ainda sem conferência.

    Raises:
        ErroDeColeta: Se o corpo não for UTF-8 ou não for um JSON válido, ou for aninhado demais.
    """
    try:
        valor: object = json.loads(corpo.decode("utf-8"), parse_constant=_recusar_constante)
    except ValueError, RecursionError:
        # ValueError cobre o JSONDecodeError e o UnicodeDecodeError. Sem encadear: a exceção
        # original carrega o corpo recusado.
        raise ErroDeColeta(etapa, f"{o_que} não é um JSON válido em UTF-8") from None
    return valor


# ---------------------------------------------------------------------------
# Conferência dos campos
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Leitor:
    """
    Tira campos conferidos de um objeto JSON ou de uma tabela TOML.

    Attributes:
        valores (dict[str, object]): O objeto, ainda sem conferência.
        etapa (Etapa): A etapa citada na falha.
        onde (str): O lugar do objeto na fonte (``"item 3"``, uma CVE conferida), citado na falha.
    """

    valores: dict[str, object]
    etapa: Etapa
    onde: str

    @classmethod
    def de_objeto(cls, valor: object, etapa: Etapa, onde: str) -> Leitor:
        """
        Confere que um valor é um objeto JSON e monta o leitor dele.

        Args:
            valor (object): O valor a conferir.
            etapa (Etapa): A etapa citada na falha.
            onde (str): O lugar do valor na fonte.

        Returns:
            Leitor: O leitor do objeto.

        Raises:
            ErroDeColeta: Se o valor não for um objeto JSON.
        """
        if not isinstance(valor, dict):
            raise ErroDeColeta(etapa, f"{onde}: não é um objeto")
        return cls(valor, etapa, onde)

    def falhar(self, campo: str, motivo: str) -> NoReturn:
        """
        Recusa um campo.

        Args:
            campo (str): O nome do campo.
            motivo (str): O que não passou, sem o valor recusado.

        Raises:
            ErroDeColeta: Sempre, com o lugar, o campo e o motivo.
        """
        raise ErroDeColeta(self.etapa, f"{self.onde}: campo {campo}: {motivo}")

    def _presente(self, campo: str) -> object:
        """
        Busca um campo obrigatório.

        Args:
            campo (str): O nome do campo.

        Returns:
            object: O valor, ainda sem conferência (pode ser ``None``, o ``null`` do JSON).

        Raises:
            ErroDeColeta: Se o campo não existir.
        """
        if campo not in self.valores:
            self.falhar(campo, "não existe")
        return self.valores[campo]

    def conferir_texto(self, campo: str, valor: object, maximo: int) -> str:
        """
        Confere o tipo, o tamanho e os caracteres de um texto já tirado do objeto.

        Args:
            campo (str): O nome do campo, citado na falha.
            valor (object): O valor a conferir.
            maximo (int): O tamanho máximo, em caracteres.

        Returns:
            str: O mesmo texto, sem mudança.

        Raises:
            ErroDeColeta: Se o valor não for texto, passar do tamanho ou tiver caractere recusado.
        """
        if not isinstance(valor, str):
            self.falhar(campo, "não é texto")
        if len(valor) > maximo:
            self.falhar(campo, f"passa de {maximo} caracteres")
        if any(unicodedata.category(caractere) in _CATEGORIAS_RECUSADAS for caractere in valor):
            self.falhar(campo, "tem caractere de controle ou de formatação")
        return valor

    def texto_ou_vazio(self, campo: str, maximo: int) -> str:
        """
        Lê um texto que pode ser vazio.

        Args:
            campo (str): O nome do campo.
            maximo (int): O tamanho máximo, em caracteres.

        Returns:
            str: O texto, como veio.

        Raises:
            ErroDeColeta: Se o campo não existir ou o texto não passar na conferência.
        """
        return self.conferir_texto(campo, self._presente(campo), maximo)

    def texto(self, campo: str, maximo: int) -> str:
        """
        Lê um texto com conteúdo.

        Args:
            campo (str): O nome do campo.
            maximo (int): O tamanho máximo, em caracteres.

        Returns:
            str: O texto, como veio.

        Raises:
            ErroDeColeta: Se o campo não existir, estiver em branco ou não passar na conferência.
        """
        valor = self.texto_ou_vazio(campo, maximo)
        if not valor.strip():
            self.falhar(campo, "está em branco")
        return valor

    def texto_ou_nulo(self, campo: str, maximo: int) -> str | None:
        """
        Lê um texto com conteúdo ou o ``null`` do JSON. O campo precisa existir nos dois casos.

        Args:
            campo (str): O nome do campo.
            maximo (int): O tamanho máximo, em caracteres.

        Returns:
            str: O texto, como veio.
            None: Quando o valor é ``null``.

        Raises:
            ErroDeColeta: Se o campo não existir ou o texto não passar na conferência.
        """
        if self._presente(campo) is None:
            return None
        return self.texto(campo, maximo)

    def inteiro(self, campo: str) -> int:
        """
        Lê um número inteiro.

        Args:
            campo (str): O nome do campo.

        Returns:
            int: O número.

        Raises:
            ErroDeColeta: Se o campo não existir ou não for um inteiro.
        """
        valor = self._presente(campo)
        # bool é subclasse de int em Python: o true do JSON passaria por 1.
        if not isinstance(valor, int) or isinstance(valor, bool):
            self.falhar(campo, "não é um número inteiro")
        return valor

    def booleano(self, campo: str) -> bool:
        """
        Lê um ``true`` ou um ``false``.

        Args:
            campo (str): O nome do campo.

        Returns:
            bool: O valor.

        Raises:
            ErroDeColeta: Se o campo não existir ou não for um booleano.
        """
        valor = self._presente(campo)
        if not isinstance(valor, bool):
            self.falhar(campo, "não é true nem false")
        return valor

    def lista(self, campo: str, maximo: int | None = None) -> list[object]:
        """
        Lê uma lista.

        Args:
            campo (str): O nome do campo.
            maximo (int | None, optional): O número máximo de itens. Padrão: ``None``, sem teto
                próprio, para a lista que o teto da resposta já limita.

        Returns:
            list[object]: A lista, com os itens ainda sem conferência.

        Raises:
            ErroDeColeta: Se o campo não existir, não for uma lista ou passar do tamanho.
        """
        valor = self._presente(campo)
        if not isinstance(valor, list):
            self.falhar(campo, "não é uma lista")
        if maximo is not None and len(valor) > maximo:
            self.falhar(campo, f"passa de {maximo} itens")
        return valor

    def objeto(self, campo: str) -> Leitor:
        """
        Lê um objeto aninhado.

        Args:
            campo (str): O nome do campo.

        Returns:
            Leitor: O leitor do objeto, com o lugar deste e o nome do campo.

        Raises:
            ErroDeColeta: Se o campo não existir ou não for um objeto.
        """
        return Leitor.de_objeto(self._presente(campo), self.etapa, f"{self.onde}: campo {campo}")

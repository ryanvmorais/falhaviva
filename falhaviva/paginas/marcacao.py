"""
Montagem de HTML e de XML a partir de t-strings, com escape de todo valor.

A t-string entrega o texto fixo e os valores separados. O texto fixo é do projeto e precisa caber
numa gramática pequena, que diz em que posição cada valor está: em texto ou dentro de um atributo
entre aspas duplas. O valor vem de fora e nunca vira marcação, a não ser que já tenha sido montado
aqui.

O que não cabe na gramática é recusado, mesmo que um navegador o aceite: comentário, atributo sem
aspas duplas, ``<style>``, ``<script>`` com conteúdo, atributo de evento (``on…``), ``style`` e
``srcdoc`` no HTML, e marca que começa numa t-string e termina em outra.
"""

import re
from collections.abc import Iterator
from enum import Enum, StrEnum, auto
from html import escape
from string.templatelib import Interpolation, Template
from typing import Self, final

# ---------------------------------------------------------------------------
# Linguagens e posições
# ---------------------------------------------------------------------------


class _Linguagem(StrEnum):
    """
    Linguagem de uma marcação montada.

    Attributes:
        HTML (str): As páginas, com o SVG delas.
        XML (str): O RSS e o mapa do site.
    """

    HTML = "HTML"
    XML = "XML"


class _Posicao(Enum):
    """
    Lugar em que um valor entra na marcação.

    Attributes:
        TEXTO (int): Entre marcas.
        ATRIBUTO (int): Dentro de um atributo entre aspas duplas.
    """

    TEXTO = auto()
    ATRIBUTO = auto()


# ---------------------------------------------------------------------------
# Gramática
# ---------------------------------------------------------------------------


# Fica no lugar de cada valor enquanto o texto fixo é conferido. Só o texto e o conteúdo de um
# atributo o aceitam: em qualquer outra posição a gramática não casa.
_LACUNA = "\0"

_TEXTO = r"(?P<texto>[^<>]+)"
_NOME = r"[A-Za-z][A-Za-z0-9:-]*"
_ATRIBUTO_XML = rf'[ \n]+{_NOME}="[^"<]*"'
# O navegador desfaz o escape no conteúdo destes e o lê como script (`on…`), como CSS (`style`) ou
# como página (`srcdoc`). São recusados com ou sem valor, como na conferência da página pronta.
_NOME_DE_ATRIBUTO_HTML = rf"(?!(?i:on)|(?i:style|srcdoc)(?![A-Za-z0-9:-])){_NOME}"
# O HTML tem atributos que valem só por existir (`hidden`, `defer`); o XML não.
_ATRIBUTO_HTML = rf'[ \n]+{_NOME_DE_ATRIBUTO_HTML}(?:="[^"<]*")?'
# O conteúdo destes dois é código, que o escape de texto não protege.
_NOME_HTML = rf"(?!(?i:script|style)\b){_NOME}"

_TRECHO = {
    _Linguagem.HTML: re.compile(
        "|".join(
            [
                _TEXTO,
                "<!doctype html>",
                # O script só entra por `src`, com o fechamento junto.
                rf"<script(?:{_ATRIBUTO_HTML})*></script>",
                rf"<{_NOME_HTML}(?:{_ATRIBUTO_HTML})*[ \n]*/?>",
                rf"</{_NOME_HTML}>",
            ]
        )
    ),
    _Linguagem.XML: re.compile(
        "|".join(
            [
                _TEXTO,
                r'<\?xml version="1\.0" encoding="utf-8"\?>',
                rf"<{_NOME}(?:{_ATRIBUTO_XML})*[ \n]*/?>",
                rf"</{_NOME}>",
            ]
        )
    ),
}

# O que a XML 1.0 não deixa existir num documento, nem escapado. Vale também para o HTML: nenhum
# texto do projeto precisa de um caractere desses.
_CARACTERE_RECUSADO = re.compile(r"[^\t\n\r\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]")

# O quanto do texto fixo a mensagem de recusa mostra.
_TAMANHO_DO_TRECHO = 60


def _posicoes(partes: tuple[str, ...], linguagem: _Linguagem) -> Iterator[_Posicao]:
    """
    Confere o texto fixo contra a gramática e diz a posição de cada valor.

    Args:
        partes (tuple[str, ...]): As partes fixas da t-string, na ordem.
        linguagem (_Linguagem): A linguagem da gramática.

    Yields:
        _Posicao: A posição de cada valor, na ordem.

    Raises:
        ValueError: Se o texto fixo não couber na gramática.
    """
    if any(_LACUNA in parte for parte in partes):
        raise ValueError("marcação com caractere nulo no texto fixo")
    texto = _LACUNA.join(partes)
    inicio = 0
    while inicio < len(texto):
        trecho = _TRECHO[linguagem].match(texto, inicio)
        if trecho is None:
            # Só o texto fixo, que é do projeto: o valor não entra na mensagem.
            perto = texto[inicio : inicio + _TAMANHO_DO_TRECHO].replace(_LACUNA, "{}")
            raise ValueError(f"marcação {linguagem} fora da forma aceita em {perto!r}")
        posicao = _Posicao.ATRIBUTO if trecho["texto"] is None else _Posicao.TEXTO
        yield from [posicao] * trecho[0].count(_LACUNA)
        inicio = trecho.end()


# ---------------------------------------------------------------------------
# Marcação montada
# ---------------------------------------------------------------------------


@final
class Marcado:
    """
    Marcação já montada, que entra noutra sem ser escapada de novo.

    Só ``html`` e ``xml`` a produzem: o construtor recusa qualquer chamada, para que um texto de
    fora não vire marcação por engano.
    """

    __slots__ = ("_linguagem", "_texto")

    _linguagem: _Linguagem
    _texto: str

    def __init__(self) -> None:
        """
        Recusa a criação direta.

        Raises:
            TypeError: Sempre.
        """
        raise TypeError("um Marcado só sai de html() ou de xml()")

    @classmethod
    def _montar(cls, modelo: Template, linguagem: _Linguagem) -> Self:
        """
        Monta a marcação de uma t-string.

        Args:
            modelo (Template): A t-string.
            linguagem (_Linguagem): A linguagem do resultado.

        Returns:
            Self: A marcação, com cada valor escapado.

        Raises:
            TypeError: Se o tipo de um valor não for aceito na posição dele.
            ValueError: Se a marcação não couber na gramática, ou se um valor tiver caractere
                recusado.
        """
        # A gramática é conferida inteira antes de qualquer valor ser escrito.
        posicoes = list(_posicoes(modelo.strings, linguagem))
        valores = [
            _escrever(interpolacao, posicao, linguagem)
            for interpolacao, posicao in zip(modelo.interpolations, posicoes, strict=True)
        ]
        marcado = object.__new__(cls)
        marcado._linguagem = linguagem
        # Há sempre uma parte fixa a mais que valores.
        marcado._texto = "".join(
            fixo + valor for fixo, valor in zip(modelo.strings, [*valores, ""], strict=True)
        )
        return marcado

    def __str__(self) -> str:
        """
        Devolve a marcação.

        Returns:
            str: O texto, pronto para ser gravado.
        """
        return self._texto


def _escrever(interpolacao: Interpolation[object], posicao: _Posicao, linguagem: _Linguagem) -> str:
    """
    Escreve um valor na posição dele.

    Args:
        interpolacao (Interpolation[object]): O valor, com a expressão que o produziu.
        posicao (_Posicao): Onde ele entra.
        linguagem (_Linguagem): A linguagem da marcação em volta.

    Returns:
        str: O valor escapado, ou a marcação já montada, como está.

    Raises:
        TypeError: Se o tipo não for aceito nessa posição, ou se houver conversão ou formato.
        ValueError: Se um texto tiver caractere recusado.
    """
    onde = f"valor de {interpolacao.expression}"
    # A conversão e o formato não fazem parte do valor: ignorá-los mudaria o que foi pedido.
    if interpolacao.conversion is not None or interpolacao.format_spec:
        raise TypeError(f"{onde}: conversão e formato não são aceitos")
    valor = interpolacao.value
    # bool é subclasse de int em Python: True sairia como texto na página.
    if isinstance(valor, int) and not isinstance(valor, bool):
        return str(valor)
    if isinstance(valor, str):
        if _CARACTERE_RECUSADO.search(valor):
            raise ValueError(f"{onde}: tem caractere recusado")
        return escape(valor, quote=True)
    # As aspas de uma marcação montada fechariam o atributo.
    if posicao is _Posicao.ATRIBUTO and isinstance(valor, list | Marcado):
        raise TypeError(f"{onde}: marcação montada não entra em atributo")
    textos: list[str] = []
    for montado in valor if isinstance(valor, list) else [valor]:
        if not isinstance(montado, Marcado):
            raise TypeError(f"{onde}: o tipo {type(valor).__name__} não é aceito")
        if montado._linguagem is not linguagem:
            raise TypeError(f"{onde}: marcação de outra linguagem")
        textos.append(str(montado))
    return "".join(textos)


# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------


def html(modelo: Template) -> Marcado:
    """
    Monta HTML, ou o SVG de uma página, a partir de uma t-string.

    Args:
        modelo (Template): A t-string, com valores só em texto ou em atributo entre aspas duplas.

    Returns:
        Marcado: A marcação, com cada valor escapado.

    Raises:
        TypeError: Se o tipo de um valor não for aceito na posição dele.
        ValueError: Se a marcação não couber na gramática, ou se um valor tiver caractere recusado.
    """
    return Marcado._montar(modelo, _Linguagem.HTML)


def xml(modelo: Template) -> Marcado:
    """
    Monta XML a partir de uma t-string.

    Args:
        modelo (Template): A t-string, com valores só em texto ou em atributo entre aspas duplas.

    Returns:
        Marcado: A marcação, com cada valor escapado.

    Raises:
        TypeError: Se o tipo de um valor não for aceito na posição dele.
        ValueError: Se a marcação não couber na gramática, ou se um valor tiver caractere recusado.
    """
    return Marcado._montar(modelo, _Linguagem.XML)

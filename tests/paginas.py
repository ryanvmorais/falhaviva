"""
O que os testes das páginas usam: um site de exemplo, modelos e a leitura do HTML montado.

A leitura falha com marca que não fecha, e por isso todo teste que a usa também confere isso.
"""

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, date, datetime
from html.parser import HTMLParser
from types import MappingProxyType
from typing import Final, override

from falhaviva.modelo import Item, Modelo
from falhaviva.paginas.estaticos import Estaticos
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import carregar_interface
from falhaviva.paginas.leitura import ler_modelo
from falhaviva.paginas.moldura import Site
from tests.construtores import modelo_gravado, textos_do_verbete, verbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Os textos versionados, nos dois idiomas.
INTERFACES = carregar_interface()

# Os nomes que a moldura procura; o conteúdo não aparece na página.
_ARQUIVOS: Mapping[str, bytes] = MappingProxyType(
    {
        "estilo.css": b"",
        "preparo.js": b"",
        "painel.js": b"",
        "medicao.js": b"",
        "menu.js": b"",
        "icone.svg": b"",
        "previa-pt.png": b"",
        "previa-en.png": b"",
        "fontes/archivo.woff2": b"",
        "fontes/spline-sans-mono.woff2": b"",
    }
)

# Os dois idiomas, sem medição; e o mesmo site com um idioma só.
SITE = Site(
    INTERFACES,
    date(2026, 11, 27),
    datetime(2026, 11, 30, 9, 8, 7, 654_000, tzinfo=UTC),
    Estaticos(_ARQUIVOS, "abc"),
)
SO_PORTUGUES = replace(SITE, interfaces={Idioma.PT: INTERFACES[Idioma.PT]})

# Os elementos sem marca de fechamento que as páginas usam.
_SEM_FECHAMENTO: Final = frozenset({"meta", "link", "path", "br"})


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------


def verbete_nos_dois_idiomas(codigo: str) -> dict[str, object]:
    """
    Monta um verbete cujos textos dizem o código e o idioma.

    Args:
        codigo (str): O código.

    Returns:
        dict[str, object]: O verbete.
    """
    return verbete(
        codigo=codigo,
        **{
            idioma.value: textos_do_verbete(
                nome=f"{codigo} {idioma}",
                o_que_e=f"{codigo} é {idioma}",
                o_que_permite=f"{codigo} permite {idioma}",
                como_evitar=f"{codigo} evitar {idioma}",
            )
            for idioma in Idioma
        },
    )


def montar_modelo(*itens: object, **campos: object) -> Modelo:
    """
    Monta um modelo com os verbetes ``exemplo`` e ``outro`` nos dois idiomas.

    Args:
        *itens (object): Os itens.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        Modelo: O modelo, lido como a geração o lê.
    """
    glossario = [verbete_nos_dois_idiomas("exemplo"), verbete_nos_dois_idiomas("outro")]
    return ler_modelo(modelo_gravado(*itens, **({"glossario": glossario} | campos)))


def item_da_cve(modelo: Modelo, cve: str) -> Item:
    """
    Procura um item de um modelo.

    Args:
        modelo (Modelo): O modelo.
        cve (str): A CVE.

    Returns:
        Item: O item.
    """
    [item] = [item for item in modelo.itens if item.cve == cve]
    return item


# ---------------------------------------------------------------------------
# Leitura do HTML
# ---------------------------------------------------------------------------


class Elemento:
    """
    Um elemento lido de uma página.

    Attributes:
        marca (str): O nome da marca.
        atributos (dict[str, str | None]): Os atributos.
        em_volta (tuple[Elemento, ...]): Os elementos em volta, do de fora ao de dentro.
        texto (str): O texto dele e do que está dentro.
    """

    def __init__(
        self, marca: str, atributos: dict[str, str | None], em_volta: tuple[Elemento, ...]
    ) -> None:
        """
        Guarda a abertura da marca.

        Args:
            marca (str): O nome da marca.
            atributos (dict[str, str | None]): Os atributos.
            em_volta (tuple[Elemento, ...]): Os elementos em volta.
        """
        self.marca = marca
        self.atributos = atributos
        self.em_volta = em_volta
        self.texto = ""

    @property
    def classes(self) -> frozenset[str]:
        """
        As classes do elemento.

        Returns:
            frozenset[str]: Os nomes.
        """
        return frozenset((self.atributos.get("class") or "").split())

    @property
    def dentro_de(self) -> tuple[str, ...]:
        """
        As marcas em volta.

        Returns:
            tuple[str, ...]: Os nomes, da de fora à de dentro.
        """
        return tuple(elemento.marca for elemento in self.em_volta)


class _Leitor(HTMLParser):
    """
    Lê os elementos de uma página e recusa marca que não fecha.

    Attributes:
        elementos (list[Elemento]): Os elementos, na ordem.
        abertos (list[Elemento]): Os que ainda não fecharam.
    """

    def __init__(self) -> None:
        """Começa sem nenhum elemento."""
        super().__init__()
        self.elementos: list[Elemento] = []
        self.abertos: list[Elemento] = []

    @override
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        elemento = Elemento(tag, dict(attrs), tuple(self.abertos))
        self.elementos.append(elemento)
        if tag not in _SEM_FECHAMENTO:
            self.abertos.append(elemento)

    @override
    def handle_endtag(self, tag: str) -> None:
        if tag not in _SEM_FECHAMENTO:
            assert self.abertos.pop().marca == tag

    @override
    def handle_data(self, data: str) -> None:
        for aberto in self.abertos:
            aberto.texto += data


def ler(pagina: object) -> list[Elemento]:
    """
    Lê os elementos de uma marcação.

    Args:
        pagina (object): A marcação, montada ou em texto.

    Returns:
        list[Elemento]: Os elementos, na ordem.
    """
    leitor = _Leitor()
    leitor.feed(str(pagina))
    leitor.close()
    assert leitor.abertos == []
    return leitor.elementos


def com_classe(elementos: list[Elemento], classe: str) -> list[Elemento]:
    """
    Separa os elementos de uma classe.

    Args:
        elementos (list[Elemento]): Os elementos.
        classe (str): A classe.

    Returns:
        list[Elemento]: Os que a têm, na ordem.
    """
    return [elemento for elemento in elementos if classe in elemento.classes]


def dentro(elementos: list[Elemento], de: Elemento) -> list[Elemento]:
    """
    Separa o que está dentro de um elemento.

    Args:
        elementos (list[Elemento]): Os elementos.
        de (Elemento): O de fora.

    Returns:
        list[Elemento]: Os de dentro, na ordem.
    """
    return [elemento for elemento in elementos if de in elemento.em_volta]


def conferir_nova_aba(elementos: list[Elemento], aviso: str) -> int:
    """
    Confere que cada ligação para outro site abre outra aba e avisa o leitor de tela.

    As do próprio site abrem na mesma aba.

    Args:
        elementos (list[Elemento]): Os elementos de uma página ou de um trecho.
        aviso (str): O aviso do idioma, sem os parênteses.

    Returns:
        int: Quantas ligações vão para outro site.
    """
    de_fora = 0
    for ligacao in (e for e in elementos if e.marca == "a"):
        atributos = ligacao.atributos
        aba = (atributos.get("target"), atributos.get("rel"))
        if not str(atributos.get("href")).startswith("https://"):
            assert aba == (None, None)
            continue
        de_fora += 1
        assert aba == ("_blank", "noopener")
        # O aviso é o fim do nome da ligação, e só o leitor de tela o lê.
        ultimo = dentro(elementos, ligacao)[-1]
        assert (ultimo.marca, ultimo.classes, ultimo.texto) == (
            "span",
            frozenset({"so-para-leitor"}),
            f"\xa0({aviso})",
        )
        assert ligacao.texto.endswith(ultimo.texto)
    return de_fora

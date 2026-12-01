"""
Testes do contrato entre os scripts e as páginas: o que um procura, a outra tem.

Os scripts são lidos como texto, e as páginas, montadas dos textos versionados. O que os núcleos
calculam é testado pelo ``node --test``, em ``tests/js``. Isolamento: nada é gravado nem usa a rede.
"""

import re

import pytest

from falhaviva.paginas.estaticos import PASTA
from falhaviva.paginas.glossario import montar_glossario
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.inicio import montar_inicial
from falhaviva.paginas.lista import montar_lista
from falhaviva.paginas.moldura import emoldurar
from tests.construtores import item_do_modelo
from tests.paginas import SITE, Elemento, ler, montar_modelo

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_PREPARO, _ESCOLHA, _PAINEL = (
    (PASTA / nome).read_text(encoding="utf-8") for nome in ("preparo.js", "escolha.js", "painel.js")
)

# O que painel.js procura em todas as páginas, só na inicial e só na lista, pelas seções dele.
_SECOES = re.split(r"^// (?:INICIAL|LISTA COMPLETA|ÂNCORA)$", _PAINEL, flags=re.MULTILINE)

# Posto no `<html>` pelo script, e por isso em nenhuma página.
_DO_SCRIPT = "data-escolha"

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _atributos_do_script(texto: str) -> set[str]:
    """
    Lista os atributos que um trecho de script lê.

    Args:
        texto (str): O trecho.

    Returns:
        set[str]: Os nomes, na forma em que estão na página.
    """
    nomes = re.findall(r"\[(data-[a-z-]+)\]", texto)
    nomes += [f"data-{nome}" for nome in re.findall(r"(?:dataset|formas)\.([a-z]+)", texto)]
    return set(nomes) - {_DO_SCRIPT}


def _classes_do_script(texto: str) -> set[str]:
    """
    Lista as classes que um trecho de script procura.

    Args:
        texto (str): O trecho.

    Returns:
        set[str]: Os nomes.
    """
    seletores = re.findall(r'querySelector(?:All)?\("([^"]+)"\)', texto)
    return {classe for seletor in seletores for classe in re.findall(r"\.([a-z-]+)", seletor)}


def _pagina(nome: str, idioma: Idioma) -> list[Elemento]:
    """
    Monta uma página com um item de cada semana e de antes delas, e lê os elementos.

    Args:
        nome (str): ``inicial``, ``lista`` ou ``glossario``.
        idioma (Idioma): O idioma.

    Returns:
        list[Elemento]: Os elementos, na ordem.
    """
    montar = {"inicial": montar_inicial, "lista": montar_lista, "glossario": montar_glossario}
    modelo = montar_modelo(
        item_do_modelo(), item_do_modelo(cve="CVE-2026-10009", entrada="2026-01-15")
    )
    return ler(emoldurar(SITE, montar[nome](modelo, SITE, idioma)))


def _atributos(elementos: list[Elemento]) -> set[str]:
    """
    Lista os atributos de dados de uma página.

    Args:
        elementos (list[Elemento]): Os elementos.

    Returns:
        set[str]: Os nomes.
    """
    return {nome for e in elementos for nome in e.atributos if nome.startswith("data-")}


def _classes(elementos: list[Elemento]) -> set[str]:
    """
    Lista as classes de uma página.

    Args:
        elementos (list[Elemento]): Os elementos.

    Returns:
        set[str]: Os nomes.
    """
    return {classe for e in elementos for classe in (e.atributos.get("class") or "").split()}


# ---------------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("idioma", Idioma)
@pytest.mark.parametrize(
    ("nome", "secao", "atributos", "classes"),
    [("inicial", 1, 6, {"da-semana"}), ("lista", 2, 8, {"dobra", "tremor"})],
    ids=["inicial", "lista"],
)
def test_a_pagina_tem_o_que_a_secao_dela_procura(
    nome: str, secao: int, atributos: int, classes: set[str], idioma: Idioma
) -> None:
    assert len(_SECOES) == 4
    procurados = _atributos_do_script(_SECOES[secao])
    # Controle: a seção foi lida inteira.
    assert len(procurados) == atributos
    da_pagina = _pagina(nome, idioma)
    assert procurados - _atributos(da_pagina) == set()
    das_classes = _classes_do_script(_SECOES[secao])
    assert das_classes == classes
    assert das_classes - _classes(da_pagina) == set()


def test_as_paginas_so_tem_o_que_algum_script_le() -> None:
    paginas = [_pagina(nome, Idioma.PT) for nome in ("inicial", "lista", "glossario")]
    nas_paginas = {nome for pagina in paginas for nome in _atributos(pagina)}
    nos_scripts = {
        nome for texto in (_PREPARO, _ESCOLHA, _PAINEL) for nome in _atributos_do_script(texto)
    }
    assert nas_paginas == nos_scripts
    # Controle: o `<html>` é o único lugar do atributo que nenhuma página tem.
    assert re.findall(r"(\w+)\.dataset\.escolha\b", _PREPARO + _PAINEL) == ["raiz"] * 3


def test_o_script_distingue_cada_pagina_por_uma_marca_so_dela() -> None:
    com_contagens, com_faixa = set(), set()
    for nome in ("inicial", "lista", "glossario"):
        elementos = _pagina(nome, Idioma.PT)
        if "data-contagens" in _atributos(elementos):
            com_contagens.add(nome)
        if "faixa" in _classes(elementos):
            com_faixa.add(nome)
    assert (com_contagens, com_faixa) == ({"inicial"}, {"lista"})


def test_os_scripts_nao_falam_com_a_rede_nem_escrevem_html() -> None:
    """A escolha não sai do navegador (RF-05), e nenhum valor vira marca."""
    proibidos = re.compile(
        r"fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|\.cookie|location\.(?!hash\.slice)"
        r"|innerHTML|outerHTML|insertAdjacent|document\.write|createElement|eval|Function\("
    )
    juntos = _PREPARO + _ESCOLHA + _PAINEL
    # Controle: o texto é o dos scripts, e o padrão acha o que procura.
    assert juntos.count("localStorage") >= 2
    assert proibidos.search("x.innerHTML = y")
    assert proibidos.findall(juntos) == []

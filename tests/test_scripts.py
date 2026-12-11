"""
Testes do contrato entre os scripts e as páginas: o que um procura, a outra tem.

Os scripts são lidos como texto, e as páginas, montadas dos textos versionados. O que os núcleos
calculam é testado pelo ``node --test``, em ``tests/js``. Isolamento: nada é gravado nem usa a rede.
"""

import re
from dataclasses import replace

import pytest

from falhaviva.paginas.enderecos import SITE as ENDERECO_DO_SITE
from falhaviva.paginas.estaticos import PASTA
from falhaviva.paginas.glossario import montar_glossario
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.inicio import montar_inicial
from falhaviva.paginas.lista import montar_lista
from falhaviva.paginas.moldura import Site, emoldurar
from falhaviva.paginas.politica import diretivas
from tests.construtores import item_do_modelo
from tests.paginas import SITE, Elemento, ler, montar_modelo

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_PREPARO, _ESCOLHA, _PAINEL, _CONSENTIMENTO, _MEDICAO, _MENU = (
    (PASTA / f"{nome}.js").read_text(encoding="utf-8")
    for nome in ("preparo", "escolha", "painel", "consentimento", "medicao", "menu")
)

# O mesmo site, com medição.
_COM_MEDICAO = replace(SITE, medicao="G-A1B2C3D4E5")

# O que fala com a rede, navega, escreve HTML ou roda texto como código.
_REDE = r"fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource"
_NAVEGACAO = r"location\.(?!hash\.slice|protocol ===|hostname\))"
_MARCAS = r"innerHTML|outerHTML|insertAdjacent|document\.write|eval|Function\("

# O que painel.js procura em todas as páginas, só na inicial e só na lista, pelas seções dele.
_SECOES = re.split(r"^// (?:INICIAL|LISTA COMPLETA|ÂNCORA)$", _PAINEL, flags=re.MULTILINE)

# Lido pelos buscadores, e por nenhum script.
_DOS_BUSCADORES = "data-nosnippet"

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


def _pagina(nome: str, idioma: Idioma, site: Site = SITE) -> list[Elemento]:
    """
    Monta uma página com um item de cada semana e de antes delas, e lê os elementos.

    Args:
        nome (str): ``inicial``, ``lista`` ou ``glossario``.
        idioma (Idioma): O idioma.
        site (Site, optional): O que é igual em todas as páginas. Padrão: o site sem medição.

    Returns:
        list[Elemento]: Os elementos, na ordem.
    """
    montar = {"inicial": montar_inicial, "lista": montar_lista, "glossario": montar_glossario}
    modelo = montar_modelo(
        item_do_modelo(), item_do_modelo(cve="CVE-2026-10009", entrada="2026-01-15")
    )
    return ler(emoldurar(site, montar[nome](modelo, site, idioma)))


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
        nome
        for texto in (_PREPARO, _ESCOLHA, _PAINEL, _MENU)
        for nome in _atributos_do_script(texto)
    }
    assert nas_paginas == nos_scripts | {_DOS_BUSCADORES}
    # Controle: o `<html>` é o único lugar do atributo que nenhuma página tem.
    assert re.findall(r"(\w+)\.dataset\.escolha\b", _PREPARO + _PAINEL) == ["raiz"] * 3


def test_a_marca_do_preparo_traz_o_que_ele_le() -> None:
    lidos = _atributos_do_script(_PREPARO)
    assert lidos == {"data-nomes", "data-coleta"}
    [preparo] = [
        e
        for e in _pagina("inicial", Idioma.PT)
        if e.marca == "script" and str(e.atributos["src"]).endswith("/preparo.js")
    ]
    assert set(preparo.atributos) == lidos | {"src"}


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
    proibidos = re.compile(rf"{_REDE}|{_NAVEGACAO}|{_MARCAS}|\.cookie|createElement")
    juntos = _PREPARO + _ESCOLHA + _PAINEL + _MENU
    # Controle: o texto é o dos scripts, e o padrão acha o que procura.
    assert juntos.count("localStorage") >= 2
    assert "details[data-menu]" in juntos
    assert proibidos.search("x.innerHTML = y")
    assert proibidos.findall(juntos) == []


# ---------------------------------------------------------------------------
# Medição
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("idioma", Idioma)
@pytest.mark.parametrize("nome", ["inicial", "lista", "glossario"])
def test_a_pagina_com_medicao_tem_o_que_o_script_dela_procura(nome: str, idioma: Idioma) -> None:
    procurados = _atributos_do_script(_MEDICAO)
    assert procurados == {"data-medicao", "data-abre-banner", "data-resposta"}
    com = _pagina(nome, idioma, _COM_MEDICAO)
    assert procurados - _atributos(com) == set()
    # Só a medição os traz, menos o das respostas, que a inicial usa com outro sentido.
    so_da_medicao = _atributos(com) - _atributos(_pagina(nome, idioma))
    assert so_da_medicao == procurados - ({"data-resposta"} if nome == "inicial" else set())


def test_o_banner_tem_o_que_o_script_procura_nele() -> None:
    elementos = _pagina("inicial", Idioma.PT, _COM_MEDICAO)
    [banner] = [e for e in elementos if "data-medicao" in e.atributos]
    no_banner = [e for e in elementos if banner.marca in e.dentro_de and "main" not in e.dentro_de]
    respostas = [e.atributos["data-resposta"] for e in no_banner if e.marca == "button"]
    assert respostas == ["recusar", "aceitar", "recusar"]
    # A única resposta que o script compara; qualquer outra vale como recusa.
    assert re.findall(r'dataset\.resposta === "([a-z]+)"', _MEDICAO) == ["aceitar"]
    # O título e o primeiro controle depois do banner, que recebem o foco.
    assert re.findall(r'querySelector\("([a-z0-9 ]+)"\)', _MEDICAO) == ["header a", "h2"]
    assert [e.atributos["tabindex"] for e in no_banner if e.marca == "h2"] == ["-1"]
    depois = elementos[elementos.index(no_banner[-1]) + 1 :]
    primeiro = next(e for e in depois if e.marca in {"a", "button"})
    assert (primeiro.marca, "header" in primeiro.dentro_de) == ("a", True)


def test_a_medicao_so_fala_com_o_host_da_politica() -> None:
    juntos = _CONSENTIMENTO + _MEDICAO
    proibidos = re.compile(rf"{_REDE}|{_NAVEGACAO}|{_MARCAS}")
    # Controle: o padrão acha o que procura, e o texto tem o que é liberado aqui.
    assert proibidos.search("location.assign(x)")
    assert "location.protocol ===" in juntos
    assert "location.hostname)" in juntos
    assert proibidos.findall(juntos) == []
    assert re.findall(r"createElement\((.*?)\)", juntos) == ['"script"']
    [host] = re.findall(r"https?://[^/\"`]+", juntos)
    assert host in diretivas(medicao=True)["script-src"]
    assert host not in diretivas(medicao=False)["script-src"]


def test_o_dominio_da_resposta_e_o_do_site() -> None:
    [dominio] = re.findall(r'^const DOMINIO = "(.+)";$', _CONSENTIMENTO, flags=re.MULTILINE)
    assert dominio.startswith(".")
    assert ENDERECO_DO_SITE.endswith(dominio)


def test_a_escolha_de_tecnologias_fica_fora_da_medicao() -> None:
    """A escolha não sai do navegador (RF-05)."""
    assert "falhaviva-escolha" in _ESCOLHA
    assert re.findall(r"falhaviva-escolha|escolha\.js|tecnologia", _CONSENTIMENTO + _MEDICAO) == []

"""
Testes da comparação do site gerado com o que está no ar.

Cada recusa tem ao lado o mesmo caso na forma aceita. Isolamento: o mapa gerado fica no ``tmp_path``
do teste, e o do ar é o que a visita falsa devolve; a ida até o servidor falso é testada nos
comandos.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.publicacao.comparacao import Comparacao, comparar, ler_mapa
from falhaviva.rede import ErroDeVisita, Visita

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_SITE = "https://falhaviva.ryanmorais.com.br"


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _pt(numero: int) -> str:
    """
    Dá o caminho da página em português de uma falha.

    Args:
        numero (int): O que distingue a falha.

    Returns:
        str: O caminho.
    """
    return f"/falhas/CVE-2026-{10_000 + numero}/"


def _en(numero: int) -> str:
    """
    Dá o caminho da página em inglês de uma falha.

    Args:
        numero (int): O que distingue a falha.

    Returns:
        str: O caminho.
    """
    return f"/en/flaws/CVE-2026-{10_000 + numero}/"


def _mapa(*caminhos: str) -> bytes:
    """
    Monta um mapa do site, como o projeto o publica.

    Args:
        *caminhos (str): O caminho de cada página.

    Returns:
        bytes: O mapa, com as páginas na ordem dada.
    """
    paginas = "".join(f"<url><loc>{_SITE}{caminho}</loc></url>" for caminho in caminhos)
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{paginas}</urlset>\n'
    ).encode()


def _com_loc(loc: str) -> bytes:
    """
    Monta um mapa com duas falhas e um endereço qualquer.

    Args:
        loc (str): O que vai no ``<loc>``, sem escape.

    Returns:
        bytes: O mapa.
    """
    entrada = f"<url><loc>{loc}</loc></url></urlset>".encode()
    return _mapa(_pt(1), _pt(2)).replace(b"</urlset>", entrada)


class _NoAr:
    """
    Um site no ar que dá sempre a mesma resposta.

    Attributes:
        pedidos (list[str]): O caminho de cada visita.
    """

    def __init__(self, corpo: bytes, status: int = 200) -> None:
        """
        Guarda a resposta.

        Args:
            corpo (bytes): O corpo.
            status (int, optional): O código. Padrão: 200.
        """
        self.pedidos: list[str] = []
        self._visita = Visita(status, {}, corpo)

    def __call__(self, caminho: str) -> Visita:
        """
        Anota o pedido e responde.

        Args:
            caminho (str): O caminho pedido.

        Returns:
            Visita: A resposta.
        """
        self.pedidos.append(caminho)
        return self._visita


@pytest.fixture
def gerar(tmp_path: Path) -> Callable[..., Path]:
    """
    Dá como gravar o mapa do site gerado.

    Args:
        tmp_path (Path): A pasta do teste.

    Returns:
        Callable[..., Path]: Recebe os caminhos e devolve a pasta do site.
    """

    def gravar(*caminhos: str) -> Path:
        """Grava o mapa na pasta do site."""
        (tmp_path / "sitemap.xml").write_bytes(_mapa(*caminhos))
        return tmp_path

    return gravar


def _recusar(site: Path, visitar: Callable[[str], Visita]) -> str:
    """
    Compara e espera a falha.

    Args:
        site (Path): A pasta do site gerado.
        visitar (Callable[[str], Visita]): A visita ao site no ar.

    Returns:
        str: A mensagem, sem a etapa.
    """
    with pytest.raises(ErroDeColeta) as falha:
        comparar(site, visitar)
    assert falha.value.etapa is Etapa.COMPARACAO
    return falha.value.mensagem


# ---------------------------------------------------------------------------
# Limite
# ---------------------------------------------------------------------------


def test_nada_some(gerar: Callable[..., Path]) -> None:
    """Uma página nova no gerado não é diferença."""
    no_ar = _NoAr(_mapa("/", "/falhas/", _pt(1), _pt(2)))
    assert comparar(gerar("/", _pt(3), _pt(2), _pt(1)), no_ar) == Comparacao(2, ())
    assert no_ar.pedidos == ["/sitemap.xml"]


def test_cinco_paginas_que_somem_passam_e_sao_ditas(gerar: Callable[..., Path]) -> None:
    """Na ordem do mapa no ar, que não é a dos números."""
    no_ar = _NoAr(_mapa(_pt(6), _pt(4), _pt(5), _en(3), _pt(2), _pt(1)))
    assert comparar(gerar(_pt(6), _pt(7)), no_ar) == Comparacao(
        6, (_pt(4), _pt(5), _en(3), _pt(2), _pt(1))
    )


def test_seis_paginas_que_somem_sao_recusadas_e_ditas(gerar: Callable[..., Path]) -> None:
    no_ar = _NoAr(_mapa(_pt(7), _pt(4), _pt(5), _en(3), _pt(2), _pt(1), _pt(6)))
    assert _recusar(gerar(_pt(7)), no_ar) == (
        "6 páginas de falha deixariam de existir, e o limite é 5:\n"
        "- /falhas/CVE-2026-10004/\n"
        "- /falhas/CVE-2026-10005/\n"
        "- /en/flaws/CVE-2026-10003/\n"
        "- /falhas/CVE-2026-10002/\n"
        "- /falhas/CVE-2026-10001/\n"
        "- /falhas/CVE-2026-10006/"
    )


def test_o_idioma_que_some_e_recusado(gerar: Callable[..., Path]) -> None:
    """Nenhuma CVE some: todas continuam em português."""
    pt, en = [_pt(n) for n in range(6)], [_en(n) for n in range(6)]
    no_ar = _NoAr(_mapa(*pt, *en))
    assert _recusar(gerar(*pt), no_ar).splitlines()[1:] == [f"- {caminho}" for caminho in en]
    assert comparar(gerar(*pt, *en), no_ar) == Comparacao(12, ())


def test_a_pagina_repetida_conta_uma_vez(gerar: Callable[..., Path]) -> None:
    no_ar = _NoAr(_mapa(_pt(1), *[_pt(2)] * 6))
    assert comparar(gerar(_pt(1)), no_ar) == Comparacao(2, (_pt(2),))


# ---------------------------------------------------------------------------
# Mapa no ar que não serve
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("status", [201, 204, 206, 301, 307, 403, 404, 500, 503])
def test_o_mapa_com_outro_codigo_e_recusado(status: int, gerar: Callable[..., Path]) -> None:
    """O corpo é o mesmo que passa com 200."""
    site, corpo = gerar(_pt(1)), _mapa(_pt(1))
    no_ar = _NoAr(corpo, status)
    assert _recusar(site, no_ar) == f"o mapa no ar não pode ser lido: a resposta foi {status}"
    assert no_ar.pedidos == ["/sitemap.xml"]
    assert comparar(site, _NoAr(corpo)) == Comparacao(1, ())


def test_a_visita_que_falha_e_recusada(gerar: Callable[..., Path]) -> None:
    """Uma vez: a comparação não insiste."""
    pedidos: list[str] = []

    def falhar(caminho: str) -> Visita:
        """Anota o pedido e falha."""
        pedidos.append(caminho)
        raise ErroDeVisita("o tempo esgotou")

    assert _recusar(gerar(_pt(1)), falhar) == "o mapa no ar não pode ser lido: o tempo esgotou"
    assert pedidos == ["/sitemap.xml"]


@pytest.mark.parametrize(
    "caminhos",
    [
        pytest.param([], id="vazio"),
        pytest.param(["/", "/falhas/", "/glossario/", "/en/flaws/"], id="so-as-fixas"),
    ],
)
def test_o_mapa_no_ar_sem_falha_e_recusado(caminhos: list[str], gerar: Callable[..., Path]) -> None:
    site = gerar(_pt(1))
    mensagem = _recusar(site, _NoAr(_mapa(*caminhos)))
    assert mensagem == "o mapa no ar não tem nenhuma página de falha"
    assert comparar(site, _NoAr(_mapa(*caminhos, _pt(1)))) == Comparacao(1, ())


@pytest.mark.parametrize(
    "corpo",
    [
        pytest.param(b"", id="nada"),
        pytest.param(_mapa(_pt(1)).removesuffix(b"</urlset>\n"), id="cortado"),
        pytest.param(_mapa(_pt(1)) + b"<url>", id="sobra"),
        pytest.param(_mapa(_pt(1)).replace(b"</urlset>", b"</html>"), id="outro-documento"),
    ],
)
def test_o_mapa_no_ar_incompleto_e_recusado(corpo: bytes, gerar: Callable[..., Path]) -> None:
    assert _recusar(gerar(_pt(1)), _NoAr(corpo)) == "o mapa no ar não está inteiro"


@pytest.mark.parametrize("fim", [b"", b"\n", b"\r\n \n"])
def test_o_espaco_do_fim_nao_importa(fim: bytes, gerar: Callable[..., Path]) -> None:
    corpo = _mapa(_pt(1)).rstrip() + fim
    assert comparar(gerar(_pt(1)), _NoAr(corpo)) == Comparacao(1, ())


# ---------------------------------------------------------------------------
# Mapa gerado que não serve
# ---------------------------------------------------------------------------


def test_o_mapa_gerado_ausente_e_recusado_antes_da_rede(tmp_path: Path) -> None:
    no_ar = _NoAr(_mapa(_pt(1)))
    mensagem = _recusar(tmp_path, no_ar)
    assert mensagem == "o mapa gerado não pode ser lido: No such file or directory"
    assert no_ar.pedidos == []


def test_o_mapa_gerado_sem_falha_e_recusado(gerar: Callable[..., Path]) -> None:
    """Com uma página só no ar, o limite sozinho deixaria passar."""
    no_ar = _NoAr(_mapa(_pt(1)))
    assert _recusar(gerar("/"), no_ar) == "o mapa gerado não tem nenhuma página de falha"
    assert no_ar.pedidos == []


def test_o_mapa_gerado_incompleto_e_recusado(tmp_path: Path) -> None:
    (tmp_path / "sitemap.xml").write_bytes(_mapa(_pt(1), _pt(2)).removesuffix(b"</urlset>\n"))
    assert _recusar(tmp_path, _NoAr(_mapa(_pt(1)))) == "o mapa gerado não está inteiro"


# ---------------------------------------------------------------------------
# Forma fechada
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("idioma", "caminho"),
    [
        pytest.param("pt", "/falhas/CVE-2026-1234/", id="pt"),
        pytest.param("en", "/en/flaws/CVE-2026-1234/", id="en"),
        pytest.param("pt", "/falhas/CVE-1999-1234567890123456789/", id="sequencia-longa"),
    ],
)
def test_a_pagina_de_falha_e_lida(idioma: str, caminho: str) -> None:
    assert ler_mapa(_mapa(caminho), idioma) == (caminho,)


@pytest.mark.parametrize(
    "loc",
    [
        pytest.param("/falhas/CVE-2026-20001/", id="sem-dominio"),
        pytest.param("CVE-2026-20001", id="so-a-cve"),
        pytest.param("CVE-2026-20001/", id="cve-e-barra"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001", id="sem-barra"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001//", id="duas-barras"),
        pytest.param(f"{_SITE}/falhas//CVE-2026-20001/", id="barra-dupla"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001/index.html", id="arquivo"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001/?a=1", id="consulta"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001/#a", id="ancora"),
        pytest.param(f"{_SITE}/falhas/cve-2026-20001/", id="minusculas"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-201/", id="sequencia-curta"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-2000\uff11/", id="digito-de-outro-alfabeto"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001/::error::texto", id="comando"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001/\n::error::texto", id="quebra"),
        pytest.param(f" {_SITE}/falhas/CVE-2026-20001/", id="espaco-antes"),
        pytest.param(f"{_SITE}/falhas/CVE-2026-20001/ ", id="espaco-depois"),
        pytest.param(f"{_SITE}/outras/CVE-2026-20001/", id="outra-pasta"),
        pytest.param(f"{_SITE}/en/falhas/CVE-2026-20001/", id="idiomas-misturados"),
        pytest.param(f"{_SITE}/CVE-2026-20001/", id="na-raiz"),
        pytest.param(f"{_SITE}.exemplo.com/falhas/CVE-2026-20001/", id="outro-dominio"),
        pytest.param(f"http{_SITE.removeprefix('https')}/falhas/CVE-2026-20001/", id="http"),
        pytest.param(f"{_SITE}:8443/falhas/CVE-2026-20001/", id="porta"),
        pytest.param(f"{_SITE}/falhas/<b>CVE-2026-20001</b>/", id="marcacao"),
    ],
)
def test_o_endereco_fora_da_forma_e_ignorado(loc: str, gerar: Callable[..., Path]) -> None:
    """A única que some é a do vizinho na forma, no mesmo mapa."""
    assert comparar(gerar(_pt(1)), _NoAr(_com_loc(loc))) == Comparacao(2, (_pt(2),))


def test_o_endereco_na_forma_entra_na_comparacao(gerar: Callable[..., Path]) -> None:
    """O controle do teste acima: a mesma montagem, com o endereço certo."""
    no_ar = _NoAr(_com_loc(f"{_SITE}/falhas/CVE-2026-20001/"))
    assert comparar(gerar(_pt(1)), no_ar) == Comparacao(3, (_pt(2), "/falhas/CVE-2026-20001/"))


def test_o_que_esta_fora_do_loc_e_ignorado() -> None:
    """Nem um comentário nem outro elemento põem uma página no mapa."""
    de_fora = f"<!-- {_SITE}{_pt(2)} --><lastmod>{_SITE}{_pt(3)}</lastmod>".encode()
    corpo = _mapa(_pt(1)).replace(b"</urlset>", de_fora + b"</urlset>")
    assert ler_mapa(corpo, "no ar") == (_pt(1),)


def test_o_endereco_hostil_nao_aparece_na_falha(gerar: Callable[..., Path]) -> None:
    """A falha lista as páginas conferidas e mais nada."""
    hostil = "<url><loc>https://exemplo.com/\n::error::texto</loc></url><url><loc>\xff</loc></url>"
    corpo = _mapa(*(_pt(n) for n in range(7))).replace(
        b"</urlset>", hostil.encode("latin-1") + b"</urlset>"
    )
    mensagem = _recusar(gerar(_pt(0)), _NoAr(corpo))
    assert mensagem.splitlines()[1:] == [f"- {_pt(n)}" for n in range(1, 7)]
    assert "error" not in mensagem

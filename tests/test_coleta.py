"""
Testes do encadeamento da coleta.

Isolamento: uma fonte falsa, que devolve respostas montadas e anota cada consulta; os textos são
montados à mão, e o momento da coleta é fixo.
"""

from datetime import UTC, date, datetime

import pytest

from falhaviva.classificacao import Motivo
from falhaviva.coleta import coletar
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.explicacao import Acao
from falhaviva.ghsa import Faixa, Pacote
from falhaviva.modelo import Catalogo, Item
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import Resumo, Textos, TextosDoVerbete, Verbete
from tests.construtores import aviso_ghsa, catalogo_kev, em_bytes, faixa_ghsa, item_kev

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_AGORA = datetime(2026, 11, 30, 9, 8, 7, tzinfo=UTC)

# O tipo e o resumo do item_kev(), um verbete que ninguém usa e dois resumos a apontar: o de um item
# que não atinge quem programa e o de uma CVE de fora do período.
_VERBETE = Verbete("desserializacao", ("CWE-502",), TextosDoVerbete("a", "b", "c", "d"))
_RESUMO = Resumo("df4bef4bd77886a1", maliciosa=False, texto="O resumo.")
_TEXTOS = Textos(
    (Verbete("caminho", ("CWE-22",), TextosDoVerbete("a", "b", "c", "d")), _VERBETE),
    frozenset({"CWE-19"}),
    {"CVE-2020-0001": _RESUMO, "CVE-2026-10001": _RESUMO, "CVE-2026-10002": _RESUMO},
)
_SEM_TEXTOS = Textos((), frozenset(), {})


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


class _Fonte:
    """
    Uma fonte falsa.

    Attributes:
        consultas (list[str]): O que foi pedido, na ordem.
    """

    def __init__(
        self, catalogo: bytes, avisos: dict[str, bytes | ErroDeColeta] | None = None
    ) -> None:
        """
        Guarda as respostas.

        Args:
            catalogo (bytes): A resposta do catálogo.
            avisos (dict[str, bytes | ErroDeColeta] | None, optional): A resposta ou a falha de
                cada CVE; a que não está aqui não tem aviso. Padrão: ``None``, nenhuma.
        """
        self.consultas: list[str] = []
        self._catalogo = catalogo
        self._avisos = avisos or {}

    def baixar_catalogo(self) -> bytes:
        """
        Devolve o catálogo.

        Returns:
            bytes: A resposta.
        """
        self.consultas.append("catálogo")
        return self._catalogo

    def baixar_avisos(self, cve: str) -> bytes:
        """
        Devolve os avisos de uma CVE.

        Args:
            cve (str): A CVE.

        Returns:
            bytes: A resposta.

        Raises:
            ErroDeColeta: Se a resposta da CVE for uma falha.
        """
        self.consultas.append(cve)
        resposta = self._avisos.get(cve, b"[]")
        if isinstance(resposta, ErroDeColeta):
            raise resposta
        return resposta


def _catalogo(quantidade: int) -> bytes:
    """
    Monta um catálogo com itens do período e um anterior a ele.

    Args:
        quantidade (int): Quantos itens do período.

    Returns:
        bytes: A resposta.
    """
    antigo = item_kev(cveID="CVE-2020-0001", dateAdded="2025-11-30")
    itens = [item_kev(cveID=f"CVE-2026-{20_000 + numero}") for numero in range(quantidade)]
    return catalogo_kev(antigo, *itens)


# ---------------------------------------------------------------------------
# Fluxo
# ---------------------------------------------------------------------------


def test_o_fluxo_inteiro() -> None:
    fonte = _Fonte(
        catalogo_kev(
            item_kev(cveID="CVE-2026-10002", dateAdded="2026-11-26", vendorProject="Cisco"),
            item_kev(),
            item_kev(
                cveID="CVE-2026-10003",
                dateAdded="2026-11-25",
                vendorProject="Drupal",
                product="Core",
                cwes=["CWE-19", "CWE-999"],
            ),
            item_kev(
                cveID="CVE-2026-10004",
                dateAdded="2026-11-24",
                vendorProject="Ninguém",
                product="Coisa",
            ),
            item_kev(cveID="CVE-2020-0001", dateAdded="2025-11-30"),
        ),
        {"CVE-2026-10001": em_bytes([aviso_ghsa(vulnerabilities=[faixa_ghsa("julia")])])},
    )
    coleta = coletar(fonte, _TEXTOS, lambda: _AGORA)

    modelo = coleta.modelo
    assert modelo.coletado_em == _AGORA
    assert modelo.cobertura_desde == date(2025, 12, 1)
    assert modelo.catalogo == Catalogo(
        "2026.11.27", datetime(2026, 11, 27, 18, 3, 12, 573300, tzinfo=UTC)
    )
    com_pacote, excluido, do_mapa, a_conferir = modelo.itens
    assert com_pacote == Item(
        cve="CVE-2026-10001",
        entrada=date(2026, 11, 27),
        fabricante="Exemplo",
        produto="Servidor",
        nome="Exemplo Servidor Deserialization Vulnerability",
        descricao="Exemplo Servidor contains a vulnerability.",
        cwes=("CWE-502",),
        ransomware=False,
        links=(
            "https://example.com/aviso",
            "https://nvd.nist.gov/vuln/detail/CVE-2026-10001",
        ),
        avisos=("https://github.com/advisories/GHSA-jfh8-c2jp-5v3q",),
        motivos=(Motivo.PACOTE,),
        tecnologias=(Tecnologia.OUTRAS,),
        pacotes=(Pacote("julia", "exemplo", (Faixa("< 1.2.3", "1.2.3"),)),),
        tipos=("desserializacao",),
        resumo="O resumo.",
        acao=Acao.ATUALIZAR,
        sem_suporte=False,
    )
    assert (excluido.cve, excluido.motivos) == ("CVE-2026-10002", ())
    # Tem CWE com verbete e resumo: o que falta é atingir quem programa.
    assert (excluido.tipos, excluido.resumo, excluido.acao) == ((), None, None)
    assert (do_mapa.cve, do_mapa.motivos, do_mapa.tecnologias) == (
        "CVE-2026-10003",
        (Motivo.MAPA,),
        (Tecnologia.PHP,),
    )
    assert (do_mapa.tipos, do_mapa.resumo, do_mapa.acao) == ((), None, Acao.AVISO)
    assert modelo.glossario == (_VERBETE,)
    assert (a_conferir.cve, a_conferir.motivos) == ("CVE-2026-10004", ())

    pendencias = coleta.pendencias
    assert [item.cve for item in pendencias.a_conferir] == ["CVE-2026-10004"]
    assert pendencias.ecossistemas_desconhecidos == ("julia",)
    sem_uso = {regra.fabricante for regra in pendencias.regras_sem_uso}
    assert "Zyxel" in sem_uso
    assert not sem_uso & {"Cisco", "Drupal"}

    de_texto = coleta.pendencias_de_texto
    assert [item.cve for item in de_texto.a_explicar] == ["CVE-2026-10003"]
    assert de_texto.a_rever == ()
    assert de_texto.cwes_sem_decisao == ("CWE-999",)
    assert de_texto.resumos_sem_item == ("CVE-2020-0001", "CVE-2026-10002")


def test_o_resumo_de_outra_descricao_nao_vai_ao_modelo_e_fica_a_rever() -> None:
    fonte = _Fonte(
        catalogo_kev(item_kev(shortDescription="Outra.")),
        {"CVE-2026-10001": em_bytes([aviso_ghsa()])},
    )
    coleta = coletar(fonte, _TEXTOS, lambda: _AGORA)
    (item,) = coleta.modelo.itens
    assert (item.tipos, item.resumo, item.acao) == (("desserializacao",), None, Acao.ATUALIZAR)
    assert [pendente.cve for pendente in coleta.pendencias_de_texto.a_rever] == ["CVE-2026-10001"]


@pytest.mark.parametrize(
    ("textos", "resumo"),
    [
        pytest.param(_TEXTOS, "O resumo.", id="com-textos"),
        pytest.param(_SEM_TEXTOS, None, id="sem-textos"),
    ],
)
def test_explicar_nao_consulta(textos: Textos, resumo: str | None) -> None:
    fonte = _Fonte(catalogo_kev(), {"CVE-2026-10001": em_bytes([aviso_ghsa()])})
    (item,) = coletar(fonte, textos, lambda: _AGORA).modelo.itens
    assert (item.resumo, item.acao) == (resumo, Acao.ATUALIZAR)
    assert fonte.consultas == ["catálogo", "CVE-2026-10001"]


def test_uma_consulta_por_cve_do_periodo_na_ordem_da_fonte() -> None:
    fonte = _Fonte(_catalogo(3))
    coletar(fonte, _TEXTOS, lambda: _AGORA)
    assert fonte.consultas == [
        "catálogo",
        "CVE-2026-20000",
        "CVE-2026-20001",
        "CVE-2026-20002",
    ]


def test_o_momento_da_coleta_e_anterior_a_primeira_consulta() -> None:
    fonte = _Fonte(catalogo_kev())
    vistas: list[int] = []

    def agora() -> datetime:
        vistas.append(len(fonte.consultas))
        return _AGORA

    coletar(fonte, _TEXTOS, agora)
    assert vistas == [0]
    assert len(fonte.consultas) == 2


# ---------------------------------------------------------------------------
# Cota
# ---------------------------------------------------------------------------


def test_aceita_900_cves() -> None:
    fonte = _Fonte(_catalogo(900))
    assert len(coletar(fonte, _TEXTOS, lambda: _AGORA).modelo.itens) == 900
    assert len(fonte.consultas) == 901


def test_recusa_901_cves_antes_da_primeira_consulta_ao_ghsa() -> None:
    fonte = _Fonte(_catalogo(901))
    with pytest.raises(
        ErroDeColeta, match=r"^avisos do GHSA: o período tem 901 CVEs, e o máximo é 900$"
    ):
        coletar(fonte, _TEXTOS, lambda: _AGORA)
    assert fonte.consultas == ["catálogo"]


# ---------------------------------------------------------------------------
# Falhas
# ---------------------------------------------------------------------------


def test_o_catalogo_recusado_encerra_a_coleta() -> None:
    fonte = _Fonte(catalogo_kev(count=7))
    with pytest.raises(ErroDeColeta) as falha:
        coletar(fonte, _TEXTOS, lambda: _AGORA)
    assert falha.value.etapa is Etapa.CATALOGO
    assert fonte.consultas == ["catálogo"]


@pytest.mark.parametrize(
    "resposta",
    [
        pytest.param(b"{}", id="recusada"),
        pytest.param(ErroDeColeta(Etapa.AVISOS, "a resposta foi 404"), id="que-nao-veio"),
    ],
)
def test_os_avisos_de_uma_cve_que_falham_encerram_a_coleta(resposta: bytes | ErroDeColeta) -> None:
    fonte = _Fonte(_catalogo(3), {"CVE-2026-20001": resposta})
    with pytest.raises(ErroDeColeta) as falha:
        coletar(fonte, _TEXTOS, lambda: _AGORA)
    assert falha.value.etapa is Etapa.AVISOS
    assert fonte.consultas == ["catálogo", "CVE-2026-20000", "CVE-2026-20001"]

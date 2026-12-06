"""
Testes da classificação e das pendências.

Isolamento: funções puras sobre um catálogo e avisos montados à mão, com regras de exemplo; o mapa
versionado só entra nos testes que conferem que ele é o padrão.
"""

from datetime import UTC, date, datetime

import pytest

from falhaviva.classificacao import (
    Classificacao,
    Motivo,
    classificar,
    classificar_itens,
    levantar_pendencias,
)
from falhaviva.ghsa import AvisosDaCve, Pacote
from falhaviva.kev import CatalogoKev, ItemKev, Produto
from falhaviva.mapa import REGRAS, Regra
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A tecnologia da regra não é a de nenhum ecossistema usado aqui: trocar uma pela outra aparece.
_INCLUSAO = Regra("Incluído", "", Tecnologia.LINUX)
_EXCLUSAO = Regra("Excluído", "", None)
_REGRAS = (_INCLUSAO, _EXCLUSAO)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _pacotes(*ecossistemas: str) -> tuple[Pacote, ...]:
    """
    Monta um pacote por ecossistema.

    Args:
        *ecossistemas (str): Os ecossistemas.

    Returns:
        tuple[Pacote, ...]: Os pacotes, sem faixas, que a classificação não lê.
    """
    return tuple(Pacote(ecossistema, "exemplo", ()) for ecossistema in ecossistemas)


def _avisos(*ecossistemas: str) -> AvisosDaCve:
    """
    Monta o que o GHSA diz de uma CVE.

    Args:
        *ecossistemas (str): Os ecossistemas dos pacotes.

    Returns:
        AvisosDaCve: Os avisos, com um pacote por ecossistema.
    """
    return AvisosDaCve((), _pacotes(*ecossistemas))


def _item(cve: str, fabricante: str, produto: str = "Servidor") -> ItemKev:
    """
    Monta um item do período.

    Args:
        cve (str): A CVE.
        fabricante (str): O fabricante.
        produto (str, optional): O produto. Padrão: ``"Servidor"``.

    Returns:
        ItemKev: O item.
    """
    return ItemKev(
        cve=cve,
        entrada=date(2026, 11, 27),
        fabricante=fabricante,
        produto=produto,
        nome="Nome",
        descricao="Descrição",
        cwes=(),
        ransomware=False,
        links=(),
    )


def _catalogo(*itens: ItemKev, antigos: tuple[Produto, ...] = ()) -> CatalogoKev:
    """
    Monta um catálogo.

    Args:
        *itens (ItemKev): Os itens do período.
        antigos (tuple[Produto, ...], optional): Os produtos dos itens anteriores ao período.
            Padrão: nenhum.

    Returns:
        CatalogoKev: O catálogo.
    """
    produtos = (*(Produto(item.fabricante, item.produto) for item in itens), *antigos)
    return CatalogoKev("2026.11.27", datetime(2026, 11, 27, tzinfo=UTC), itens, produtos)


# ---------------------------------------------------------------------------
# Classificação de um item
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fabricante", "ecossistemas", "motivos", "tecnologias", "a_conferir"),
    [
        # Nenhuma regra
        ("Outro", [], [], [], True),
        ("Outro", ["npm"], ["pacote"], ["js"], False),
        ("Outro", ["pip", "npm", "maven"], ["pacote"], ["java", "python", "js"], False),
        ("Outro", ["npm", "npm"], ["pacote"], ["js"], False),
        ("Outro", ["novo"], ["pacote"], ["outras"], False),
        ("Outro", ["novo", "npm"], ["pacote"], ["js", "outras"], False),
        # Regra de inclusão
        ("Incluído", [], ["mapa"], ["linux"], False),
        ("Incluído", ["npm"], ["mapa", "pacote"], ["linux"], False),
        ("Incluído", ["pip", "npm", "maven"], ["mapa", "pacote"], ["linux"], False),
        ("Incluído", ["novo"], ["mapa", "pacote"], ["linux"], False),
        # Regra de exclusão
        ("Excluído", [], [], [], False),
        ("Excluído", ["npm"], ["pacote"], ["js"], False),
        ("Excluído", ["pip", "npm", "maven"], ["pacote"], ["java", "python", "js"], False),
        ("Excluído", ["novo"], ["pacote"], ["outras"], False),
    ],
)
def test_classifica_cada_combinacao_de_regra_e_pacote(
    fabricante: str,
    ecossistemas: list[str],
    motivos: list[str],
    tecnologias: list[str],
    a_conferir: bool,
) -> None:
    obtida = classificar(Produto(fabricante, "Servidor"), _pacotes(*ecossistemas), _REGRAS)
    assert obtida == Classificacao(
        motivos=tuple(Motivo(motivo) for motivo in motivos),
        tecnologias=tuple(Tecnologia(tecnologia) for tecnologia in tecnologias),
        a_conferir=a_conferir,
    )


def test_a_regra_mais_especifica_decide_a_classificacao() -> None:
    regras = (Regra("Exemplo", "", Tecnologia.JAVA), Regra("Exemplo", "Painel", None))
    assert classificar(Produto("Exemplo", "Servidor"), (), regras).tecnologias == (Tecnologia.JAVA,)
    # A exclusão vence a inclusão mais curta: sem pacote o item sai; com pacote, vale o ecossistema.
    painel = Produto("Exemplo", "Painel")
    assert classificar(painel, (), regras) == Classificacao((), (), a_conferir=False)
    assert classificar(painel, _pacotes("npm"), regras) == Classificacao(
        (Motivo.PACOTE,), (Tecnologia.JS,), a_conferir=False
    )


def test_o_padrao_e_o_mapa_versionado() -> None:
    assert classificar(Produto("Drupal", "Core"), ()).tecnologias == (Tecnologia.PHP,)


# ---------------------------------------------------------------------------
# Classificação do catálogo
# ---------------------------------------------------------------------------


def test_classifica_cada_item_com_os_avisos_da_propria_cve() -> None:
    catalogo = _catalogo(
        _item("CVE-2026-10001", "Outro"),
        _item("CVE-2026-10002", "Incluído"),
        _item("CVE-2026-10003", "Outro"),
    )
    avisos = {
        "CVE-2026-10001": _avisos("npm"),
        "CVE-2026-10002": _avisos(),
        "CVE-2026-10003": _avisos(),
    }
    assert classificar_itens(catalogo, avisos, _REGRAS) == {
        "CVE-2026-10001": Classificacao((Motivo.PACOTE,), (Tecnologia.JS,), a_conferir=False),
        "CVE-2026-10002": Classificacao((Motivo.MAPA,), (Tecnologia.LINUX,), a_conferir=False),
        "CVE-2026-10003": Classificacao((), (), a_conferir=True),
    }


def test_a_regra_de_produto_vale_para_o_item_do_catalogo() -> None:
    regras = (Regra("Exemplo", "Painel", Tecnologia.DADOS),)
    catalogo = _catalogo(
        _item("CVE-2026-10001", "Exemplo", "Painel"), _item("CVE-2026-10002", "Exemplo", "Servidor")
    )
    avisos = {"CVE-2026-10001": _avisos(), "CVE-2026-10002": _avisos()}
    obtidas = classificar_itens(catalogo, avisos, regras)
    assert obtidas["CVE-2026-10001"].tecnologias == (Tecnologia.DADOS,)
    assert obtidas["CVE-2026-10002"].tecnologias == ()


def test_a_classificacao_do_catalogo_usa_o_mapa_versionado() -> None:
    catalogo = _catalogo(_item("CVE-2026-10001", "Drupal"))
    obtidas = classificar_itens(catalogo, {"CVE-2026-10001": _avisos()})
    assert obtidas["CVE-2026-10001"].tecnologias == (Tecnologia.PHP,)


def test_a_cve_sem_resposta_do_ghsa_e_erro() -> None:
    """Sem a resposta, o item não pode sair como se não tivesse pacote."""
    catalogo = _catalogo(_item("CVE-2026-10001", "Outro"))
    with pytest.raises(KeyError, match="CVE-2026-10001"):
        classificar_itens(catalogo, {}, _REGRAS)


# ---------------------------------------------------------------------------
# Pendências
# ---------------------------------------------------------------------------


def test_aponta_os_itens_que_nada_decidiu_na_ordem_da_fonte() -> None:
    ultimo = _item("CVE-2026-10009", "Desconhecido")
    primeiro = _item("CVE-2026-10001", "Outro")
    catalogo = _catalogo(
        ultimo,
        _item("CVE-2026-10002", "Incluído"),
        _item("CVE-2026-10003", "Excluído"),
        _item("CVE-2026-10004", "Outro"),
        primeiro,
    )
    avisos = {item.cve: _avisos() for item in catalogo.itens} | {"CVE-2026-10004": _avisos("npm")}
    classificacoes = classificar_itens(catalogo, avisos, _REGRAS)
    pendencias = levantar_pendencias(catalogo, avisos, classificacoes, _REGRAS)
    assert pendencias.a_conferir == (ultimo, primeiro)


def test_aponta_as_regras_que_nao_casam_com_o_catalogo_inteiro() -> None:
    """O item antigo conta como uso, e a regra que casa mas perde para outra também."""
    antiga = Regra("Antigo", "", None)
    perde = Regra("Exemplo", "", Tecnologia.JAVA)
    vence = Regra("Exemplo", "Painel", Tecnologia.PHP)
    sem_produto = Regra("Exemplo", "Servidor", None)
    sem_fabricante = Regra("Ausente", "", None)
    regras = (sem_produto, antiga, perde, vence, sem_fabricante)
    catalogo = _catalogo(
        _item("CVE-2026-10001", "EXEMPLO", "Painel 2"), antigos=(Produto("Antigo", "Qualquer"),)
    )
    avisos = {"CVE-2026-10001": _avisos()}
    classificacoes = classificar_itens(catalogo, avisos, regras)
    pendencias = levantar_pendencias(catalogo, avisos, classificacoes, regras)
    assert pendencias.regras_sem_uso == (sem_produto, sem_fabricante)


def test_aponta_os_ecossistemas_desconhecidos_uma_vez_cada() -> None:
    """O item que uma regra inclui conta também: a tecnologia é a da regra, e o aviso não some."""
    catalogo = _catalogo(
        _item("CVE-2026-10001", "Outro"),
        _item("CVE-2026-10002", "Incluído"),
        _item("CVE-2026-10003", "Outro"),
    )
    avisos = {
        "CVE-2026-10001": _avisos("zeta", "npm"),
        "CVE-2026-10002": _avisos("alfa"),
        "CVE-2026-10003": _avisos("zeta", "other"),
    }
    classificacoes = classificar_itens(catalogo, avisos, _REGRAS)
    pendencias = levantar_pendencias(catalogo, avisos, classificacoes, _REGRAS)
    assert pendencias.ecossistemas_desconhecidos == ("alfa", "zeta")


def test_sem_nada_a_apontar_as_pendencias_ficam_vazias() -> None:
    catalogo = _catalogo(_item("CVE-2026-10001", "Incluído"), _item("CVE-2026-10002", "Excluído"))
    avisos = {"CVE-2026-10001": _avisos("npm"), "CVE-2026-10002": _avisos()}
    classificacoes = classificar_itens(catalogo, avisos, _REGRAS)
    pendencias = levantar_pendencias(catalogo, avisos, classificacoes, _REGRAS)
    assert pendencias.a_conferir == ()
    assert pendencias.regras_sem_uso == ()
    assert pendencias.ecossistemas_desconhecidos == ()


def test_as_pendencias_usam_o_mapa_versionado() -> None:
    catalogo = _catalogo(_item("CVE-2026-10001", "Drupal"))
    avisos = {"CVE-2026-10001": _avisos()}
    pendencias = levantar_pendencias(catalogo, avisos, classificar_itens(catalogo, avisos))
    esperadas = tuple(regra for regra in REGRAS if regra.fabricante != "Drupal")
    assert pendencias.regras_sem_uso == esperadas
    assert len(esperadas) == len(REGRAS) - 1

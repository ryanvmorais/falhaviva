"""
Testes da explicação de um item e das pendências de texto.

Isolamento: funções puras sobre itens, pacotes e textos montados à mão; nenhum arquivo de textos é
lido.
"""

from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from falhaviva.classificacao import Classificacao, Motivo
from falhaviva.explicacao import (
    Acao,
    Explicacao,
    PendenciasDeTexto,
    explicar,
    levantar_pendencias_de_texto,
)
from falhaviva.ghsa import Faixa, Pacote
from falhaviva.kev import CatalogoKev, ItemKev
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import Resumo, Textos, TextosDoVerbete, Verbete, tirar_impressao

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O item de exemplo, de que o resumo que vale partiu.
_CVE = "CVE-2026-10001"
_DESCRICAO = "Exemplo Servidor contains a vulnerability."

# Um verbete com dois CWEs e um com um só.
_CAMINHO = Verbete("caminho", ("CWE-22", "CWE-23"), TextosDoVerbete("a", "b", "c", "d"))
_INJECAO = Verbete("injecao", ("CWE-78",), TextosDoVerbete("a", "b", "c", "d"))

_RESUMO = Resumo(tirar_impressao(_DESCRICAO), False, "O resumo.")
_RESUMO_MALICIOSO = replace(_RESUMO, maliciosa=True)
# Partiu de outra descrição.
_RESUMO_VELHO = replace(_RESUMO, descricao=tirar_impressao("Outra."))

# Um pacote com versão corrigida e um sem.
_CORRIGIDO = Pacote("npm", "exemplo", (Faixa("< 1.2.3", "1.2.3"),))
_SEM_CORRECAO = Pacote("npm", "exemplo", (Faixa("<= 1.2.3", None),))

# As quatro variações da frase com que a fonte avisa que o produto pode estar sem suporte.
_SEM_SUPORTE = [
    "The impacted product could be end-of-life (EoL) and/or end-of-service (EoS).",
    "The impacted products could be end-of-life (EoL) and/or end-of-service (EoS).",
    "The impacted product(s) could be end-of-life (EoL) and/or end-of-service (EoS).",
    "Some of the impacted product(s) could be end-of-life (EoL) and/or end-of-service (EoS).",
]


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _item(cve: str = _CVE, descricao: str = _DESCRICAO, cwes: tuple[str, ...] = ()) -> ItemKev:
    """
    Monta um item do período.

    Args:
        cve (str, optional): A CVE. Padrão: ``_CVE``.
        descricao (str, optional): A descrição. Padrão: ``_DESCRICAO``.
        cwes (tuple[str, ...], optional): Os CWEs. Padrão: nenhum.

    Returns:
        ItemKev: O item.
    """
    return ItemKev(
        cve=cve,
        entrada=date(2026, 11, 27),
        fabricante="Exemplo",
        produto="Servidor",
        nome="Nome",
        descricao=descricao,
        cwes=cwes,
        ransomware=False,
        links=(),
    )


def _textos(**resumos: Resumo) -> Textos:
    """
    Monta os textos do projeto.

    Args:
        **resumos (Resumo): O resumo de cada CVE.

    Returns:
        Textos: Os textos, com dois verbetes e um CWE sem verbete.
    """
    return Textos((_CAMINHO, _INJECAO), frozenset({"CWE-19"}), resumos)


def _explicar(
    item: ItemKev, *pacotes: Pacote, resumo: Resumo | None = None, atinge: bool = True
) -> Explicacao:
    """
    Explica um item.

    Args:
        item (ItemKev): O item.
        *pacotes (Pacote): Os pacotes dele.
        resumo (Resumo | None, optional): O resumo da CVE do item. Padrão: ``None``, sem resumo.
        atinge (bool, optional): Se o item atinge quem programa. Padrão: ``True``.

    Returns:
        Explicacao: A explicação.
    """
    textos = _textos() if resumo is None else _textos(**{item.cve: resumo})
    return explicar(item, pacotes, atinge, textos)


def _pendencias(
    textos: Textos, *itens: ItemKev, fora: tuple[ItemKev, ...] = ()
) -> PendenciasDeTexto:
    """
    Levanta as pendências de um catálogo.

    Args:
        textos (Textos): Os textos do projeto.
        *itens (ItemKev): Os itens que atingem quem programa.
        fora (tuple[ItemKev, ...], optional): Os itens que não atingem. Padrão: nenhum.

    Returns:
        PendenciasDeTexto: As pendências.
    """
    atinge = Classificacao((Motivo.MAPA,), (Tecnologia.LINUX,), False)
    nao_atinge = Classificacao((), (), False)
    classificacoes = {item.cve: atinge for item in itens} | {item.cve: nao_atinge for item in fora}
    momento = datetime(2026, 11, 27, tzinfo=UTC)
    catalogo = CatalogoKev("2026.11.27", momento, (*fora, *itens), ())
    return levantar_pendencias_de_texto(catalogo, classificacoes, textos)


# ---------------------------------------------------------------------------
# Item inteiro
# ---------------------------------------------------------------------------


def test_os_codigos_das_acoes_sao_os_da_spec() -> None:
    assert [acao.value for acao in Acao] == ["conter", "atualizar", "sem-correcao", "aviso"]


def test_explica_um_item_que_atinge_e_nada_de_um_que_nao_atinge() -> None:
    """O mesmo item, com tudo o que se explica: a diferença é só atingir quem programa."""
    item = _item(descricao=f"{_DESCRICAO} {_SEM_SUPORTE[0]}", cwes=("CWE-22",))
    resumo = replace(_RESUMO, descricao=tirar_impressao(item.descricao))
    assert _explicar(item, _CORRIGIDO, resumo=resumo) == Explicacao(
        tipos=("caminho",), resumo="O resumo.", acao=Acao.ATUALIZAR, sem_suporte=True
    )
    assert _explicar(item, _CORRIGIDO, resumo=resumo, atinge=False) == Explicacao(
        tipos=(), resumo=None, acao=None, sem_suporte=False
    )


# ---------------------------------------------------------------------------
# Tipos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cwes", "tipos"),
    [
        pytest.param((), (), id="sem-cwe"),
        pytest.param(("CWE-22",), ("caminho",), id="um"),
        pytest.param(("CWE-23",), ("caminho",), id="o-outro-cwe-do-verbete"),
        # A ordem é a da fonte, e não a do glossário.
        pytest.param(("CWE-78", "CWE-22"), ("injecao", "caminho"), id="ordem-da-fonte"),
        pytest.param(("CWE-22", "CWE-78"), ("caminho", "injecao"), id="ordem-contraria"),
        pytest.param(("CWE-22", "CWE-23"), ("caminho",), id="dois-cwes-do-mesmo-verbete"),
        pytest.param(
            ("CWE-23", "CWE-78", "CWE-22"), ("caminho", "injecao"), id="repetido-vale-o-primeiro"
        ),
        pytest.param(("CWE-19",), (), id="sem-verbete-por-decisao"),
        pytest.param(("CWE-999",), (), id="sem-decisao"),
        pytest.param(("CWE-19", "CWE-999", "CWE-78"), ("injecao",), id="sem-verbete-na-frente"),
    ],
)
def test_os_tipos_de_um_item(cwes: tuple[str, ...], tipos: tuple[str, ...]) -> None:
    assert _explicar(_item(cwes=cwes)).tipos == tipos


# ---------------------------------------------------------------------------
# Resumo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "descricao",
    [
        pytest.param(_DESCRICAO, id="igual"),
        pytest.param(f"{_DESCRICAO} ", id="espaco-no-fim"),
        pytest.param(f" {_DESCRICAO}", id="espaco-no-comeco"),
        pytest.param(_DESCRICAO.replace(" ", "  "), id="espacos-dobrados"),
        pytest.param(_DESCRICAO.replace(" ", chr(0xA0)), id="outro-espaco"),
    ],
)
def test_usa_o_resumo_da_mesma_descricao(descricao: str) -> None:
    assert _explicar(_item(descricao=descricao), resumo=_RESUMO).resumo == "O resumo."


@pytest.mark.parametrize(
    "descricao",
    [
        pytest.param(_DESCRICAO.replace("a vulnerability", "two vulnerabilities"), id="palavra"),
        pytest.param(_DESCRICAO.replace("Servidor", "servidor"), id="maiuscula"),
        pytest.param(_DESCRICAO.removesuffix("."), id="pontuacao"),
        pytest.param(f"{_DESCRICAO} {_SEM_SUPORTE[0]}", id="frase-a-mais"),
    ],
)
def test_descarta_o_resumo_de_outra_descricao(descricao: str) -> None:
    assert _explicar(_item(descricao=descricao), resumo=_RESUMO).resumo is None


@pytest.mark.parametrize("posicao", [0, 15])
def test_compara_a_impressao_por_inteiro(posicao: int) -> None:
    impressao = _RESUMO.descricao
    digito = "0" if impressao[posicao] != "0" else "1"
    vizinha = impressao[:posicao] + digito + impressao[posicao + 1 :]
    assert _explicar(_item(), resumo=replace(_RESUMO, descricao=vizinha)).resumo is None


def test_o_item_sem_resumo_fica_com_o_resto() -> None:
    assert _explicar(_item(cwes=("CWE-22",)), _CORRIGIDO) == Explicacao(
        tipos=("caminho",), resumo=None, acao=Acao.ATUALIZAR, sem_suporte=False
    )


def test_nao_usa_o_resumo_de_outra_cve() -> None:
    """A descrição é a mesma: o resumo é da CVE, e não da impressão."""
    textos = _textos(**{"CVE-2026-10002": _RESUMO_MALICIOSO})
    explicacao = explicar(_item(), (), True, textos)
    assert (explicacao.resumo, explicacao.acao) == (None, Acao.AVISO)
    # Controle: com a CVE do resumo, a mesma descrição o recebe.
    assert explicar(_item("CVE-2026-10002"), (), True, textos).resumo == "O resumo."


# ---------------------------------------------------------------------------
# Ação
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cwes", "resumo", "pacotes", "acao"),
    [
        # Conter vem antes de qualquer situação dos pacotes.
        pytest.param(("CWE-506",), None, (), "conter", id="cwe-sem-pacote"),
        pytest.param(("CWE-506",), None, (_CORRIGIDO,), "conter", id="cwe-com-correcao"),
        pytest.param(("CWE-506",), None, (_SEM_CORRECAO,), "conter", id="cwe-sem-correcao"),
        pytest.param(("CWE-22", "CWE-506"), None, (), "conter", id="cwe-que-nao-e-o-primeiro"),
        pytest.param((), _RESUMO_MALICIOSO, (), "conter", id="marca-sem-pacote"),
        pytest.param((), _RESUMO_MALICIOSO, (_CORRIGIDO,), "conter", id="marca-com-correcao"),
        pytest.param((), _RESUMO_MALICIOSO, (_SEM_CORRECAO,), "conter", id="marca-sem-correcao"),
        # Os vizinhos: outro CWE e um resumo sem a marca.
        pytest.param(("CWE-507",), _RESUMO, (_CORRIGIDO,), "atualizar", id="sem-cwe-nem-marca"),
        pytest.param(("CWE-50",), None, (), "aviso", id="comeco-do-cwe"),
        # Ao menos uma faixa corrigida, em qualquer posição e em qualquer pacote.
        pytest.param((), None, (_CORRIGIDO,), "atualizar", id="corrigido"),
        pytest.param((), None, (_SEM_CORRECAO, _CORRIGIDO), "atualizar", id="segundo-pacote"),
        pytest.param((), None, (_CORRIGIDO, _SEM_CORRECAO), "atualizar", id="primeiro-pacote"),
        pytest.param(
            (),
            None,
            (replace(_CORRIGIDO, faixas=_SEM_CORRECAO.faixas + _CORRIGIDO.faixas),),
            "atualizar",
            id="segunda-faixa",
        ),
        pytest.param((), None, (_SEM_CORRECAO,), "sem-correcao", id="sem-correcao"),
        pytest.param(
            (), None, (_SEM_CORRECAO, _SEM_CORRECAO), "sem-correcao", id="nenhum-com-correcao"
        ),
        pytest.param((), None, (), "aviso", id="sem-pacote"),
        pytest.param(("CWE-22",), _RESUMO, (), "aviso", id="sem-pacote-com-o-resto"),
    ],
)
def test_a_acao_de_um_item(
    cwes: tuple[str, ...], resumo: Resumo | None, pacotes: tuple[Pacote, ...], acao: str
) -> None:
    assert _explicar(_item(cwes=cwes), *pacotes, resumo=resumo).acao == acao


def test_a_marca_de_versao_maliciosa_vale_com_o_resumo_descartado() -> None:
    descartado = replace(_RESUMO_VELHO, maliciosa=True)
    explicacao = _explicar(_item(), _CORRIGIDO, resumo=descartado)
    assert (explicacao.resumo, explicacao.acao) == (None, Acao.CONTER)
    # O vizinho: o mesmo resumo descartado, sem a marca.
    assert _explicar(_item(), _CORRIGIDO, resumo=_RESUMO_VELHO).acao == Acao.ATUALIZAR


# ---------------------------------------------------------------------------
# Suporte
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("frase", _SEM_SUPORTE)
def test_marca_o_produto_que_pode_estar_sem_suporte(frase: str) -> None:
    assert _explicar(_item(descricao=f"{_DESCRICAO} {frase}")).sem_suporte


def test_os_espacos_nao_escondem_o_aviso_de_suporte() -> None:
    frase = _SEM_SUPORTE[0].replace("be end", "be  end")
    assert _explicar(_item(descricao=frase)).sem_suporte


@pytest.mark.parametrize(
    "frase",
    [
        "",
        "Users should discontinue product utilization.",
        "The product is not end-of-life (EoL).",
    ],
)
def test_nao_marca_outra_frase_da_fonte(frase: str) -> None:
    assert not _explicar(_item(descricao=f"{_DESCRICAO} {frase}")).sem_suporte


@pytest.mark.parametrize("pacotes", [(), (_CORRIGIDO,), (_SEM_CORRECAO,)])
def test_a_marca_de_suporte_nao_muda_a_acao(pacotes: tuple[Pacote, ...]) -> None:
    com_frase = _explicar(_item(descricao=f"{_DESCRICAO} {_SEM_SUPORTE[0]}"), *pacotes)
    sem_frase = _explicar(_item(), *pacotes)
    assert (com_frase.sem_suporte, sem_frase.sem_suporte) == (True, False)
    assert com_frase.acao == sem_frase.acao


# ---------------------------------------------------------------------------
# Pendências
# ---------------------------------------------------------------------------


def test_sem_nada_a_apontar() -> None:
    """O item vizinho de todas as pendências: com resumo que vale e CWEs decididos."""
    item = _item(cwes=("CWE-19", "CWE-23", "CWE-78"))
    assert _pendencias(_textos(**{_CVE: _RESUMO}), item) == PendenciasDeTexto((), (), (), ())


def test_aponta_os_itens_a_explicar_na_ordem_da_fonte() -> None:
    sem_resumo = (_item("CVE-2026-10003"), _item("CVE-2026-10002"))
    pendencias = _pendencias(_textos(**{_CVE: _RESUMO}), sem_resumo[0], _item(), sem_resumo[1])
    assert pendencias == PendenciasDeTexto(sem_resumo, (), (), ())


def test_aponta_os_itens_a_rever_na_ordem_da_fonte() -> None:
    a_rever = (_item("CVE-2026-10003"), _item("CVE-2026-10002"))
    textos = _textos(
        **{
            _CVE: _RESUMO,
            "CVE-2026-10002": _RESUMO_VELHO,
            "CVE-2026-10003": replace(_RESUMO_VELHO, maliciosa=True),
        }
    )
    pendencias = _pendencias(textos, a_rever[0], _item(), a_rever[1])
    assert pendencias == PendenciasDeTexto((), a_rever, (), ())


def test_uma_mudanca_so_de_espacos_nao_e_a_rever() -> None:
    item = _item(descricao=f"{_DESCRICAO}  ")
    assert _pendencias(_textos(**{_CVE: _RESUMO}), item).a_rever == ()


def test_aponta_os_cwes_sem_decisao_em_ordem_numerica_e_sem_repeticao() -> None:
    textos = _textos(**{_CVE: _RESUMO, "CVE-2026-10002": _RESUMO})
    pendencias = _pendencias(
        textos,
        _item(cwes=("CWE-1000", "CWE-22", "CWE-99")),
        _item("CVE-2026-10002", cwes=("CWE-99", "CWE-19", "CWE-100")),
    )
    assert pendencias == PendenciasDeTexto((), (), ("CWE-99", "CWE-100", "CWE-1000"), ())


def test_aponta_os_resumos_sem_item_na_ordem_dos_resumos() -> None:
    textos = _textos(
        **{
            "CVE-2026-9999": _RESUMO,
            _CVE: _RESUMO,
            "CVE-2026-10002": _RESUMO,
            "CVE-2026-10003": _RESUMO,
        }
    )
    # A 9999 e a 10003 saíram do modelo; a 10002 continua nele e deixou de atingir quem programa.
    pendencias = _pendencias(textos, _item(), fora=(_item("CVE-2026-10002"),))
    assert pendencias == PendenciasDeTexto(
        (), (), (), ("CVE-2026-9999", "CVE-2026-10002", "CVE-2026-10003")
    )


def test_o_item_que_nao_atinge_nao_tem_o_que_explicar() -> None:
    """O mesmo item causa a pendência quando atinge quem programa."""
    sem_texto = _item(cwes=("CWE-999",))
    assert _pendencias(_textos(), fora=(sem_texto,)) == PendenciasDeTexto((), (), (), ())
    assert _pendencias(_textos(), sem_texto) == PendenciasDeTexto(
        (sem_texto,), (), ("CWE-999",), ()
    )


def test_o_resumo_velho_de_um_item_que_nao_atinge_nao_e_a_rever() -> None:
    textos = _textos(**{_CVE: _RESUMO_VELHO})
    assert _pendencias(textos, fora=(_item(),)) == PendenciasDeTexto((), (), (), (_CVE,))
    assert _pendencias(textos, _item()) == PendenciasDeTexto((), (_item(),), (), ())


def test_sem_glossario_todo_cwe_fica_sem_decisao() -> None:
    vazio = Textos((), frozenset(), {})
    assert _pendencias(vazio, _item(cwes=("CWE-22",))).cwes_sem_decisao == ("CWE-22",)

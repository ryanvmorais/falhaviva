"""
Testes do mapa de fabricantes.

Isolamento: funções puras. A comparação e a precedência usam regras de exemplo, para uma regra nova
do mapa não mudar o que os testes provam; o mapa versionado é conferido à parte.
"""

from collections import Counter
from collections.abc import Iterable
from itertools import groupby, permutations
from types import NoneType

import pytest

from falhaviva.kev import Produto
from falhaviva.mapa import REGRAS, Regra, casa, escolher_regra, normalizar
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O espaço estreito sem quebra (U+202F), que o catálogo tem num nome de produto.
_ESPACO_ESTREITO = chr(0x202F)

# Três regras que casam com o mesmo produto, cada uma mais específica que a anterior.
_GERAL = Regra("Exemplo", "", Tecnologia.JAVA)
_ESPECIFICA = Regra("Exemplo", "Painel", Tecnologia.PYTHON)
_EXCLUSAO = Regra("Exemplo", "Painel Antigo", None)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _repetidas(regras: Iterable[Regra]) -> list[tuple[str, str]]:
    """
    Lista os pares de fabricante e produto que mais de uma regra decide.

    Pega a regra repetida e a inclusão que contradiz uma exclusão: as duas têm o mesmo par.

    Args:
        regras (Iterable[Regra]): As regras.

    Returns:
        list[tuple[str, str]]: Os pares, na forma em que são comparados.
    """
    contagem = Counter(
        (normalizar(regra.fabricante), normalizar(regra.produto)) for regra in regras
    )
    return [par for par, vezes in contagem.items() if vezes > 1]


def _ordem(regra: Regra) -> tuple[str, str]:
    """
    Dá a chave da ordem alfabética de uma regra.

    Args:
        regra (Regra): A regra.

    Returns:
        tuple[str, str]: O fabricante e o produto, sem diferença de maiúsculas.
    """
    return normalizar(regra.fabricante), normalizar(regra.produto)


# ---------------------------------------------------------------------------
# Comparação
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("fabricante", "produto"),
    [
        ("Exemplo", "Painel"),
        ("Exemplo", "Painel Novo"),
        ("Exemplo", "Painel2"),
        ("EXEMPLO", "PAINEL Novo"),
        ("exemplo", "painel"),
    ],
)
def test_casa_pelo_fabricante_e_pelo_comeco_do_produto(fabricante: str, produto: str) -> None:
    assert casa(_ESPECIFICA, Produto(fabricante, produto))


@pytest.mark.parametrize(
    ("fabricante", "produto"),
    [
        ("Outro", "Painel"),
        ("Exemplo Ltda", "Painel"),
        ("Exempl", "Painel"),
        ("O Exemplo", "Painel"),
        ("Exemplo", "Pain"),
        ("Exemplo", "Novo Painel"),
        ("Exemplo", "Servidor"),
    ],
)
def test_nao_casa_com_outro_fabricante_nem_com_outro_produto(fabricante: str, produto: str) -> None:
    assert not casa(_ESPECIFICA, Produto(fabricante, produto))


def test_a_regra_sem_produto_casa_com_todos_os_do_fabricante() -> None:
    assert casa(_GERAL, Produto("Exemplo", "Qualquer"))
    assert not casa(_GERAL, Produto("Outro", "Qualquer"))


@pytest.mark.parametrize(
    "espaco", [_ESPACO_ESTREITO, chr(0xA0), chr(0x3000)], ids=["U+202F", "U+00A0", "U+3000"]
)
def test_qualquer_espaco_vale_como_o_comum(espaco: str) -> None:
    regra = Regra("Exemplo Ltda", "Painel Novo", Tecnologia.PHP)
    assert casa(regra, Produto(f"Exemplo{espaco}Ltda", f"Painel{espaco}Novo"))
    assert casa(
        Regra(f"Exemplo{espaco}Ltda", f"Painel{espaco}Novo", None),
        Produto("Exemplo Ltda", "Painel Novo"),
    )


def test_a_falta_do_espaco_nao_vale_como_espaco() -> None:
    regra = Regra("Exemplo Ltda", "Painel Novo", Tecnologia.PHP)
    assert not casa(regra, Produto("ExemploLtda", "Painel Novo"))
    assert not casa(regra, Produto("Exemplo Ltda", "PainelNovo"))


def test_a_regra_tambem_ignora_maiusculas() -> None:
    assert casa(Regra("EXEMPLO", "PAINEL", None), Produto("Exemplo", "Painel"))


# ---------------------------------------------------------------------------
# Precedência
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("produto", "esperada"),
    [
        ("Servidor", _GERAL),
        ("Painel", _ESPECIFICA),
        ("Painel Novo", _ESPECIFICA),
        ("Painel Antigo 2", _EXCLUSAO),
    ],
)
def test_vence_a_regra_de_produto_mais_longo_em_qualquer_ordem(
    produto: str, esperada: Regra
) -> None:
    for regras in permutations([_GERAL, _ESPECIFICA, _EXCLUSAO]):
        assert escolher_regra(Produto("Exemplo", produto), regras) == esperada


def test_a_inclusao_mais_longa_vence_a_exclusao() -> None:
    exclusao = Regra("Exemplo", "", None)
    for regras in permutations([exclusao, _ESPECIFICA]):
        assert escolher_regra(Produto("Exemplo", "Painel"), regras) == _ESPECIFICA
        assert escolher_regra(Produto("Exemplo", "Servidor"), regras) == exclusao


def test_sem_regra_que_case_nao_ha_decisao() -> None:
    assert escolher_regra(Produto("Outro", "Painel"), [_GERAL, _ESPECIFICA]) is None
    assert escolher_regra(Produto("Exemplo", "Painel"), []) is None


# ---------------------------------------------------------------------------
# O mapa versionado
# ---------------------------------------------------------------------------


def test_as_tecnologias_das_regras_existem() -> None:
    """O tipo importa: um texto solto igual ao código passaria pela comparação de valores."""
    assert {type(regra.tecnologia) for regra in REGRAS} == {NoneType, Tecnologia}


def test_nenhuma_regra_e_repetida_nem_contraditoria() -> None:
    assert _repetidas(REGRAS) == []


@pytest.mark.parametrize(
    "outra",
    [
        _ESPECIFICA,
        Regra("Exemplo", "Painel", Tecnologia.PHP),
        Regra("Exemplo", "Painel", None),
        Regra("EXEMPLO", "painel", None),
    ],
    ids=["igual", "outra-tecnologia", "contradição", "maiúsculas"],
)
def test_a_conferencia_ve_a_regra_repetida(outra: Regra) -> None:
    """O controle positivo da conferência acima."""
    assert _repetidas([_GERAL, _ESPECIFICA, outra]) == [("exemplo", "painel")]


def test_as_regras_estao_em_grupos_na_ordem_das_tecnologias() -> None:
    grupos = [tecnologia for tecnologia, _ in groupby(regra.tecnologia for regra in REGRAS)]
    assert grupos == [*Tecnologia, None]


@pytest.mark.parametrize("tecnologia", [*Tecnologia, None])
def test_cada_grupo_esta_em_ordem_alfabetica(tecnologia: Tecnologia | None) -> None:
    grupo = [regra for regra in REGRAS if regra.tecnologia is tecnologia]
    assert grupo == sorted(grupo, key=_ordem)


@pytest.mark.parametrize(
    ("produto", "tecnologia"),
    [
        (Produto("Apache", "Tomcat"), Tecnologia.JAVA),
        (Produto("Apache", "Airflow"), Tecnologia.PYTHON),
        (Produto("Apache", "HTTP Server"), Tecnologia.LINUX),
        (Produto("Apache", "CouchDB"), Tecnologia.DADOS),
        (Produto("Microsoft", "SQL Server"), Tecnologia.DADOS),
        (Produto("Adobe", f"Commerce and{_ESPACO_ESTREITO}Magento"), Tecnologia.PHP),
    ],
)
def test_os_exemplos_de_inclusao_da_spec(produto: Produto, tecnologia: Tecnologia) -> None:
    """Sem ``regras``, a escolha usa o mapa versionado."""
    regra = escolher_regra(produto)
    assert regra is not None
    assert regra.tecnologia is tecnologia


def test_o_windows_e_exclusao() -> None:
    assert escolher_regra(Produto("Microsoft", "Windows")) == Regra("Microsoft", "Windows", None)

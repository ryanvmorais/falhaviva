"""
Testes do disparo de reserva que o pytest alcança: o contrato com a página e as saídas.

A decisão tem os testes do ``node --test``, em ``tests/js/reserva.test.js``. Aqui, os dois padrões
de ``decisao.js`` são lidos do próprio arquivo e aplicados à página inicial que o pacote gera: mudar
a marca na página sem mudar a leitura do disparo reprova. O site, o repositório e o workflow do
disparo são os que o resto do projeto usa.
Isolamento: os arquivos são lidos como texto; nada é executado nem fala com a rede.
"""

import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from falhaviva.modelo import momento_em_texto
from falhaviva.paginas import enderecos
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.inicio import montar_inicial
from falhaviva.paginas.moldura import emoldurar
from tests.construtores import item_do_modelo
from tests.paginas import SITE, montar_modelo

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_RAIZ = Path(__file__).resolve().parents[1]
_DECISAO = (_RAIZ / "hospedagem" / "reserva" / "decisao.js").read_text(encoding="utf-8")
_WORKFLOWS = _RAIZ / ".github" / "workflows"

# O teto de ``decisao.js``, que o teste do ``node --test`` confere.
_TETO_DO_HEAD = 64 * 1024

_FIM_DO_HEAD = "</head>"

# Um momento na forma, que a página não tem: só a descrição de fonte o traz.
_FALSA = 'data-coleta="2099-01-01T00:00:00.000Z"'

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _constante(nome: str) -> str:
    """
    Lê uma constante de texto de ``decisao.js``.

    Args:
        nome (str): O nome da constante.

    Returns:
        str: O valor, que aparece uma vez só, entre aspas duplas e sem interpolação.
    """
    valores = re.findall(rf'^const {nome} = "([^"`$]*)";$', _DECISAO, re.MULTILINE)
    assert len(valores) == 1, nome
    return str(valores[0])


def _padrao(nome: str) -> re.Pattern[str]:
    """
    Lê um padrão de ``decisao.js``, como o Python o entende.

    Args:
        nome (str): O nome da constante.

    Returns:
        re.Pattern[str]: O padrão, com os algarismos só em ASCII, como no JavaScript.
    """
    fontes = re.findall(rf"^const {nome} = /(.+)/g?;$", _DECISAO, re.MULTILINE)
    assert len(fontes) == 1, nome
    return re.compile(fontes[0], re.ASCII)


_MARCA = _padrao("MARCA")
_FORMA_DA_COLETA = _padrao("FORMA_DA_COLETA")


def _inicial(idioma: Idioma, **campos: object) -> str:
    """
    Gera a página inicial inteira, com um item.

    Args:
        idioma (Idioma): O idioma da página.
        **campos (object): Os campos do item a trocar.

    Returns:
        str: O documento.
    """
    modelo = montar_modelo(item_do_modelo(**campos))
    return str(emoldurar(SITE, montar_inicial(modelo, SITE, idioma)))


def _cabeca(pagina: str) -> str:
    """
    Corta a página onde o disparo para de ler.

    Args:
        pagina (str): O documento.

    Returns:
        str: Do início ao primeiro ``</head>``, sem ele; a leitura do disparo cabe no teto.
    """
    assert _FIM_DO_HEAD in pagina
    cabeca = pagina.split(_FIM_DO_HEAD, 1)[0]
    assert len(f"{cabeca}{_FIM_DO_HEAD}".encode()) <= _TETO_DO_HEAD
    return cabeca


# ---------------------------------------------------------------------------
# A marca da página
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("idioma", list(Idioma))
def test_o_disparo_le_o_momento_da_inicial_gerada(idioma: Idioma) -> None:
    marcas = _MARCA.findall(_cabeca(_inicial(idioma)))

    assert marcas == [momento_em_texto(SITE.coletado_em)]
    assert _FORMA_DA_COLETA.fullmatch(marcas[0])


@pytest.mark.parametrize("idioma", list(Idioma))
def test_a_marca_numa_descricao_de_fonte_fica_fora_do_head(idioma: Idioma) -> None:
    pagina = _inicial(idioma, produto=f"Servidor {_FALSA}")

    # Controle: o texto da fonte chegou à página, depois do ``</head>``.
    assert "2099-01-01T00:00:00.000Z" in pagina.split(_FIM_DO_HEAD, 1)[1]
    assert _MARCA.findall(_cabeca(pagina)) == [momento_em_texto(SITE.coletado_em)]


@pytest.mark.parametrize(
    "momento",
    [
        datetime(2026, 12, 3, 8, 17, 5, 432_000, tzinfo=UTC),
        datetime(2026, 12, 3, 8, 17, 5, tzinfo=UTC),
        datetime(2026, 12, 3, 8, 17, 5, 999_999, tzinfo=UTC),
    ],
)
def test_a_forma_da_coleta_aceita_o_que_o_pacote_escreve(momento: datetime) -> None:
    assert _FORMA_DA_COLETA.fullmatch(momento_em_texto(momento))


def test_a_forma_da_coleta_recusa_o_momento_sem_milissegundos() -> None:
    # Controle negativo do teste acima: a forma não aceita qualquer data.
    assert _FORMA_DA_COLETA.fullmatch("2026-12-03T08:17:05Z") is None
    assert _FORMA_DA_COLETA.fullmatch("2026-12-03T08:17:05.432Z")


# ---------------------------------------------------------------------------
# As saídas
# ---------------------------------------------------------------------------


def test_o_site_do_disparo_e_o_do_pacote() -> None:
    assert _constante("SITE") == enderecos.SITE


def test_o_workflow_do_disparo_e_o_que_publica_na_origem() -> None:
    workflow = _WORKFLOWS / _constante("WORKFLOW")
    texto = workflow.read_text(encoding="utf-8")
    repositorios = re.findall(r"github\.repository == '([^']*)'", texto)

    # O gatilho manual, e os jobs que só rodam na origem: o repositório deles é o do disparo.
    assert re.search(r"^  workflow_dispatch:", texto, re.MULTILINE)
    assert len(repositorios) >= 2
    assert set(repositorios) == {_constante("REPOSITORIO")}

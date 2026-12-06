"""
Testes do disparo de reserva que o pytest alcança: o contrato com a página, as saídas e o Worker.

A decisão e a entrada têm os testes do ``node --test``, em ``tests/js/reserva.test.js``. Aqui, os
dois padrões de ``decisao.js`` são lidos do próprio arquivo e aplicados à página inicial que o
pacote gera: mudar a marca na página sem mudar a leitura do disparo reprova. O site, o repositório e
o workflow do disparo são os que o resto do projeto usa; a configuração do Worker só tem o relógio,
e o segredo dele não aparece em workflow nenhum.
Isolamento: os arquivos são lidos como texto; nada é executado nem fala com a rede.
"""

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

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
_HOSPEDAGEM = _RAIZ / "hospedagem"
_DECISAO = (_HOSPEDAGEM / "reserva" / "decisao.js").read_text(encoding="utf-8")
_WORKFLOWS = _RAIZ / ".github" / "workflows"

# O nome do segredo, próprio do disparo: nenhum workflow o cita.
_SEGREDO = "TOKEN_DO_DISPARO"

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


# ---------------------------------------------------------------------------
# O Worker
# ---------------------------------------------------------------------------


def _config(arquivo: Path) -> dict[str, Any]:
    """
    Lê uma configuração do wrangler.

    Args:
        arquivo (Path): O arquivo JSON.

    Returns:
        dict[str, Any]: As chaves e os valores.
    """
    config = json.loads(arquivo.read_text(encoding="utf-8"))
    assert isinstance(config, dict)
    return config


def test_o_worker_do_disparo_so_tem_o_relogio() -> None:
    config = _config(_HOSPEDAGEM / "reserva" / "wrangler.json")

    # Sem rota, arquivos, variáveis nem ligações: só o relógio, e o registro ligado.
    assert config == {
        "$schema": "../node_modules/wrangler/config-schema.json",
        "name": "falhaviva-reserva",
        "main": "reserva.js",
        "compatibility_date": _config(_HOSPEDAGEM / "wrangler.json")["compatibility_date"],
        "workers_dev": False,
        "preview_urls": False,
        "triggers": {"crons": ["47 * * * *"]},
        "observability": {"enabled": True},
        "send_metrics": False,
    }
    assert (_HOSPEDAGEM / "reserva" / config["main"]).is_file()


def test_os_arquivos_do_disparo_sao_modulos_para_o_node() -> None:
    # Sem o tipo, o Node lê ``decisao.js`` como CommonJS, falha, lê de novo e avisa no log.
    pacote = _config(_HOSPEDAGEM / "package.json")
    assert pacote["type"] == "module"
    assert "import " in (_HOSPEDAGEM / "reserva" / "reserva.js").read_text(encoding="utf-8")


def test_o_segredo_do_disparo_nao_esta_em_workflow_nenhum() -> None:
    workflows = sorted(_WORKFLOWS.glob("*.yml"))
    entrada = (_HOSPEDAGEM / "reserva" / "reserva.js").read_text(encoding="utf-8")

    # Controle: o nome procurado é o que a entrada lê, e há workflows onde procurar.
    assert f"ambiente.{_SEGREDO}" in entrada
    assert len(workflows) >= 3
    assert [x.name for x in workflows if _SEGREDO in x.read_text(encoding="utf-8")] == []

"""
Testes do comando, da linha de comando ao arquivo.

Isolamento: o servidor falso no lugar da conexão HTTPS, a espera trocada por uma que só anota, o
ambiente sem o token de quem roda a suíte e o arquivo no ``tmp_path`` do teste.
"""

import json
import os
import runpy
import sys
import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from falhaviva.__main__ import main, montar_relatorio
from falhaviva.classificacao import Motivo, Pendencias
from falhaviva.coleta import Coleta
from falhaviva.kev import ItemKev
from falhaviva.mapa import Regra
from falhaviva.modelo import Catalogo, Item, Modelo
from falhaviva.tecnologias import Tecnologia
from tests.construtores import aviso_ghsa, catalogo_kev, em_bytes, item_kev
from tests.servidor import Conexao, Servidor, resposta

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Reconhecível e sem caractere que mude ao ser codificado: num vazamento, sai como está aqui.
_TOKEN = "TokenDeTeste0123456789"  # noqa: S105 - inventado

# O conteúdo que uma falha tem de deixar como estava.
_ANTERIOR = b"o modelo anterior\n"

_AVISOS = resposta(em_bytes([aviso_ghsa()]))

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def ambiente(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Define o token de teste, no lugar do que houver no ambiente de quem roda a suíte.

    Args:
        monkeypatch (pytest.MonkeyPatch): Desfaz a troca no fim do teste.
    """
    monkeypatch.setenv("GITHUB_TOKEN", _TOKEN)


@pytest.fixture
def esperas(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """
    Troca a espera por uma que só anota.

    Args:
        monkeypatch (pytest.MonkeyPatch): Desfaz a troca no fim do teste.

    Returns:
        list[float]: Os segundos de cada espera pedida.
    """
    pedidas: list[float] = []
    monkeypatch.setattr(time, "sleep", pedidas.append)
    return pedidas


@pytest.fixture
def saida(tmp_path: Path) -> Path:
    """
    Põe um modelo anterior no caminho de saída.

    Args:
        tmp_path (Path): A pasta do teste.

    Returns:
        Path: O caminho de saída.
    """
    caminho = tmp_path / "modelo.json"
    caminho.write_bytes(_ANTERIOR)
    return caminho


def _coletar(saida: Path) -> int:
    """
    Roda o comando de coleta.

    Args:
        saida (Path): O caminho de saída.

    Returns:
        int: O código de saída.
    """
    return main(["coletar", "--saida", str(saida)])


def _ficou_como_estava(saida: Path) -> bool:
    """
    Confere que a falha não mexeu no arquivo nem deixou outro.

    Args:
        saida (Path): O caminho de saída.

    Returns:
        bool: Se o modelo anterior está inteiro e sozinho na pasta.
    """
    return saida.read_bytes() == _ANTERIOR and list(saida.parent.iterdir()) == [saida]


# ---------------------------------------------------------------------------
# Sucesso
# ---------------------------------------------------------------------------


def test_coleta_grava_e_mostra_o_relatorio(
    saida: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    antes = datetime.now(UTC)
    assert _coletar(saida) == 0
    depois = datetime.now(UTC)

    modelo = json.loads(saida.read_bytes())
    (item,) = modelo["itens"]
    assert (item["cve"], item["motivos"], item["tecnologias"]) == (
        "CVE-2026-10001",
        ["pacote"],
        ["js"],
    )
    assert list(saida.parent.iterdir()) == [saida]
    # O modelo corta o momento em milissegundos.
    coletado_em = datetime.fromisoformat(modelo["coletado_em"])
    assert antes - timedelta(milliseconds=1) <= coletado_em <= depois

    impresso = capsys.readouterr()
    assert impresso.out.startswith(
        "Itens desde 2025-12-01: 1\nAtingem quem programa: 1\n- catálogo 2026.11.27\n"
    )
    assert "\n- js: 1\n" in impresso.out
    assert impresso.err == ""


def test_o_token_vai_a_api_e_a_mais_nenhum_lugar(
    saida: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 0
    assert [(pedido.host, pedido.cabecalhos["authorization"]) for pedido in servidor.pedidos] == [
        ("api.github.com", f"Bearer {_TOKEN}")
    ] * 2
    impresso = capsys.readouterr()
    assert impresso.out != ""
    assert _TOKEN not in impresso.out + impresso.err
    assert saida.read_bytes() != _ANTERIOR
    assert _TOKEN.encode() not in saida.read_bytes()


def test_a_falha_passageira_usa_a_espera_do_sistema(
    saida: Path, servidor: Servidor, esperas: list[float]
) -> None:
    servidor.roteirizar(
        resposta(catalogo_kev()), resposta(status=503), resposta(status=503), _AVISOS
    )
    assert _coletar(saida) == 0
    assert esperas == [2.0, 4.0]


def test_o_prazo_usa_o_relogio_que_nao_volta(
    saida: Path, servidor: Servidor, esperas: list[float], monkeypatch: pytest.MonkeyPatch
) -> None:
    instantes = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: instantes[0])

    def passar() -> None:
        instantes[0] += 30.5

    servidor.roteirizar([passar, resposta(catalogo_kev())], resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 0
    assert len(servidor.pedidos) == 3
    assert esperas == [2.0]


# ---------------------------------------------------------------------------
# Preparo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("valor", [None, ""])
def test_sem_o_token_nada_e_consultado(
    valor: str | None,
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if valor is None:
        monkeypatch.delenv("GITHUB_TOKEN")
    else:
        monkeypatch.setenv("GITHUB_TOKEN", valor)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err == "Falha na coleta: preparo: falta a variável GITHUB_TOKEN\n"
    assert impresso.out == ""
    assert servidor.pedidos == []
    assert _ficou_como_estava(saida)


def test_o_token_recusado_nao_aparece_na_mensagem(
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", f"{_TOKEN} com espaço")
    assert _coletar(saida) == 1
    assert capsys.readouterr().err == (
        "Falha na coleta: preparo: o token está vazio ou tem espaço ou caractere fora do ASCII\n"
    )
    assert servidor.pedidos == []


def test_a_pasta_que_nao_existe_e_falha_antes_da_consulta(
    tmp_path: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _coletar(tmp_path / "ausente" / "modelo.json") == 1
    assert capsys.readouterr().err == (
        "Falha na coleta: preparo: a pasta do arquivo de saída não existe\n"
    )
    assert servidor.pedidos == []
    assert list(tmp_path.iterdir()) == []


def test_a_saida_que_e_pasta_e_falha_antes_da_consulta(
    tmp_path: Path, servidor: Servidor, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _coletar(tmp_path) == 1
    assert capsys.readouterr().err == "Falha na coleta: preparo: o caminho de saída é uma pasta\n"
    assert servidor.pedidos == []


# ---------------------------------------------------------------------------
# Falha de cada etapa
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("conexoes", "mensagem"),
    [
        pytest.param(
            [resposta(status=404)], "catálogo KEV: a resposta foi 404", id="catalogo-na-rede"
        ),
        pytest.param(
            [resposta(catalogo_kev(count=7))],
            "catálogo KEV: raiz: campo count: difere do número de itens",
            id="catalogo-na-leitura",
        ),
        pytest.param(
            [resposta(catalogo_kev()), resposta(status=401)],
            "avisos do GHSA: CVE-2026-10001: a resposta foi 401",
            id="avisos-na-rede",
        ),
        pytest.param(
            [resposta(catalogo_kev()), resposta(b"{}")],
            "avisos do GHSA: CVE-2026-10001: a resposta não é uma lista",
            id="avisos-na-leitura",
        ),
        pytest.param(
            [
                resposta(
                    catalogo_kev(*(item_kev(cveID=f"CVE-2026-{n}") for n in range(20_000, 20_901)))
                )
            ],
            "avisos do GHSA: o período tem 901 CVEs, e o máximo é 900",
            id="cota",
        ),
    ],
)
def test_a_falha_de_uma_etapa_deixa_o_arquivo_intacto(
    conexoes: list[bytes],
    mensagem: str,
    saida: Path,
    servidor: Servidor,
    capsys: pytest.CaptureFixture[str],
) -> None:
    servidor.roteirizar(*conexoes)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err == f"Falha na coleta: {mensagem}\n"
    assert impresso.out == ""
    assert len(servidor.pedidos) == len(conexoes)
    assert _ficou_como_estava(saida)


def test_a_falha_da_gravacao_deixa_o_arquivo_intacto(
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def falhar(*_: Path) -> None:
        raise PermissionError(13, "negado")

    monkeypatch.setattr(os, "replace", falhar)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err == (
        "Falha na coleta: gravação do modelo: o arquivo de saída não foi gravado: negado\n"
    )
    assert impresso.out == ""
    assert _ficou_como_estava(saida)


@pytest.mark.parametrize(
    "conexao",
    [
        pytest.param([resposta(_TOKEN.encode(), 401, motivo=_TOKEN)], id="recusa"),
        pytest.param([resposta(_TOKEN.encode())], id="corpo"),
        pytest.param([resposta(catalogo_kev(catalogVersion=[_TOKEN]))], id="campo"),
        pytest.param(ConnectionResetError(_TOKEN), id="corte"),
    ],
)
def test_o_token_nao_aparece_na_saida_da_falha(
    conexao: Conexao,
    saida: Path,
    servidor: Servidor,
    esperas: list[float],
    capsys: pytest.CaptureFixture[str],
) -> None:
    servidor.repetir(conexao)
    assert _coletar(saida) == 1
    impresso = capsys.readouterr()
    assert impresso.err.startswith("Falha na coleta: catálogo KEV: ")
    assert _TOKEN not in impresso.out + impresso.err
    assert len(servidor.pedidos) == len(esperas) + 1


# ---------------------------------------------------------------------------
# Argumentos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "argumentos",
    [
        pytest.param([], id="nenhum"),
        pytest.param(["coletar"], id="sem-saida"),
        pytest.param(["coletar", "--saida"], id="sem-caminho"),
        pytest.param(["coletar", "--sai", "modelo.json"], id="abreviado"),
        pytest.param(["coletar", "--saida", "modelo.json", "sobra"], id="sobra"),
        pytest.param(["outro", "--saida", "modelo.json"], id="outro-comando"),
    ],
)
def test_o_argumento_errado_encerra_com_2(
    argumentos: list[str],
    servidor: Servidor,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as encerramento:
        main(argumentos)
    assert encerramento.value.code == 2
    assert capsys.readouterr().err.startswith("usage: python -m falhaviva")
    assert servidor.pedidos == []
    assert list(tmp_path.iterdir()) == []


def test_o_caminho_relativo_grava_na_pasta_atual(
    saida: Path, servidor: Servidor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(saida.parent)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    assert _coletar(Path("modelo.json")) == 0
    assert saida.read_bytes() != _ANTERIOR


@pytest.mark.parametrize(
    ("preparar", "codigo"),
    [
        pytest.param(lambda ambiente: ambiente.delenv("GITHUB_TOKEN"), 1, id="falha"),
        pytest.param(lambda ambiente: None, 0, id="sucesso"),
    ],
)
def test_o_modulo_encerra_com_o_codigo_do_comando(
    preparar: Callable[[pytest.MonkeyPatch], None],
    codigo: int,
    saida: Path,
    servidor: Servidor,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    preparar(monkeypatch)
    servidor.roteirizar(resposta(catalogo_kev()), _AVISOS)
    monkeypatch.setattr(sys, "argv", ["falhaviva", "coletar", "--saida", str(saida)])
    # O runpy avisa quando o módulo que vai rodar já foi importado, como foi aqui em cima.
    monkeypatch.delitem(sys.modules, "falhaviva.__main__")
    with pytest.raises(SystemExit) as encerramento:
        runpy.run_module("falhaviva", run_name="__main__")
    assert encerramento.value.code == codigo


# ---------------------------------------------------------------------------
# Relatório
# ---------------------------------------------------------------------------


def _item(cve: str, *tecnologias: Tecnologia) -> Item:
    """
    Monta um item do modelo.

    Args:
        cve (str): O identificador.
        *tecnologias (Tecnologia): As tecnologias; sem nenhuma, o item não atinge quem programa.

    Returns:
        Item: O item.
    """
    return Item(
        cve=cve,
        entrada=date(2026, 11, 27),
        fabricante="Exemplo",
        produto="Servidor",
        nome="nome",
        descricao="descrição",
        cwes=(),
        ransomware=False,
        links=(),
        avisos=(),
        motivos=(Motivo.PACOTE,) if tecnologias else (),
        tecnologias=tecnologias,
        pacotes=(),
    )


def _a_conferir(fabricante: str, produto: str) -> ItemKev:
    """
    Monta um item a conferir.

    Args:
        fabricante (str): O fabricante.
        produto (str): O produto.

    Returns:
        ItemKev: O item.
    """
    return ItemKev(
        cve="CVE-2026-10009",
        entrada=date(2026, 11, 27),
        fabricante=fabricante,
        produto=produto,
        nome="nome",
        descricao="descrição",
        cwes=(),
        ransomware=False,
        links=(),
    )


def _coleta(*itens: Item, versao: str = "2026.11.27", pendencias: Pendencias) -> Coleta:
    """
    Monta o resultado de uma coleta.

    Args:
        *itens (Item): Os itens do modelo.
        versao (str, optional): A versão do catálogo. Padrão: ``"2026.11.27"``.
        pendencias (Pendencias): As pendências.

    Returns:
        Coleta: O resultado.
    """
    momento = datetime(2026, 11, 30, tzinfo=UTC)
    modelo = Modelo(1, date(2025, 12, 1), momento, Catalogo(versao, momento), itens)
    return Coleta(modelo, pendencias)


def test_o_relatorio_inteiro() -> None:
    coleta = _coleta(
        _item("CVE-2026-10001", Tecnologia.JAVA, Tecnologia.JS),
        _item("CVE-2026-10002", Tecnologia.JS),
        _item("CVE-2026-10003"),
        pendencias=Pendencias(
            a_conferir=(_a_conferir("Fabricante", "Produto"),),
            regras_sem_uso=(Regra("Sozinho", "", None), Regra("Com", "Produto", Tecnologia.PHP)),
            ecossistemas_desconhecidos=("julia", "zig"),
        ),
    )
    assert montar_relatorio(coleta).split("\n") == [
        "Itens desde 2025-12-01: 3",
        "Atingem quem programa: 2",
        "- catálogo 2026.11.27",
        "",
        "Por tecnologia:",
        "- php: 0",
        "- java: 1",
        "- python: 0",
        "- js: 2",
        "- dotnet: 0",
        "- ci: 0",
        "- linux: 0",
        "- dados: 0",
        "- outras: 0",
        "",
        "A conferir, sem pacote nem regra do mapa: 1",
        "- CVE-2026-10009: Fabricante: Produto",
        "",
        "Regras do mapa sem uso: 2",
        "- Sozinho",
        "- Com: Produto",
        "",
        "Ecossistemas desconhecidos: 2",
        "- julia",
        "- zig",
    ]


def test_o_relatorio_sem_pendencia() -> None:
    relatorio = montar_relatorio(_coleta(pendencias=Pendencias((), (), ())))
    assert relatorio.split("\n")[-6:] == [
        "",
        "A conferir, sem pacote nem regra do mapa: 0",
        "",
        "Regras do mapa sem uso: 0",
        "",
        "Ecossistemas desconhecidos: 0",
    ]


@pytest.mark.parametrize("comando", ["::error::texto", "##[error]texto"])
def test_o_dado_da_fonte_nao_vira_comando_do_log(comando: str) -> None:
    """O runner lê ``::`` no começo da linha, depois de espaços, e ``##[`` em qualquer ponto."""
    coleta = _coleta(
        versao=comando,
        pendencias=Pendencias(
            a_conferir=(_a_conferir(comando, comando),),
            regras_sem_uso=(),
            ecossistemas_desconhecidos=(comando,),
        ),
    )
    linhas = montar_relatorio(coleta).split("\n")
    # O controle: o dado está no relatório, nos quatro lugares.
    assert sum(linha.count("error") for linha in linhas) == 4
    assert [linha for linha in linhas if linha.lstrip().startswith("::") or "##[" in linha] == []

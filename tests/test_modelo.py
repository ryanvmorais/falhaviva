"""
Testes do modelo: montagem, serialização e gravação.

Isolamento: dados montados à mão; a gravação escreve só no ``tmp_path`` do teste, e as falhas do
disco são injetadas.
"""

import json
import os
import secrets
from collections.abc import Iterator, Mapping
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import NoReturn

import pytest

from falhaviva import modelo as modulo
from falhaviva.classificacao import Classificacao, Motivo
from falhaviva.erros import ErroDeColeta
from falhaviva.explicacao import Acao, Explicacao
from falhaviva.ghsa import AvisosDaCve, Faixa, Pacote
from falhaviva.kev import CatalogoKev, ItemKev
from falhaviva.modelo import Catalogo, Item, Modelo, gravar, montar_modelo, serializar
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import TextosDoVerbete, Verbete

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Com fração de segundo, para o corte em milissegundos aparecer.
_COLETADO_EM = datetime(2026, 11, 30, 9, 8, 7, 654321, tzinfo=UTC)
_PUBLICADO_EM = datetime(2026, 11, 27, 18, 3, 12, 573300, tzinfo=UTC)

# O item mais simples que o modelo aceita, para os testes que só olham a ordem ou a gravação.
_SEM_AVISOS = AvisosDaCve((), ())
_NAO_ATINGE = Classificacao((), (), a_conferir=False)
_SEM_EXPLICACAO = Explicacao((), None, None, sem_suporte=False)

# Fora da ordem de código, para a do glossário aparecer; os itens não usam o do meio.
_VERBETES = (
    Verbete(
        "zeta", ("CWE-502",), TextosDoVerbete("Zeta", "O que é.", "O que permite.", "Como evitar.")
    ),
    Verbete("meio", ("CWE-79",), TextosDoVerbete("a", "b", "c", "d")),
    Verbete("alfa", ("CWE-9", "CWE-20"), TextosDoVerbete("Ação", "Isto.", "Aquilo.", "Assim.")),
)

# O conteúdo que uma falha na gravação tem de deixar como estava.
_ANTERIOR = b"o modelo anterior\n"

# Os campos da spec 001, na ordem dela: os da 002 vêm depois, e estes ficam onde estavam.
_RAIZ_DA_001 = ["formato", "cobertura_desde", "coletado_em", "catalogo", "itens"]
_ITEM_DA_001 = [
    "cve",
    "entrada",
    "fabricante",
    "produto",
    "nome",
    "descricao",
    "cwes",
    "ransomware",
    "links",
    "avisos",
    "atinge",
    "motivos",
    "tecnologias",
    "pacotes",
]

# Um item de cada tipo, com acento, e todos os campos preenchidos no primeiro.
_JSON_ESPERADO = """\
{
  "formato": 1,
  "cobertura_desde": "2025-12-01",
  "coletado_em": "2026-11-30T09:08:07.654Z",
  "catalogo": {
    "versao": "2026.11.27",
    "publicado_em": "2026-11-27T18:03:12.573Z"
  },
  "itens": [
    {
      "cve": "CVE-2026-10001",
      "entrada": "2026-11-27",
      "fabricante": "Exemplo",
      "produto": "Servidor",
      "nome": "Nome com acento: ação",
      "descricao": "Descrição",
      "cwes": [
        "CWE-502",
        "CWE-20"
      ],
      "ransomware": true,
      "links": [
        "https://example.com/z",
        "https://example.com/a"
      ],
      "avisos": [
        "https://github.com/advisories/GHSA-jfh8-c2jp-5v3q"
      ],
      "atinge": true,
      "motivos": [
        "mapa",
        "pacote"
      ],
      "tecnologias": [
        "java",
        "js"
      ],
      "pacotes": [
        {
          "ecossistema": "npm",
          "nome": "exemplo",
          "faixas": [
            {
              "versoes": ">= 2.0.0, < 2.1.0",
              "corrigida": "2.1.0"
            },
            {
              "versoes": "< 1.0.0",
              "corrigida": null
            }
          ]
        }
      ],
      "tipos": [
        "zeta",
        "alfa"
      ],
      "resumo": {
        "pt": "O resumo, com acento."
      },
      "acao": "atualizar",
      "sem_suporte": true
    },
    {
      "cve": "CVE-2026-10002",
      "entrada": "2026-11-26",
      "fabricante": "Outro",
      "produto": "Roteador",
      "nome": "Nome",
      "descricao": "Descrição",
      "cwes": [],
      "ransomware": false,
      "links": [],
      "avisos": [],
      "atinge": false,
      "motivos": [],
      "tecnologias": [],
      "pacotes": [],
      "tipos": [],
      "resumo": {},
      "acao": null,
      "sem_suporte": false
    }
  ],
  "glossario": [
    {
      "codigo": "alfa",
      "cwes": [
        "CWE-9",
        "CWE-20"
      ],
      "pt": {
        "nome": "Ação",
        "o_que_e": "Isto.",
        "o_que_permite": "Aquilo.",
        "como_evitar": "Assim."
      }
    },
    {
      "codigo": "zeta",
      "cwes": [
        "CWE-502"
      ],
      "pt": {
        "nome": "Zeta",
        "o_que_e": "O que é.",
        "o_que_permite": "O que permite.",
        "como_evitar": "Como evitar."
      }
    }
  ]
}
"""


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _item_kev(cve: str, entrada: date = date(2026, 11, 27)) -> ItemKev:
    """
    Monta um item do catálogo com os campos mínimos.

    Args:
        cve (str): A CVE.
        entrada (date, optional): A data de entrada. Padrão: 27 de novembro de 2026.

    Returns:
        ItemKev: O item.
    """
    return ItemKev(
        cve=cve,
        entrada=entrada,
        fabricante="Outro",
        produto="Roteador",
        nome="Nome",
        descricao="Descrição",
        cwes=(),
        ransomware=False,
        links=(),
    )


def _catalogo(*itens: ItemKev) -> CatalogoKev:
    """
    Monta um catálogo.

    Args:
        *itens (ItemKev): Os itens do período.

    Returns:
        CatalogoKev: O catálogo, sem os produtos, que o modelo não lê.
    """
    return CatalogoKev("2026.11.27", _PUBLICADO_EM, itens, ())


def _montar(*itens: ItemKev, explicacoes: Mapping[str, Explicacao] | None = None) -> Modelo:
    """
    Monta um modelo com itens sem avisos e sem motivo.

    Args:
        *itens (ItemKev): Os itens, na ordem da fonte.
        explicacoes (Mapping[str, Explicacao] | None, optional): A explicação de cada CVE; a que
            não está aqui é vazia. Padrão: ``None``, todas vazias.

    Returns:
        Modelo: O modelo.
    """
    return montar_modelo(
        _catalogo(*itens),
        {item.cve: _SEM_AVISOS for item in itens},
        {item.cve: _NAO_ATINGE for item in itens},
        {item.cve: _SEM_EXPLICACAO for item in itens} | dict(explicacoes or {}),
        _VERBETES,
        _COLETADO_EM,
    )


def _montar_vazio(coletado_em: datetime) -> Modelo:
    """
    Monta um modelo sem itens.

    Args:
        coletado_em (datetime): O momento da coleta.

    Returns:
        Modelo: O modelo.
    """
    return montar_modelo(_catalogo(), {}, {}, {}, (), coletado_em)


def _montar_completo(explicacao: Explicacao | None = None) -> Modelo:
    """
    Monta o modelo que dá o ``_JSON_ESPERADO``.

    Args:
        explicacao (Explicacao | None, optional): A explicação do primeiro item, no lugar da
            completa. Padrão: ``None``, a completa.

    Returns:
        Modelo: O modelo.
    """
    itens = [
        ItemKev(
            cve="CVE-2026-10001",
            entrada=date(2026, 11, 27),
            fabricante="Exemplo",
            produto="Servidor",
            nome="Nome com acento: ação",
            descricao="Descrição",
            cwes=("CWE-502", "CWE-20"),
            ransomware=True,
            links=("https://example.com/z", "https://example.com/a"),
        ),
        _item_kev("CVE-2026-10002", date(2026, 11, 26)),
    ]
    avisos = {
        "CVE-2026-10001": AvisosDaCve(
            ("https://github.com/advisories/GHSA-jfh8-c2jp-5v3q",),
            (
                Pacote(
                    "npm",
                    "exemplo",
                    (Faixa(">= 2.0.0, < 2.1.0", "2.1.0"), Faixa("< 1.0.0", None)),
                ),
            ),
        ),
        "CVE-2026-10002": _SEM_AVISOS,
    }
    classificacoes = {
        "CVE-2026-10001": Classificacao(
            (Motivo.MAPA, Motivo.PACOTE), (Tecnologia.JAVA, Tecnologia.JS), a_conferir=False
        ),
        "CVE-2026-10002": _NAO_ATINGE,
    }
    completa = Explicacao(
        ("zeta", "alfa"), "O resumo, com acento.", Acao.ATUALIZAR, sem_suporte=True
    )
    explicacoes = {"CVE-2026-10001": explicacao or completa, "CVE-2026-10002": _SEM_EXPLICACAO}
    return montar_modelo(
        _catalogo(*itens), avisos, classificacoes, explicacoes, _VERBETES, _COLETADO_EM
    )


# ---------------------------------------------------------------------------
# Montagem
# ---------------------------------------------------------------------------


def test_monta_o_modelo_com_o_cabecalho_e_o_item() -> None:
    modelo = _montar_completo()
    assert modelo == Modelo(
        formato=1,
        cobertura_desde=date(2025, 12, 1),
        coletado_em=_COLETADO_EM,
        catalogo=Catalogo("2026.11.27", _PUBLICADO_EM),
        itens=(
            Item(
                cve="CVE-2026-10001",
                entrada=date(2026, 11, 27),
                fabricante="Exemplo",
                produto="Servidor",
                nome="Nome com acento: ação",
                descricao="Descrição",
                cwes=("CWE-502", "CWE-20"),
                ransomware=True,
                links=("https://example.com/z", "https://example.com/a"),
                avisos=("https://github.com/advisories/GHSA-jfh8-c2jp-5v3q",),
                motivos=(Motivo.MAPA, Motivo.PACOTE),
                tecnologias=(Tecnologia.JAVA, Tecnologia.JS),
                pacotes=(
                    Pacote(
                        "npm",
                        "exemplo",
                        (Faixa(">= 2.0.0, < 2.1.0", "2.1.0"), Faixa("< 1.0.0", None)),
                    ),
                ),
                tipos=("zeta", "alfa"),
                resumo="O resumo, com acento.",
                acao=Acao.ATUALIZAR,
                sem_suporte=True,
            ),
            Item(
                cve="CVE-2026-10002",
                entrada=date(2026, 11, 26),
                fabricante="Outro",
                produto="Roteador",
                nome="Nome",
                descricao="Descrição",
                cwes=(),
                ransomware=False,
                links=(),
                avisos=(),
                motivos=(),
                tecnologias=(),
                pacotes=(),
                tipos=(),
                resumo=None,
                acao=None,
                sem_suporte=False,
            ),
        ),
        glossario=(_VERBETES[2], _VERBETES[0]),
    )


def test_ordena_da_entrada_mais_recente_para_a_mais_antiga() -> None:
    modelo = _montar(
        _item_kev("CVE-2026-10001", date(2026, 1, 31)),
        _item_kev("CVE-2026-10003", date(2026, 11, 2)),
        _item_kev("CVE-2026-10002", date(2025, 12, 31)),
        _item_kev("CVE-2026-10004", date(2026, 2, 1)),
    )
    assert [item.cve for item in modelo.itens] == [
        "CVE-2026-10003",
        "CVE-2026-10004",
        "CVE-2026-10001",
        "CVE-2026-10002",
    ]


def test_na_mesma_data_ordena_a_cve_como_numero() -> None:
    """Como texto, a CVE-2026-100000 viria antes da CVE-2026-20000."""
    fora_de_ordem = [
        "CVE-2026-100000",
        "CVE-2026-20000",
        "CVE-2025-999999",
        "CVE-2026-9999",
        "CVE-1999-0001",
    ]
    modelo = _montar(*(_item_kev(cve) for cve in fora_de_ordem))
    assert [item.cve for item in modelo.itens] == [
        "CVE-1999-0001",
        "CVE-2025-999999",
        "CVE-2026-9999",
        "CVE-2026-20000",
        "CVE-2026-100000",
    ]


def test_zeros_a_esquerda_nao_deixam_a_ordem_com_a_fonte() -> None:
    curta, longa = _item_kev("CVE-2026-0012"), _item_kev("CVE-2026-00012")
    esperada = ["CVE-2026-00012", "CVE-2026-0012"]
    assert [item.cve for item in _montar(curta, longa).itens] == esperada
    assert [item.cve for item in _montar(longa, curta).itens] == esperada


def test_converte_o_momento_da_coleta_para_utc() -> None:
    em_brasilia = datetime(2026, 11, 30, 6, 8, 7, tzinfo=timezone(timedelta(hours=-3)))
    modelo = _montar_vazio(em_brasilia)
    assert modelo.coletado_em == datetime(2026, 11, 30, 9, 8, 7, tzinfo=UTC)
    assert modelo.coletado_em.tzinfo is UTC


def test_recusa_o_momento_da_coleta_sem_fuso() -> None:
    with pytest.raises(ValueError, match=r"^o momento da coleta não tem fuso$"):
        _montar_vazio(datetime(2026, 11, 30))


@pytest.mark.parametrize("falta", ["avisos", "classificação", "explicação"])
def test_a_cve_sem_avisos_sem_classificacao_ou_sem_explicacao_e_erro(falta: str) -> None:
    item = _item_kev("CVE-2026-10001")
    avisos = {} if falta == "avisos" else {item.cve: _SEM_AVISOS}
    classificacoes = {} if falta == "classificação" else {item.cve: _NAO_ATINGE}
    explicacoes = {} if falta == "explicação" else {item.cve: _SEM_EXPLICACAO}
    with pytest.raises(KeyError, match="CVE-2026-10001"):
        montar_modelo(_catalogo(item), avisos, classificacoes, explicacoes, _VERBETES, _COLETADO_EM)


@pytest.mark.parametrize("motivo", list(Motivo))
def test_atinge_quando_ha_motivo(motivo: Motivo) -> None:
    item = _item_kev("CVE-2026-10001")
    (com_motivo,) = montar_modelo(
        _catalogo(item),
        {item.cve: _SEM_AVISOS},
        {item.cve: Classificacao((motivo,), (Tecnologia.PHP,), a_conferir=False)},
        {item.cve: _SEM_EXPLICACAO},
        _VERBETES,
        _COLETADO_EM,
    ).itens
    (sem_motivo,) = _montar(item).itens
    assert com_motivo.atinge is True
    assert sem_motivo.atinge is False


@pytest.mark.parametrize(
    ("tipos", "glossario"),
    [
        pytest.param([(), ()], [], id="nenhum"),
        pytest.param([("meio",), ()], ["meio"], id="um"),
        pytest.param([("zeta",), ("alfa",)], ["alfa", "zeta"], id="um-de-cada-item"),
        pytest.param([("zeta", "alfa"), ()], ["alfa", "zeta"], id="os-dois-do-mesmo"),
        pytest.param([("meio",), ("meio", "alfa")], ["alfa", "meio"], id="repetido"),
    ],
)
def test_o_glossario_tem_so_os_verbetes_usados_em_ordem_de_codigo(
    tipos: list[tuple[str, ...]], glossario: list[str]
) -> None:
    explicacoes = {
        f"CVE-2026-{numero}": Explicacao(codigos, None, Acao.AVISO, sem_suporte=False)
        for numero, codigos in enumerate(tipos, start=10_001)
    }
    modelo = _montar(*map(_item_kev, explicacoes), explicacoes=explicacoes)
    assert [verbete.codigo for verbete in modelo.glossario] == glossario


def test_o_tipo_sem_verbete_e_erro() -> None:
    item = _item_kev("CVE-2026-10001")
    explicacao = Explicacao(("ausente",), None, Acao.AVISO, sem_suporte=False)
    with pytest.raises(KeyError, match="ausente"):
        _montar(item, explicacoes={item.cve: explicacao})


# ---------------------------------------------------------------------------
# Serialização
# ---------------------------------------------------------------------------


def test_serializa_todos_os_campos_na_ordem_fixa() -> None:
    """Os bytes inteiros: UTF-8 sem escape, fim de linha, recuo e nova linha no fim."""
    assert serializar(_montar_completo()) == _JSON_ESPERADO.encode()


def test_o_ingles_de_um_verbete_entra_depois_do_portugues() -> None:
    """Só o verbete que o tem muda; o ``_JSON_ESPERADO`` é o controle, sem ele."""
    completo = _montar_completo()
    alfa, zeta = completo.glossario
    com_ingles = replace(alfa, en=TextosDoVerbete("Action", "This.", "That.", "So."))
    esperado = _JSON_ESPERADO.replace(
        '        "como_evitar": "Assim."\n      }\n',
        '        "como_evitar": "Assim."\n      },\n'
        '      "en": {\n'
        '        "nome": "Action",\n'
        '        "o_que_e": "This.",\n'
        '        "o_que_permite": "That.",\n'
        '        "como_evitar": "So."\n'
        "      }\n",
    )
    assert esperado != _JSON_ESPERADO
    assert serializar(replace(completo, glossario=(com_ingles, zeta))) == esperado.encode()


def test_a_explicacao_nao_mexe_nos_campos_da_spec_001() -> None:
    """O controle é o mesmo item sem explicação: só o que vem depois dos campos da 001 muda."""
    explicado = json.loads(serializar(_montar_completo()))
    sem_explicacao = json.loads(serializar(_montar_completo(_SEM_EXPLICACAO)))
    assert explicado["formato"] == 1
    for lido in (explicado, sem_explicacao):
        assert list(lido) == [*_RAIZ_DA_001, "glossario"]
        for item in lido["itens"]:
            assert list(item) == [*_ITEM_DA_001, "tipos", "resumo", "acao", "sem_suporte"]

    com, sem = explicado["itens"][0], sem_explicacao["itens"][0]
    assert {campo: com[campo] for campo in _ITEM_DA_001} == {
        campo: sem[campo] for campo in _ITEM_DA_001
    }
    assert [campo for campo in com if com[campo] != sem[campo]] == [
        "tipos",
        "resumo",
        "acao",
        "sem_suporte",
    ]


@pytest.mark.parametrize("acao", list(Acao))
def test_o_item_explicado_sem_resumo_sai_com_a_acao(acao: Acao) -> None:
    explicacao = Explicacao((), None, acao, sem_suporte=False)
    item = json.loads(serializar(_montar_completo(explicacao)))["itens"][0]
    assert (item["atinge"], item["resumo"], item["acao"]) == (True, {}, acao.value)


def test_o_json_le_de_volta_com_os_mesmos_valores() -> None:
    lido = json.loads(serializar(_montar_completo()))
    assert [item["cve"] for item in lido["itens"]] == ["CVE-2026-10001", "CVE-2026-10002"]
    assert datetime.fromisoformat(lido["coletado_em"]) == _COLETADO_EM.replace(microsecond=654000)


def test_o_momento_sem_fracao_sai_com_a_mesma_largura() -> None:
    modelo = _montar_vazio(_COLETADO_EM.replace(microsecond=0))
    assert json.loads(serializar(modelo))["coletado_em"] == "2026-11-30T09:08:07.000Z"


# ---------------------------------------------------------------------------
# Gravação
# ---------------------------------------------------------------------------


def test_duas_gravacoes_com_a_entrada_embaralhada_dao_os_mesmos_bytes(tmp_path: Path) -> None:
    itens = [
        _item_kev(f"CVE-{ano}-{sequencia}", date(2026, 11, dia))
        for dia, ano in [(1, 2025), (1, 2026), (2, 2024)]
        for sequencia in (9999, 10000, 100000)
    ]
    embaralhados = [*itens[1::2], *itens[::2]]
    # Os três verbetes, cada um usado por mais de um item.
    explicacoes = {
        item.cve: Explicacao((verbete.codigo,), "O resumo.", Acao.AVISO, sem_suporte=False)
        for item, verbete in zip(itens, _VERBETES * 3, strict=True)
    }

    gravar(_montar(*itens, explicacoes=explicacoes), tmp_path / "a.json")
    gravar(_montar(*embaralhados, explicacoes=explicacoes), tmp_path / "b.json")
    primeiro = (tmp_path / "a.json").read_bytes()
    assert (tmp_path / "b.json").read_bytes() == primeiro
    lido = json.loads(primeiro)
    assert len(lido["itens"]) == len(itens)
    assert len(lido["glossario"]) == len(_VERBETES)


def test_grava_um_arquivo_novo_sem_deixar_temporario(tmp_path: Path) -> None:
    destino = tmp_path / "modelo.json"
    gravar(_montar_completo(), destino)
    assert destino.read_bytes() == _JSON_ESPERADO.encode()
    assert list(tmp_path.iterdir()) == [destino]


def test_troca_o_arquivo_que_ja_existia(tmp_path: Path) -> None:
    destino = tmp_path / "modelo.json"
    destino.write_bytes(_ANTERIOR)
    modelo = _montar()
    gravar(modelo, destino)
    assert destino.read_bytes() == serializar(modelo)
    assert list(tmp_path.iterdir()) == [destino]


def test_o_temporario_fica_na_pasta_do_destino_e_esta_pronto_na_troca(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Noutra pasta, a troca poderia cruzar discos e deixar de ser atômica."""
    trocas: list[tuple[Path, Path, bytes]] = []
    trocar = os.replace

    def espiar(origem: Path, alvo: Path) -> None:
        trocas.append((origem, alvo, origem.read_bytes()))
        trocar(origem, alvo)

    monkeypatch.setattr(os, "replace", espiar)
    destino = tmp_path / "modelo.json"
    modelo = _montar()
    gravar(modelo, destino)
    ((origem, alvo, conteudo),) = trocas
    assert origem.parent == tmp_path
    assert origem != destino
    assert alvo == destino
    assert conteudo == serializar(modelo)


def test_um_arquivo_com_o_nome_do_temporario_nao_e_sobrescrito(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(secrets, "token_hex", lambda quantos: f"fixo{quantos}")
    vizinho = tmp_path / ".modelo.json.fixo8.tmp"
    vizinho.write_bytes(b"de outra pessoa")
    with pytest.raises(ErroDeColeta):
        gravar(_montar(), tmp_path / "modelo.json")
    assert vizinho.read_bytes() == b"de outra pessoa"


# ---------------------------------------------------------------------------
# Falha na gravação
# ---------------------------------------------------------------------------


@pytest.fixture
def destino(tmp_path: Path) -> Iterator[Path]:
    """
    Um arquivo anterior, que qualquer falha tem de deixar intacto e sem temporário ao lado.

    Args:
        tmp_path (Path): A pasta do teste.

    Yields:
        Path: O caminho do arquivo.
    """
    caminho = tmp_path / "modelo.json"
    caminho.write_bytes(_ANTERIOR)
    yield caminho
    assert caminho.read_bytes() == _ANTERIOR
    assert list(tmp_path.iterdir()) == [caminho]


def test_a_falha_na_serializacao_deixa_o_anterior(
    destino: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def falhar(_: Modelo) -> bytes:
        raise RuntimeError("falha injetada")

    monkeypatch.setattr(modulo, "serializar", falhar)
    with pytest.raises(RuntimeError, match="falha injetada"):
        gravar(_montar(), destino)


def test_a_falha_na_troca_deixa_o_anterior(destino: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    temporarios: list[Path] = []

    def falhar(origem: Path, _: Path) -> None:
        # O temporário existe neste ponto: a limpeza conferida pela fixture tem o que apagar.
        assert origem.is_file()
        temporarios.append(origem)
        raise PermissionError(13, "acesso negado")

    monkeypatch.setattr(os, "replace", falhar)
    with pytest.raises(ErroDeColeta) as falha:
        gravar(_montar(), destino)
    assert str(falha.value) == (
        "gravação do modelo: o arquivo de saída não foi gravado: acesso negado"
    )
    assert falha.value.__cause__ is None
    assert falha.value.__suppress_context__
    assert len(temporarios) == 1


def test_a_falha_na_escrita_deixa_o_anterior(
    destino: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    escrever = Path.write_bytes
    escritos: list[Path] = []

    def escrever_e_falhar(caminho: Path, conteudo: bytes) -> NoReturn:
        # Uma parte chega ao disco antes da falha, como num disco que enche.
        escrever(caminho, conteudo[:5])
        escritos.append(caminho)
        raise OSError(28, "disco cheio")

    monkeypatch.setattr(Path, "write_bytes", escrever_e_falhar)
    with pytest.raises(ErroDeColeta) as falha:
        gravar(_montar(), destino)
    assert falha.value.mensagem == "o arquivo de saída não foi gravado: disco cheio"
    assert len(escritos) == 1
    assert escritos[0] != destino


def test_a_interrupcao_na_troca_nao_deixa_o_temporario(
    destino: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interromper(origem: Path, _: Path) -> None:
        assert origem.is_file()
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", interromper)
    with pytest.raises(KeyboardInterrupt):
        gravar(_montar(), destino)


def test_a_falha_na_limpeza_nao_esconde_a_primeira(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    limpezas: list[Path] = []

    def falhar_na_troca(*_: Path) -> None:
        raise PermissionError(13, "a primeira")

    def falhar_na_limpeza(caminho: Path, *, missing_ok: bool) -> None:
        limpezas.append(caminho)
        raise PermissionError(13, f"a segunda, com missing_ok={missing_ok}")

    monkeypatch.setattr(os, "replace", falhar_na_troca)
    monkeypatch.setattr(Path, "unlink", falhar_na_limpeza)
    with pytest.raises(ErroDeColeta, match=r"a primeira$"):
        gravar(_montar(), tmp_path / "modelo.json")
    assert len(limpezas) == 1


def test_a_pasta_que_nao_existe_e_falha_da_gravacao(tmp_path: Path) -> None:
    with pytest.raises(ErroDeColeta, match=r"^gravação do modelo: o arquivo de saída não foi"):
        gravar(_montar(), tmp_path / "ausente" / "modelo.json")
    assert list(tmp_path.iterdir()) == []


def test_o_destino_que_e_pasta_e_falha_da_gravacao(tmp_path: Path) -> None:
    pasta = tmp_path / "modelo.json"
    pasta.mkdir()
    with pytest.raises(ErroDeColeta, match=r"^gravação do modelo: o arquivo de saída não foi"):
        gravar(_montar(), pasta)
    assert list(tmp_path.iterdir()) == [pasta]

"""
Testes da leitura do catálogo KEV.

Isolamento: funções puras sobre respostas montadas por ``construtores.py``; nada é lido do disco nem
da rede. Cada recusa troca um campo do catálogo aceito e confere a mensagem inteira.
"""

from datetime import UTC, date, datetime

import pytest

from falhaviva.erros import ErroDeColeta
from falhaviva.kev import COBERTURA_DESDE, CatalogoKev, ItemKev, Produto, ler_catalogo
from tests.construtores import AUSENTE, catalogo_kev, em_bytes, item_kev

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _mensagem(corpo: bytes) -> str:
    """
    Lê um catálogo que deve ser recusado e devolve a mensagem.

    Args:
        corpo (bytes): O catálogo.

    Returns:
        str: O texto da exceção.
    """
    with pytest.raises(ErroDeColeta) as falha:
        ler_catalogo(corpo)
    return str(falha.value)


def _ler_item(**campos: object) -> ItemKev:
    """
    Lê um catálogo com um item só, dentro do período.

    Args:
        **campos (object): Os campos do item a trocar.

    Returns:
        ItemKev: O item lido.
    """
    (item,) = ler_catalogo(catalogo_kev(item_kev(**campos))).itens
    return item


# ---------------------------------------------------------------------------
# Catálogo aceito
# ---------------------------------------------------------------------------


def test_le_o_catalogo_inteiro() -> None:
    assert ler_catalogo(catalogo_kev()) == CatalogoKev(
        versao="2026.11.27",
        publicado_em=datetime(2026, 11, 27, 18, 3, 12, 573300, tzinfo=UTC),
        itens=(
            ItemKev(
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
            ),
        ),
        produtos=(Produto("Exemplo", "Servidor"),),
    )


def test_le_so_os_campos_que_o_modelo_usa() -> None:
    """Campo desconhecido, e campo conhecido que não vai ao modelo, não mudam a leitura."""
    esperado = ler_catalogo(catalogo_kev())
    item = item_kev(
        novo={"a": [1]},
        dueDate=AUSENTE,
        requiredAction=7,
        forensicTriage=None,
    )
    assert ler_catalogo(catalogo_kev(item, title=AUSENTE, outro="x")) == esperado


def test_mantem_a_ordem_da_fonte() -> None:
    itens = [
        item_kev(cveID=f"CVE-2026-1000{n}", product=f"Produto {n}", dateAdded=data)
        for n, data in [(2, "2026-01-02"), (1, "2026-03-01"), (3, "2026-02-01")]
    ]
    catalogo = ler_catalogo(catalogo_kev(*itens))
    assert [item.cve for item in catalogo.itens] == [
        "CVE-2026-10002",
        "CVE-2026-10001",
        "CVE-2026-10003",
    ]
    assert [produto.produto for produto in catalogo.produtos] == [
        "Produto 2",
        "Produto 1",
        "Produto 3",
    ]


# ---------------------------------------------------------------------------
# Catálogo recusado
# ---------------------------------------------------------------------------


def test_recusa_o_que_nao_e_json() -> None:
    assert _mensagem(b"<html>") == "catálogo KEV: a resposta não é um JSON válido em UTF-8"


def test_recusa_a_raiz_que_nao_e_objeto() -> None:
    assert _mensagem(em_bytes([item_kev()])) == "catálogo KEV: raiz: não é um objeto"


@pytest.mark.parametrize("count", [0, 1, 3])
def test_recusa_a_contagem_que_difere_dos_itens(count: int) -> None:
    itens = [item_kev(), item_kev(cveID="CVE-2026-10002")]
    assert len(ler_catalogo(catalogo_kev(*itens, count=2)).itens) == 2
    assert _mensagem(catalogo_kev(*itens, count=count)) == (
        "catálogo KEV: raiz: campo count: difere do número de itens"
    )


def test_recusa_o_catalogo_vazio() -> None:
    assert _mensagem(catalogo_kev(vulnerabilities=[], count=0)) == (
        "catálogo KEV: raiz: campo vulnerabilities: está vazio"
    )


@pytest.mark.parametrize("data", ["2026-11-27", "2020-01-01"])
def test_recusa_a_cve_repetida_dentro_e_fora_do_periodo(data: str) -> None:
    # As duas cópias com a mesma data: uma dentro do período acharia a repetição pela outra.
    itens = [item_kev(dateAdded=data), item_kev(cveID="CVE-2026-10002"), item_kev(dateAdded=data)]
    assert _mensagem(catalogo_kev(*itens)) == ("catálogo KEV: item 3: CVE-2026-10001 está repetida")


@pytest.mark.parametrize(
    ("campo", "valor", "motivo"),
    [
        ("catalogVersion", AUSENTE, "não existe"),
        ("catalogVersion", 20261127, "não é texto"),
        ("catalogVersion", "1" * 31, "passa de 30 caracteres"),
        ("dateReleased", AUSENTE, "não existe"),
        ("count", AUSENTE, "não existe"),
        ("count", "1", "não é um número inteiro"),
        ("vulnerabilities", AUSENTE, "não existe"),
        ("vulnerabilities", {}, "não é uma lista"),
    ],
)
def test_recusa_um_campo_da_raiz_fora_da_forma(campo: str, valor: object, motivo: str) -> None:
    assert _mensagem(catalogo_kev(**{campo: valor})) == (
        f"catálogo KEV: raiz: campo {campo}: {motivo}"
    )


# ---------------------------------------------------------------------------
# Data de publicação
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("2026-11-27T18:03:12Z", datetime(2026, 11, 27, 18, 3, 12, tzinfo=UTC)),
        ("2026-11-27T18:03:12.199Z", datetime(2026, 11, 27, 18, 3, 12, 199000, tzinfo=UTC)),
        # Com outro fuso, o momento vira UTC, e o dia muda.
        ("2026-11-27T23:03:12-05:00", datetime(2026, 11, 28, 4, 3, 12, tzinfo=UTC)),
    ],
)
def test_le_a_data_de_publicacao_em_utc(texto: str, esperado: datetime) -> None:
    publicado_em = ler_catalogo(catalogo_kev(dateReleased=texto)).publicado_em
    # Datas com fuso comparam igual em qualquer fuso: o UTC é conferido à parte.
    assert (publicado_em, publicado_em.tzinfo) == (esperado, UTC)


@pytest.mark.parametrize(
    "texto",
    [
        # Sem fuso, o momento dependeria do relógio da máquina.
        "2026-11-27T18:03:12",
        "2026-11-27",
        "2026-13-27T18:03:12Z",
        "2026-W48-5T18:03:12Z",
        "20261127T180312Z",
        "2026-11-27T18:03:12Z ",
        # Fuso com segundos: o fromisoformat o aceita.
        "2026-11-27T18:03:12+05:00:30",
        # Fora do intervalo de anos depois da conversão para UTC.
        "0001-01-01T00:00:00+05:00",
        "9999-12-31T23:59:59-05:00",
    ],
)
def test_recusa_a_data_de_publicacao_fora_da_forma(texto: str) -> None:
    assert _mensagem(catalogo_kev(dateReleased=texto)) == (
        "catálogo KEV: raiz: campo dateReleased: não é uma data com hora e fuso"
    )


# ---------------------------------------------------------------------------
# Período
# ---------------------------------------------------------------------------


def test_a_cobertura_comeca_em_1o_de_dezembro_de_2025() -> None:
    assert date(2025, 12, 1) == COBERTURA_DESDE


def test_cobre_a_data_inicial_e_o_que_vem_depois() -> None:
    itens = [
        item_kev(cveID="CVE-2025-10030", dateAdded="2025-11-30"),
        item_kev(cveID="CVE-2025-10001", dateAdded="2025-12-01"),
        item_kev(cveID="CVE-2025-10002", dateAdded="2025-12-02"),
    ]
    catalogo = ler_catalogo(catalogo_kev(*itens))
    assert [item.cve for item in catalogo.itens] == ["CVE-2025-10001", "CVE-2025-10002"]
    # O catálogo inteiro foi lido: o item anterior está entre os produtos.
    assert len(catalogo.produtos) == 3


def test_usa_a_data_inicial_recebida() -> None:
    corpo = catalogo_kev(item_kev(dateAdded="2024-05-05"))
    assert ler_catalogo(corpo).itens == ()
    assert len(ler_catalogo(corpo, desde=date(2024, 5, 5)).itens) == 1


# ---------------------------------------------------------------------------
# Identificador e data de todos os itens
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("data", ["2026-11-27", "2020-01-01"])
@pytest.mark.parametrize(
    ("campo", "valor", "motivo"),
    [
        ("cveID", AUSENTE, "não existe"),
        ("cveID", 7, "não é texto"),
        ("cveID", "cve-2026-10001", "não é um identificador CVE"),
        ("cveID", "CVE-2026-10001/../x", "não é um identificador CVE"),
        ("cveID", "CVE-2026-10001\n", "tem caractere de controle ou de formatação"),
    ],
)
def test_recusa_o_identificador_fora_da_forma(
    data: str, campo: str, valor: object, motivo: str
) -> None:
    itens = [item_kev(cveID="CVE-2026-10002"), item_kev(dateAdded=data, **{campo: valor})]
    assert _mensagem(catalogo_kev(*itens)) == f"catálogo KEV: item 2: campo {campo}: {motivo}"


@pytest.mark.parametrize(
    ("valor", "motivo"),
    [
        (AUSENTE, "não existe"),
        (20261127, "não é texto"),
        ("2026-02-30", "não é uma data AAAA-MM-DD"),
        ("27/11/2026", "não é uma data AAAA-MM-DD"),
        # Formas da ISO 8601 que o fromisoformat aceita.
        ("20261127", "não é uma data AAAA-MM-DD"),
        ("2026-W48-5", "não é uma data AAAA-MM-DD"),
        ("2026-11-27 ", "não é uma data AAAA-MM-DD"),
    ],
)
def test_recusa_a_data_de_entrada_fora_da_forma(valor: object, motivo: str) -> None:
    itens = [item_kev(cveID="CVE-2026-10002"), item_kev(dateAdded=valor)]
    assert _mensagem(catalogo_kev(*itens)) == f"catálogo KEV: item 2: campo dateAdded: {motivo}"


@pytest.mark.parametrize("valor", ["CVE-2026-10001", None, ["a"]])
def test_recusa_o_item_que_nao_e_objeto(valor: object) -> None:
    assert _mensagem(catalogo_kev(item_kev(), valor)) == "catálogo KEV: item 2: não é um objeto"


# ---------------------------------------------------------------------------
# Campos do período
# ---------------------------------------------------------------------------


# Cada campo de texto do período, com o teto dele.
_TETOS = [
    ("vendorProject", 100),
    ("product", 300),
    ("vulnerabilityName", 300),
    ("shortDescription", 4_000),
    ("notes", 8_000),
]


@pytest.mark.parametrize(("campo", "teto"), _TETOS)
def test_cada_texto_vai_ate_o_teto(campo: str, teto: int) -> None:
    item = _ler_item(**{campo: "x" * teto})
    if campo != "notes":  # das notas só saem os links
        lido = {
            "vendorProject": item.fabricante,
            "product": item.produto,
            "vulnerabilityName": item.nome,
            "shortDescription": item.descricao,
        }[campo]
        assert lido == "x" * teto
    assert _mensagem(catalogo_kev(item_kev(**{campo: "x" * (teto + 1)}))) == (
        f"catálogo KEV: CVE-2026-10001: campo {campo}: passa de {teto} caracteres"
    )


@pytest.mark.parametrize(
    ("valor", "motivo"),
    [
        (AUSENTE, "não existe"),
        (None, "não é texto"),
        ("a\x1b[31mb", "tem caractere de controle ou de formatação"),
    ],
)
@pytest.mark.parametrize("campo", [campo for campo, _ in _TETOS])
def test_recusa_um_texto_fora_da_forma(campo: str, valor: object, motivo: str) -> None:
    assert _mensagem(catalogo_kev(item_kev(**{campo: valor}))) == (
        f"catálogo KEV: CVE-2026-10001: campo {campo}: {motivo}"
    )


@pytest.mark.parametrize("campo", [campo for campo, _ in _TETOS if campo != "notes"])
def test_recusa_um_texto_em_branco(campo: str) -> None:
    assert _mensagem(catalogo_kev(item_kev(**{campo: " "}))) == (
        f"catálogo KEV: CVE-2026-10001: campo {campo}: está em branco"
    )


def test_aceita_as_notas_vazias() -> None:
    assert _ler_item(notes="").links == ()


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("vulnerabilityName", AUSENTE),
        ("shortDescription", None),
        ("notes", 7),
        ("cwes", ["x"]),
        ("knownRansomwareCampaignUse", "x"),
    ],
)
def test_nao_confere_os_demais_campos_antes_do_periodo(campo: str, valor: object) -> None:
    antigo = item_kev(dateAdded="2025-11-30", **{campo: valor})
    assert ler_catalogo(catalogo_kev(antigo)).produtos == (Produto("Exemplo", "Servidor"),)
    # O mesmo campo, no período, derruba a leitura.
    assert f": campo {campo}: " in _mensagem(catalogo_kev(item_kev(**{campo: valor})))


@pytest.mark.parametrize("campo", ["vendorProject", "product"])
def test_confere_o_produto_tambem_antes_do_periodo(campo: str) -> None:
    antigo = item_kev(dateAdded="2025-11-30", **{campo: "a\x00"})
    assert _mensagem(catalogo_kev(antigo)) == (
        f"catálogo KEV: CVE-2026-10001: campo {campo}: "
        "tem caractere de controle ou de formatação"
    )


# ---------------------------------------------------------------------------
# CWEs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cwes", [[], ["CWE-79"], ["CWE-502", "CWE-20"], [f"CWE-{n}" for n in range(50)]]
)
def test_le_os_cwes_na_ordem_da_fonte(cwes: list[str]) -> None:
    assert _ler_item(cwes=cwes).cwes == tuple(cwes)


@pytest.mark.parametrize(
    ("cwes", "motivo"),
    [
        (AUSENTE, "não existe"),
        ("CWE-79", "não é uma lista"),
        ([f"CWE-{n}" for n in range(51)], "passa de 50 itens"),
        (["CWE-79", 79], "não é texto"),
        (["CWE-79", "CWE-"], "tem um valor que não é um identificador CWE"),
        (["cwe-79", "CWE-79"], "tem um valor que não é um identificador CWE"),
        (["CWE-79 "], "tem um valor que não é um identificador CWE"),
        (["CWE-" + "7" * 27], "passa de 30 caracteres"),
    ],
    ids=[
        "ausente",
        "texto",
        "demais",
        "numero",
        "sem-numero",
        "minusculas",
        "espaco",
        "longo",
    ],
)
def test_recusa_os_cwes_fora_da_forma(cwes: object, motivo: str) -> None:
    assert _mensagem(catalogo_kev(item_kev(cwes=cwes))) == (
        f"catálogo KEV: CVE-2026-10001: campo cwes: {motivo}"
    )


# ---------------------------------------------------------------------------
# Ransomware
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("texto", "esperado"), [("Known", True), ("Unknown", False)])
def test_le_o_uso_em_ransomware(texto: str, esperado: bool) -> None:
    assert _ler_item(knownRansomwareCampaignUse=texto).ransomware is esperado


@pytest.mark.parametrize("texto", ["known", "Yes", "Known "])
def test_recusa_outro_valor_de_ransomware(texto: str) -> None:
    assert _mensagem(catalogo_kev(item_kev(knownRansomwareCampaignUse=texto))) == (
        "catálogo KEV: CVE-2026-10001: campo knownRansomwareCampaignUse: não é Known nem Unknown"
    )


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("notas", "links"),
    [
        ("https://a.example/x", ["https://a.example/x"]),
        # As formas em que o catálogo separa os links.
        (
            "https://a.example/1 ; https://a.example/2; https://a.example/3;https://a.example/4;",
            [f"https://a.example/{n}" for n in (1, 2, 3, 4)],
        ),
        ("Veja: https://a.example/x fim", ["https://a.example/x"]),
        ("https://a.example/b ; https://a.example/a ; https://a.example/b", ["b", "a"]),
        ("https://a.example", ["https://a.example"]),
        (
            "https://a.example?x=1&y=%20#z https://a.example/~u/[1]/(2)",
            ["https://a.example?x=1&y=%20#z", "https://a.example/~u/[1]/(2)"],
        ),
        (
            "https://www.cisa.gov/news-events/alerts/x",
            ["https://www.cisa.gov/news-events/alerts/x"],
        ),
    ],
)
def test_tira_os_links_https_na_ordem_da_fonte(notas: str, links: list[str]) -> None:
    esperados = [link if "://" in link else f"https://a.example/{link}" for link in links]
    assert _ler_item(notes=notas).links == tuple(esperados)


@pytest.mark.parametrize(
    "trecho",
    [
        "http://a.example/x",
        "ftp://a.example/x",
        "javascript:alert(1)",
        "//a.example/x",
        "HTTPS://a.example/x",
        "xhttps://a.example/x",
        "https://",
        "https://localhost/x",
        "https://usuario@a.example/x",
        "https://usuario:senha@a.example/x",
        "https://a.example:8443/x",
        "https://[::1]/x",
        'https://a.example/x"',
        "https://a.example/<b>",
        "https://a.example\\x",
        "https://á.example/x",
        "https://a.example/á",
        "https://www.cisa.gov/news-events/directives/bod-26-04",
        "https://WWW.CISA.GOV/News-Events/Directives/bod-26-04",
    ],
)
def test_deixa_de_fora_o_que_nao_e_link_aceito(trecho: str) -> None:
    """Os vizinhos provam que as notas foram lidas e que só o trecho ficou de fora."""
    notas = f"https://a.example/antes ; {trecho} ; https://a.example/depois"
    assert _ler_item(notes=notas).links == ("https://a.example/antes", "https://a.example/depois")

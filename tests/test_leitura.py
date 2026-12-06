"""
Testes da leitura do modelo já gravado.

Isolamento: a leitura recebe bytes montados à mão; nada é lido do disco nem da rede, e nenhum modelo
real é versionado. Cada recusa parte do mesmo modelo válido, que é o controle, com um campo trocado,
e confere a mensagem inteira.
"""

from dataclasses import replace
from datetime import UTC, date, datetime
from itertools import permutations

import pytest

from falhaviva.classificacao import Motivo
from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.explicacao import Acao
from falhaviva.ghsa import Faixa, Pacote
from falhaviva.modelo import Catalogo, Item, Modelo, serializar
from falhaviva.paginas.leitura import ler_modelo
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import TextosDoVerbete, Verbete
from tests.construtores import (
    AUSENTE,
    em_bytes,
    faixa_do_modelo,
    item_do_modelo,
    item_que_nao_atinge,
    modelo_gravado,
    pacote_do_modelo,
    textos_do_verbete,
    verbete,
)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# O que os construtores montam.
_CVE = "CVE-2026-10001"
_PORTUGUES = TextosDoVerbete(
    nome="exemplo de falha",
    o_que_e="O programa faz o que não devia.",
    o_que_permite="Ler o que não devia.",
    como_evitar="Confira antes.",
)
_MODELO = Modelo(
    formato=1,
    cobertura_desde=date(2025, 12, 1),
    coletado_em=datetime(2026, 11, 30, 9, 8, 7, 654_000, tzinfo=UTC),
    catalogo=Catalogo("2026.11.27", datetime(2026, 11, 27, 18, 3, 12, 573_000, tzinfo=UTC)),
    itens=(
        Item(
            cve=_CVE,
            entrada=date(2026, 11, 27),
            fabricante="Exemplo",
            produto="Servidor",
            nome="Exemplo Servidor Vulnerability",
            descricao="Exemplo Servidor contains a vulnerability.",
            cwes=("CWE-22",),
            ransomware=False,
            links=("https://example.com/aviso",),
            avisos=("https://github.com/advisories/GHSA-jfh8-c2jp-5v3q",),
            motivos=(Motivo.PACOTE,),
            tecnologias=(Tecnologia.JS,),
            pacotes=(Pacote("npm", "exemplo", (Faixa("< 1.2.3", "1.2.3"),)),),
            tipos=("exemplo",),
            resumo="O servidor de exemplo tem uma falha.",
            acao=Acao.ATUALIZAR,
            sem_suporte=False,
        ),
    ),
    glossario=(Verbete("exemplo", ("CWE-9", "CWE-22"), _PORTUGUES),),
)

# Os motivos que mais de um campo tem.
_CARACTERE = "tem caractere de controle ou de formatação"

# O que não passa por um texto com conteúdo, com o motivo da recusa.
_TEXTOS_RECUSADOS = [
    pytest.param(AUSENTE, "não existe", id="ausente"),
    pytest.param(None, "não é texto", id="nulo"),
    pytest.param(1, "não é texto", id="numero"),
    pytest.param("", "está em branco", id="vazio"),
    pytest.param("  ", "está em branco", id="so-espacos"),
    pytest.param("a\x00b", _CARACTERE, id="controle"),
    pytest.param(f"a{chr(0x202E)}b", _CARACTERE, id="formatacao"),
]

# O que não passa por uma lista.
_LISTAS_RECUSADAS = [
    pytest.param(AUSENTE, "não existe", id="ausente"),
    pytest.param(None, "não é uma lista", id="nula"),
    pytest.param("x", "não é uma lista", id="texto"),
    pytest.param({}, "não é uma lista", id="objeto"),
]

# O que não passa por um booleano.
_BOOLEANOS_RECUSADOS = [
    pytest.param(AUSENTE, "não existe", id="ausente"),
    pytest.param(None, "não é true nem false", id="nulo"),
    pytest.param(0, "não é true nem false", id="numero"),
    pytest.param("true", "não é true nem false", id="texto"),
]

# Os motivos de uma data e de um momento fora da forma do modelo.
_NAO_E_DATA = "não é uma data AAAA-MM-DD"
_NAO_E_MOMENTO = "não é um momento em UTC, com milissegundos e Z"

_DATAS_RECUSADAS = [
    pytest.param(AUSENTE, "não existe", id="ausente"),
    pytest.param(20261127, "não é texto", id="numero"),
    pytest.param("", "está em branco", id="vazia"),
    pytest.param("2026-11-27" + " " * 41, "passa de 50 caracteres", id="longa"),
    pytest.param("27/11/2026", _NAO_E_DATA, id="outra-forma"),
    pytest.param("2026-02-30", _NAO_E_DATA, id="dia-que-nao-existe"),
    # Formas da ISO 8601 que o fromisoformat aceita.
    pytest.param("20261127", _NAO_E_DATA, id="sem-hifens"),
    pytest.param("2026-W48-5", _NAO_E_DATA, id="semana"),
    pytest.param("2026-11-27T00:00:00.000Z", _NAO_E_DATA, id="momento"),
    pytest.param(" 2026-11-27", _NAO_E_DATA, id="espaco"),
]

_MOMENTOS_RECUSADOS = [
    pytest.param(AUSENTE, "não existe", id="ausente"),
    pytest.param(None, "não é texto", id="nulo"),
    pytest.param("", "está em branco", id="vazio"),
    pytest.param("2026-11-27T18:03:12.573Z" + " " * 27, "passa de 50 caracteres", id="longo"),
    pytest.param("x", _NAO_E_MOMENTO, id="outra-forma"),
    pytest.param("2026-11-27", _NAO_E_MOMENTO, id="data"),
    pytest.param("2026-13-27T18:03:12.573Z", _NAO_E_MOMENTO, id="mes-que-nao-existe"),
    pytest.param("2026-11-27T18:03:12.573", _NAO_E_MOMENTO, id="sem-fuso"),
    pytest.param("2026-11-27T18:03:12.573+00:00", _NAO_E_MOMENTO, id="fuso-por-extenso"),
    pytest.param("2026-11-27T18:03:12.573-03:00", _NAO_E_MOMENTO, id="outro-fuso"),
    pytest.param("2026-11-27T18:03:12Z", _NAO_E_MOMENTO, id="sem-milissegundos"),
    pytest.param("2026-11-27T18:03:12.573300Z", _NAO_E_MOMENTO, id="microssegundos"),
    pytest.param("2026-11-27 18:03:12.573Z", _NAO_E_MOMENTO, id="sem-o-t"),
    pytest.param("2026-11-27T24:00:00.000Z", _NAO_E_MOMENTO, id="hora-24"),
]


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _recusa(corpo: bytes) -> str:
    """
    Lê um modelo que deve ser recusado e devolve a mensagem, sem a etapa.

    Args:
        corpo (bytes): O modelo.

    Returns:
        str: O lugar e o motivo.
    """
    with pytest.raises(ErroDeColeta) as falha:
        ler_modelo(corpo)
    # A exceção original pode levar o conteúdo recusado.
    assert falha.value.__cause__ is None
    assert falha.value.__context__ is None or falha.value.__suppress_context__
    assert falha.value.etapa is Etapa.MODELO
    assert str(falha.value) == f"leitura do modelo: {falha.value.mensagem}"
    return falha.value.mensagem


def _recusa_do_item(**campos: object) -> str:
    """
    Lê um modelo com um item que deve ser recusado.

    Args:
        **campos (object): Os campos do item a trocar.

    Returns:
        str: O lugar e o motivo.
    """
    return _recusa(modelo_gravado(item_do_modelo(**campos)))


def _item(**campos: object) -> Item:
    """
    Lê um modelo de um item só.

    Args:
        **campos (object): Os campos do item a trocar.

    Returns:
        Item: O item lido.
    """
    (item,) = ler_modelo(modelo_gravado(item_do_modelo(**campos))).itens
    return item


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------


def test_le_o_modelo_minimo() -> None:
    """Controle positivo das recusas."""
    assert ler_modelo(modelo_gravado()) == _MODELO


def test_le_o_que_serializar_grava() -> None:
    """Com todos os campos preenchidos, dois itens, dois verbetes e os dois idiomas."""
    (item,) = _MODELO.itens
    cheio = replace(
        item,
        cve="CVE-2026-99999",
        cwes=("CWE-22", "CWE-9", "CWE-22"),
        ransomware=True,
        links=("https://example.com/z", "https://example.com/a?b=c#d"),
        avisos=(),
        motivos=(Motivo.MAPA, Motivo.PACOTE),
        tecnologias=(Tecnologia.JS, Tecnologia.JAVA),
        pacotes=(
            Pacote("pip", "b", (Faixa("< 1", None), Faixa(">= 2, < 3", "3"))),
            Pacote("npm", "@a/b", (Faixa("= 1", "2"),)),
        ),
        tipos=("outro", "exemplo"),
        resumo=None,
        acao=Acao.ATUALIZAR,
        sem_suporte=True,
    )
    ingles = TextosDoVerbete("Name", "What.", "Allows.", "Avoid.")
    modelo = replace(
        _MODELO,
        itens=(cheio, item),
        glossario=(*_MODELO.glossario, Verbete("outro", ("CWE-79",), _PORTUGUES, ingles)),
    )
    assert ler_modelo(serializar(modelo)) == modelo


def test_le_o_modelo_sem_itens_e_sem_verbetes() -> None:
    lido = ler_modelo(modelo_gravado(itens=[], glossario=[]))
    assert lido == replace(_MODELO, itens=(), glossario=())


def test_ignora_o_campo_que_nao_conhece() -> None:
    """O formato só cresce: um campo novo não muda a leitura dos antigos."""
    corpo = modelo_gravado(
        item_do_modelo(
            novo=1,
            resumo={"pt": "O servidor de exemplo tem uma falha.", "es": "x"},
            pacotes=[pacote_do_modelo(novo=1, faixas=[faixa_do_modelo(novo=1)])],
        ),
        novo=1,
        catalogo={
            "versao": "2026.11.27",
            "publicado_em": "2026-11-27T18:03:12.573Z",
            "novo": 1,
        },
        glossario=[verbete(novo=1, es="x", pt=textos_do_verbete(novo=1))],
    )
    assert ler_modelo(corpo) == _MODELO


@pytest.mark.parametrize(
    "corpo",
    [
        pytest.param(b"", id="vazio"),
        pytest.param(b"<html>", id="html"),
        pytest.param(modelo_gravado()[:-1], id="cortado"),
        pytest.param(b'"\xff"', id="fora-do-utf-8"),
    ],
)
def test_recusa_o_que_nao_e_json_em_utf8(corpo: bytes) -> None:
    assert _recusa(corpo) == "o arquivo não é um JSON válido em UTF-8"


def test_recusa_a_raiz_que_nao_e_objeto() -> None:
    assert _recusa(b"[]") == "raiz: não é um objeto"


@pytest.mark.parametrize(
    ("formato", "motivo"),
    [
        (AUSENTE, "não existe"),
        (None, "não é um número inteiro"),
        ("1", "não é um número inteiro"),
        (True, "não é um número inteiro"),
        (0, "não é 1"),
        (2, "não é 1"),
    ],
)
def test_recusa_outro_formato(formato: object, motivo: str) -> None:
    assert _recusa(modelo_gravado(formato=formato)) == f"raiz: campo formato: {motivo}"


def test_o_formato_e_conferido_antes_dos_outros_campos() -> None:
    assert _recusa(em_bytes({"formato": 2})) == "raiz: campo formato: não é 1"
    # Controle: com o formato certo, o erro é o do campo que falta.
    assert _recusa(em_bytes({"formato": 1})) == "raiz: campo catalogo: não existe"


@pytest.mark.parametrize(("valor", "motivo"), _DATAS_RECUSADAS)
def test_recusa_a_cobertura(valor: object, motivo: str) -> None:
    corpo = modelo_gravado(cobertura_desde=valor)
    assert _recusa(corpo) == f"raiz: campo cobertura_desde: {motivo}"


@pytest.mark.parametrize(("valor", "motivo"), _MOMENTOS_RECUSADOS)
def test_recusa_o_momento_da_coleta(valor: object, motivo: str) -> None:
    assert _recusa(modelo_gravado(coletado_em=valor)) == f"raiz: campo coletado_em: {motivo}"


@pytest.mark.parametrize(("valor", "motivo"), _MOMENTOS_RECUSADOS)
def test_recusa_a_publicacao_do_catalogo(valor: object, motivo: str) -> None:
    catalogo: dict[str, object] = {"versao": "2026.11.27"}
    if valor is not AUSENTE:
        catalogo["publicado_em"] = valor
    corpo = modelo_gravado(catalogo=catalogo)
    assert _recusa(corpo) == f"raiz: campo catalogo: campo publicado_em: {motivo}"


@pytest.mark.parametrize(
    ("catalogo", "motivo"),
    [
        pytest.param(AUSENTE, "não existe", id="ausente"),
        pytest.param([], "não é um objeto", id="lista"),
        pytest.param({}, "campo versao: não existe", id="sem-versao"),
        pytest.param({"versao": ""}, "campo versao: está em branco", id="versao-em-branco"),
        pytest.param({"versao": 1}, "campo versao: não é texto", id="versao-numero"),
        pytest.param(
            {"versao": "1" * 51}, "campo versao: passa de 50 caracteres", id="versao-longa"
        ),
    ],
)
def test_recusa_o_catalogo(catalogo: object, motivo: str) -> None:
    assert _recusa(modelo_gravado(catalogo=catalogo)) == f"raiz: campo catalogo: {motivo}"


# ---------------------------------------------------------------------------
# Glossário
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("valor", "motivo"), _LISTAS_RECUSADAS)
def test_recusa_o_glossario(valor: object, motivo: str) -> None:
    assert _recusa(modelo_gravado(glossario=valor)) == f"raiz: campo glossario: {motivo}"


def test_conta_a_posicao_do_verbete_a_partir_de_um() -> None:
    corpo = modelo_gravado(glossario=[verbete(), "x"])
    assert _recusa(corpo) == "verbete 2: não é um objeto"


@pytest.mark.parametrize(
    ("codigo", "motivo"),
    [
        pytest.param(AUSENTE, "não existe", id="ausente"),
        pytest.param(1, "não é texto", id="numero"),
        pytest.param("", "está em branco", id="vazio"),
        pytest.param("a" * 51, "passa de 50 caracteres", id="longo"),
        pytest.param("../x", "não tem a forma de um código", id="caminho"),
        pytest.param('a"b', "não tem a forma de um código", id="aspas"),
        pytest.param("Exemplo", "não tem a forma de um código", id="maiuscula"),
        pytest.param("a--b", "não tem a forma de um código", id="hifen-duplo"),
        pytest.param("a-", "não tem a forma de um código", id="hifen-no-fim"),
        pytest.param("é", "não tem a forma de um código", id="acento"),
    ],
)
def test_recusa_o_codigo_do_verbete(codigo: object, motivo: str) -> None:
    corpo = modelo_gravado(glossario=[verbete(codigo=codigo)])
    assert _recusa(corpo) == f"verbete 1: campo codigo: {motivo}"


def test_recusa_verbete_repetido() -> None:
    corpo = modelo_gravado(glossario=[verbete(), verbete(codigo="outro"), verbete()])
    assert _recusa(corpo) == "verbete exemplo: campo codigo: está repetido"


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        pytest.param({"cwes": AUSENTE}, "campo cwes: não existe", id="sem-cwes"),
        pytest.param({"cwes": [22]}, "campo cwes: não é texto", id="cwe-numero"),
        pytest.param(
            {"cwes": ["CWE-22", "x"]},
            "campo cwes: tem um valor que não é um identificador CWE",
            id="cwe-fora-da-forma",
        ),
        pytest.param({"pt": AUSENTE}, "campo pt: não existe", id="sem-portugues"),
        pytest.param({"pt": "x"}, "campo pt: não é um objeto", id="portugues-texto"),
        pytest.param({"en": None}, "campo en: não é um objeto", id="ingles-nulo"),
        pytest.param({"en": "x"}, "campo en: não é um objeto", id="ingles-texto"),
        pytest.param(
            {"pt": AUSENTE, "en": textos_do_verbete()}, "campo pt: não existe", id="so-ingles"
        ),
    ],
)
def test_recusa_o_verbete(campos: dict[str, object], motivo: str) -> None:
    corpo = modelo_gravado(glossario=[verbete(**campos)])
    assert _recusa(corpo) == f"verbete exemplo: {motivo}"


@pytest.mark.parametrize("idioma", ["pt", "en"])
@pytest.mark.parametrize("campo", ["nome", "o_que_e", "o_que_permite", "como_evitar"])
@pytest.mark.parametrize(
    ("valor", "motivo"),
    [*_TEXTOS_RECUSADOS, pytest.param("a" * 4001, "passa de 4000 caracteres", id="longo")],
)
def test_recusa_o_texto_de_um_verbete(campo: str, valor: object, motivo: str, idioma: str) -> None:
    corpo = modelo_gravado(glossario=[verbete(**{idioma: textos_do_verbete(**{campo: valor})})])
    assert _recusa(corpo) == f"verbete exemplo: campo {idioma}: campo {campo}: {motivo}"


# ---------------------------------------------------------------------------
# Itens
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("valor", "motivo"), _LISTAS_RECUSADAS)
def test_recusa_os_itens(valor: object, motivo: str) -> None:
    assert _recusa(modelo_gravado(itens=valor)) == f"raiz: campo itens: {motivo}"


def test_conta_a_posicao_do_item_a_partir_de_um() -> None:
    assert _recusa(modelo_gravado(item_do_modelo(), "x")) == "item 2: não é um objeto"


@pytest.mark.parametrize(
    ("cve", "motivo"),
    [
        pytest.param(AUSENTE, "não existe", id="ausente"),
        pytest.param(1, "não é texto", id="numero"),
        pytest.param("", "está em branco", id="vazia"),
        pytest.param("CVE-2026-" + "1" * 42, "passa de 50 caracteres", id="longa"),
        pytest.param("../CVE-2026-10001", "não é um identificador CVE", id="caminho"),
        pytest.param("cve-2026-10001", "não é um identificador CVE", id="minuscula"),
        pytest.param("CVE-2026-123", "não é um identificador CVE", id="curta"),
    ],
)
def test_recusa_a_cve(cve: object, motivo: str) -> None:
    assert _recusa_do_item(cve=cve) == f"item 1: campo cve: {motivo}"


def test_recusa_cve_repetida() -> None:
    corpo = modelo_gravado(item_do_modelo(), item_que_nao_atinge(), item_do_modelo())
    assert _recusa(corpo) == f"{_CVE}: campo cve: está repetido"


@pytest.mark.parametrize(("valor", "motivo"), _DATAS_RECUSADAS)
def test_recusa_a_entrada(valor: object, motivo: str) -> None:
    assert _recusa_do_item(entrada=valor) == f"{_CVE}: campo entrada: {motivo}"


@pytest.mark.parametrize("campo", ["fabricante", "produto", "nome", "descricao"])
@pytest.mark.parametrize(
    ("valor", "motivo"),
    [*_TEXTOS_RECUSADOS, pytest.param("a" * 4001, "passa de 4000 caracteres", id="longo")],
)
def test_recusa_o_texto_de_um_item(campo: str, valor: object, motivo: str) -> None:
    assert _recusa_do_item(**{campo: valor}) == f"{_CVE}: campo {campo}: {motivo}"


@pytest.mark.parametrize("campo", ["fabricante", "produto", "nome", "descricao"])
@pytest.mark.parametrize("texto", ["é" * 4000, "<script>alert('x')</script> & \"aspas\""])
def test_le_o_texto_sem_mudar_nada(campo: str, texto: str) -> None:
    """Marcação na fonte não é erro: ela aparece como texto, e quem escapa é a página."""
    assert getattr(_item(**{campo: texto}), campo) == texto


@pytest.mark.parametrize("campo", ["ransomware", "sem_suporte", "atinge"])
@pytest.mark.parametrize(("valor", "motivo"), _BOOLEANOS_RECUSADOS)
def test_recusa_o_booleano_de_um_item(campo: str, valor: object, motivo: str) -> None:
    assert _recusa_do_item(**{campo: valor}) == f"{_CVE}: campo {campo}: {motivo}"


@pytest.mark.parametrize(
    "campo", ["cwes", "links", "avisos", "motivos", "tecnologias", "pacotes", "tipos"]
)
@pytest.mark.parametrize(("valor", "motivo"), _LISTAS_RECUSADAS)
def test_recusa_a_lista_de_um_item(campo: str, valor: object, motivo: str) -> None:
    assert _recusa_do_item(**{campo: valor}) == f"{_CVE}: campo {campo}: {motivo}"


@pytest.mark.parametrize("campo", ["cwes", "links", "avisos", "motivos", "tecnologias", "tipos"])
def test_recusa_o_valor_que_nao_e_texto_numa_lista(campo: str) -> None:
    assert _recusa_do_item(**{campo: [None]}) == f"{_CVE}: campo {campo}: não é texto"


@pytest.mark.parametrize("campo", ["cwes", "motivos", "tecnologias", "tipos"])
def test_recusa_o_valor_longo_numa_lista(campo: str) -> None:
    motivo = f"{_CVE}: campo {campo}: passa de 50 caracteres"
    assert _recusa_do_item(**{campo: ["a" * 51]}) == motivo


def test_recusa_o_cwe_fora_da_forma() -> None:
    assert _recusa_do_item(cwes=["CWE-22", "22"]) == (
        f"{_CVE}: campo cwes: tem um valor que não é um identificador CWE"
    )


# ---------------------------------------------------------------------------
# Endereços
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("campo", ["links", "avisos"])
@pytest.mark.parametrize(
    "endereco",
    [
        "",
        "http://example.com/a",
        "javascript:alert(1)",
        "//example.com/a",
        "/a",
        "HTTPS://example.com/a",
        "https://",
        "https:///a",
        # Sem domínio.
        "https://localhost/a",
        # Com porta, com usuário e com senha.
        "https://example.com:8443/a",
        "https://a@example.com/a",
        "https://a:b@example.com/a",
        # Caracteres que não cabem num endereço.
        'https://example.com/"><script>',
        "https://example.com/a b",
        "https://example.com\\a",
        "https://example.com/é",
        " https://example.com/a",
        "x https://example.com/a",
    ],
)
def test_recusa_o_endereco(campo: str, endereco: str) -> None:
    assert _recusa_do_item(**{campo: ["https://example.com/a", endereco]}) == (
        f"{_CVE}: campo {campo}: tem um endereço que não é https, ou com usuário ou porta"
    )


@pytest.mark.parametrize("campo", ["links", "avisos"])
@pytest.mark.parametrize(
    "endereco",
    [
        "https://example.com",
        "https://example.com/a?b=c&d=%20#e",
        # Os vizinhos das recusas: a porta e o usuário fora do lugar deles.
        "https://example.com/a:8443/b@c",
        "https://a.b-c.example.com/",
        # No teto exato.
        "https://example.com/" + "a" * 1980,
    ],
)
def test_le_o_endereco(campo: str, endereco: str) -> None:
    assert getattr(_item(**{campo: [endereco]}), campo) == (endereco,)


@pytest.mark.parametrize("campo", ["links", "avisos"])
def test_recusa_o_endereco_longo(campo: str) -> None:
    assert _recusa_do_item(**{campo: ["https://example.com/" + "a" * 1981]}) == (
        f"{_CVE}: campo {campo}: passa de 2000 caracteres"
    )


# ---------------------------------------------------------------------------
# Códigos
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("campo", "valores"),
    [
        ("motivos", ["pacote", "Mapa"]),
        ("motivos", [""]),
        ("tecnologias", ["js", "JS"]),
        ("tecnologias", ["../js"]),
    ],
)
def test_recusa_codigo_desconhecido(campo: str, valores: list[str]) -> None:
    motivo = f"{_CVE}: campo {campo}: tem um código desconhecido"
    assert _recusa_do_item(**{campo: valores}) == motivo


@pytest.mark.parametrize(
    ("campo", "valores", "repetido"),
    [
        ("motivos", ["mapa", "pacote", "mapa"], "mapa"),
        ("tecnologias", ["js", "java", "js"], "js"),
        ("tipos", ["exemplo", "outro", "exemplo"], "exemplo"),
    ],
)
def test_recusa_codigo_repetido(campo: str, valores: list[str], repetido: str) -> None:
    glossario = [verbete(), verbete(codigo="outro")]
    corpo = modelo_gravado(item_do_modelo(**{campo: valores}), glossario=glossario)
    assert _recusa(corpo) == f"{_CVE}: campo {campo}: {repetido} está repetido"
    # Controle: a mesma lista sem o repetido.
    ler_modelo(modelo_gravado(item_do_modelo(**{campo: valores[:2]}), glossario=glossario))


@pytest.mark.parametrize("motivo", list(Motivo))
def test_le_cada_motivo(motivo: Motivo) -> None:
    assert _item(motivos=[motivo.value]).motivos == (motivo,)


@pytest.mark.parametrize("tecnologia", list(Tecnologia))
def test_le_cada_tecnologia(tecnologia: Tecnologia) -> None:
    (lida,) = _item(tecnologias=[tecnologia.value]).tecnologias
    assert lida is tecnologia


# Os pacotes de cada ação: sem nenhum, com versão corrigida em alguma faixa e sem em nenhuma.
_SEM_CORRECAO = pacote_do_modelo(faixas=[faixa_do_modelo(corrigida=None)])
_COM_CORRECAO = pacote_do_modelo(faixas=[faixa_do_modelo(corrigida=None), faixa_do_modelo()])
_PACOTES: dict[Acao, list[object]] = {
    Acao.AVISO: [],
    Acao.ATUALIZAR: [_SEM_CORRECAO, _COM_CORRECAO],
    Acao.SEM_CORRECAO: [_SEM_CORRECAO, _SEM_CORRECAO],
}


@pytest.mark.parametrize("acao", list(_PACOTES))
def test_le_a_acao_que_os_pacotes_dao(acao: Acao) -> None:
    """Controle positivo das ações que não concordam com os pacotes."""
    assert _item(acao=acao.value, pacotes=_PACOTES[acao]).acao is acao


@pytest.mark.parametrize("pacotes", _PACOTES.values(), ids=list(_PACOTES))
def test_a_contencao_vale_com_quaisquer_pacotes(pacotes: list[object]) -> None:
    assert _item(acao="conter", pacotes=pacotes).acao is Acao.CONTER


@pytest.mark.parametrize(("acao", "outra"), list(permutations(_PACOTES, 2)))
def test_recusa_a_acao_que_nao_concorda_com_os_pacotes(acao: Acao, outra: Acao) -> None:
    assert _recusa_do_item(acao=acao.value, pacotes=_PACOTES[outra]) == (
        f"{_CVE}: campo acao: não concorda com pacotes"
    )


@pytest.mark.parametrize(
    ("acao", "motivo"),
    [
        pytest.param(AUSENTE, "não existe", id="ausente"),
        pytest.param(1, "não é texto", id="numero"),
        pytest.param("", "está em branco", id="vazia"),
        pytest.param("a" * 51, "passa de 50 caracteres", id="longa"),
        pytest.param("Atualizar", "é um código desconhecido", id="desconhecida"),
    ],
)
def test_recusa_a_acao(acao: object, motivo: str) -> None:
    assert _recusa_do_item(acao=acao) == f"{_CVE}: campo acao: {motivo}"


def test_recusa_o_tipo_sem_verbete() -> None:
    assert _recusa_do_item(tipos=["exemplo", "outro"]) == (
        f"{_CVE}: campo tipos: tem um código sem verbete"
    )
    # Controle: com o verbete, o mesmo item passa.
    glossario = [verbete(), verbete(codigo="outro")]
    corpo = modelo_gravado(item_do_modelo(tipos=["outro", "exemplo"]), glossario=glossario)
    assert ler_modelo(corpo).itens[0].tipos == ("outro", "exemplo")


# ---------------------------------------------------------------------------
# Resumo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("resumo", "motivo"),
    [
        pytest.param(AUSENTE, "não existe", id="ausente"),
        pytest.param(None, "não é um objeto", id="nulo"),
        pytest.param("x", "não é um objeto", id="texto"),
        pytest.param({"pt": None}, "campo pt: não é texto", id="portugues-nulo"),
        pytest.param({"pt": " "}, "campo pt: está em branco", id="portugues-em-branco"),
        pytest.param({"pt": "a\nb"}, f"campo pt: {_CARACTERE}", id="quebra-de-linha"),
        pytest.param({"pt": "a" * 4001}, "campo pt: passa de 4000 caracteres", id="longo"),
    ],
)
def test_recusa_o_resumo(resumo: object, motivo: str) -> None:
    assert _recusa_do_item(resumo=resumo) == f"{_CVE}: campo resumo: {motivo}"


def test_le_o_item_sem_resumo() -> None:
    assert _item(resumo={}).resumo is None
    # Um resumo só noutro idioma não vale pelo português.
    assert _item(resumo={"en": "x"}).resumo is None


# ---------------------------------------------------------------------------
# Pacotes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        pytest.param({"ecossistema": AUSENTE}, "campo ecossistema: não existe", id="sem-ecos"),
        pytest.param({"ecossistema": 1}, "campo ecossistema: não é texto", id="ecos-numero"),
        pytest.param({"ecossistema": ""}, "campo ecossistema: está em branco", id="ecos-vazio"),
        pytest.param(
            {"ecossistema": "a" * 51}, "campo ecossistema: passa de 50 caracteres", id="ecos-longo"
        ),
        pytest.param({"nome": AUSENTE}, "campo nome: não existe", id="sem-nome"),
        pytest.param({"nome": ""}, "campo nome: está em branco", id="nome-vazio"),
        pytest.param({"nome": f"a{chr(0x202E)}"}, f"campo nome: {_CARACTERE}", id="nome-direcao"),
        pytest.param({"nome": "a" * 4001}, "campo nome: passa de 4000 caracteres", id="nome-longo"),
        pytest.param({"faixas": AUSENTE}, "campo faixas: não existe", id="sem-faixas"),
        pytest.param({"faixas": {}}, "campo faixas: não é uma lista", id="faixas-objeto"),
        pytest.param({"faixas": []}, "campo faixas: está vazio", id="faixas-vazio"),
    ],
)
def test_recusa_o_pacote(campos: dict[str, object], motivo: str) -> None:
    pacotes = [pacote_do_modelo(), pacote_do_modelo(**campos)]
    assert _recusa_do_item(pacotes=pacotes) == f"{_CVE}: pacote 2: {motivo}"


def test_recusa_o_pacote_e_a_faixa_que_nao_sao_objetos() -> None:
    assert _recusa_do_item(pacotes=["x"]) == f"{_CVE}: pacote 1: não é um objeto"
    pacote = pacote_do_modelo(faixas=[None])
    assert _recusa_do_item(pacotes=[pacote]) == f"{_CVE}: pacote 1: faixa 1: não é um objeto"


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        pytest.param({"versoes": AUSENTE}, "campo versoes: não existe", id="sem-versoes"),
        pytest.param({"versoes": None}, "campo versoes: não é texto", id="versoes-nulo"),
        pytest.param({"versoes": " "}, "campo versoes: está em branco", id="versoes-em-branco"),
        pytest.param(
            {"versoes": "<" * 4001}, "campo versoes: passa de 4000 caracteres", id="versoes-longo"
        ),
        pytest.param({"corrigida": AUSENTE}, "campo corrigida: não existe", id="sem-corrigida"),
        pytest.param({"corrigida": 1}, "campo corrigida: não é texto", id="corrigida-numero"),
        pytest.param({"corrigida": ""}, "campo corrigida: está em branco", id="corrigida-vazia"),
        pytest.param(
            {"corrigida": "1" * 4001},
            "campo corrigida: passa de 4000 caracteres",
            id="corrigida-longa",
        ),
    ],
)
def test_recusa_a_faixa(campos: dict[str, object], motivo: str) -> None:
    pacote = pacote_do_modelo(faixas=[faixa_do_modelo(), faixa_do_modelo(**campos)])
    assert _recusa_do_item(pacotes=[pacote]) == f"{_CVE}: pacote 1: faixa 2: {motivo}"


def test_le_a_faixa_sem_correcao() -> None:
    (pacote,) = _item(pacotes=[_SEM_CORRECAO], acao="sem-correcao").pacotes
    assert pacote.faixas == (Faixa("< 1.2.3", None),)


def test_recusa_a_entrada_de_antes_da_cobertura() -> None:
    assert (
        _recusa_do_item(entrada="2025-11-30") == f"{_CVE}: campo entrada: é de antes da cobertura"
    )
    # Controle: no primeiro dia da cobertura, o mesmo item passa.
    assert _item(entrada="2025-12-01").entrada == date(2025, 12, 1)


def test_a_entrada_e_comparada_com_a_cobertura_do_arquivo() -> None:
    corpo = modelo_gravado(cobertura_desde="2026-11-28")
    assert _recusa(corpo) == f"{_CVE}: campo entrada: é de antes da cobertura"


# ---------------------------------------------------------------------------
# Campos que se contradizem
# ---------------------------------------------------------------------------


def test_le_o_item_que_nao_atinge() -> None:
    """Controle positivo das contradições."""
    (item,) = ler_modelo(modelo_gravado(item_que_nao_atinge())).itens
    assert (item.atinge, item.tecnologias, item.acao) == (False, (), None)


@pytest.mark.parametrize(
    ("campos", "campo"),
    [
        pytest.param({"atinge": False}, "atinge", id="atinge"),
        pytest.param({"atinge": False, "motivos": []}, "tecnologias", id="motivos"),
        pytest.param({"tecnologias": []}, "tecnologias", id="tecnologias"),
        pytest.param({"acao": None}, "acao", id="acao"),
    ],
)
def test_recusa_o_item_que_atinge_pela_metade(campos: dict[str, object], campo: str) -> None:
    assert _recusa_do_item(**campos) == f"{_CVE}: campo {campo}: não concorda com motivos"


@pytest.mark.parametrize(
    ("campos", "campo"),
    [
        pytest.param({"atinge": True}, "atinge", id="atinge"),
        pytest.param({"atinge": True, "motivos": ["mapa"]}, "tecnologias", id="motivos"),
        pytest.param({"tecnologias": ["js"]}, "tecnologias", id="tecnologias"),
        pytest.param({"acao": "aviso"}, "acao", id="acao"),
    ],
)
def test_recusa_o_item_que_nao_atinge_pela_metade(campos: dict[str, object], campo: str) -> None:
    corpo = modelo_gravado(item_que_nao_atinge(**campos))
    assert _recusa(corpo) == f"CVE-2026-10002: campo {campo}: não concorda com motivos"

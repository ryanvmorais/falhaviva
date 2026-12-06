"""
Testes da leitura dos textos do projeto.

Isolamento: a leitura recebe bytes montados à mão; só os testes de ``carregar_textos`` leem o disco,
de uma pasta temporária ou dos arquivos versionados. Cada recusa parte do mesmo arquivo válido, com
um campo trocado, e confere a mensagem inteira.
"""

from collections.abc import Callable
from itertools import pairwise
from pathlib import Path

import pytest

from falhaviva.erros import ErroDeColeta
from falhaviva.textos import (
    PASTA,
    Resumo,
    Textos,
    TextosDoVerbete,
    Verbete,
    carregar_textos,
    juntar_espacos,
    ler_glossario,
    ler_resumos,
    tirar_impressao,
)
from tests.construtores import (
    AUSENTE,
    em_toml,
    glossario,
    resumo,
    resumos,
    textos_do_verbete,
    verbete,
)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A CVE do resumo que os construtores montam.
_CVE = "CVE-2026-10001"

# Os textos de um verbete e o teto de cada um.
_TETOS_DO_VERBETE = [("nome", 40), ("o_que_e", 300), ("o_que_permite", 300), ("como_evitar", 300)]
_CAMPOS_DO_VERBETE = [campo for campo, _ in _TETOS_DO_VERBETE]

# Os dois idiomas passam pela mesma conferência.
_IDIOMAS = pytest.mark.parametrize("idioma", ["pt", "en"])

# O que nenhum texto pode ter, com o motivo da recusa.
_TEXTOS_RECUSADOS = [
    pytest.param(1, "não é texto", id="numero"),
    pytest.param("", "está em branco", id="vazio"),
    pytest.param("  ", "está em branco", id="so-espacos"),
    pytest.param("a\nb", "tem caractere de controle ou de formatação", id="quebra-de-linha"),
    pytest.param("a\tb", "tem caractere de controle ou de formatação", id="controle"),
    pytest.param(f"a{chr(0x202E)}b", "tem caractere de controle ou de formatação", id="formatacao"),
    pytest.param(" a", "tem espaço nas pontas, repetido ou diferente do comum", id="espaco-antes"),
    pytest.param("a ", "tem espaço nas pontas, repetido ou diferente do comum", id="espaco-depois"),
    pytest.param(
        "a  b", "tem espaço nas pontas, repetido ou diferente do comum", id="espaco-duplo"
    ),
    pytest.param(
        f"a{chr(0xA0)}b",
        "tem espaço nas pontas, repetido ou diferente do comum",
        id="espaco-sem-quebra",
    ),
    pytest.param("a < b", "tem < ou >", id="menor"),
    pytest.param("a > b", "tem < ou >", id="maior"),
    pytest.param("veja https://example.com", "tem endereço", id="esquema"),
    pytest.param("veja www.example.com", "tem endereço", id="www"),
    pytest.param("veja WWW.example.com", "tem endereço", id="www-em-maiusculas"),
]

# Os vizinhos aceitos: cada um parece com uma das recusas.
_TEXTOS_ACEITOS = [
    "a b",
    "caminho: a/b, com ponto. E aspas \"duplas\" e 'simples'",
    "o prefixo www e os dois-pontos: sozinhos, passam",
    "acentuação, travessão — e ™",
]


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _mensagem(leitura: Callable[[], object]) -> str:
    """
    Faz uma leitura que deve ser recusada e devolve a mensagem.

    Args:
        leitura (Callable[[], object]): A leitura.

    Returns:
        str: O texto da exceção.
    """
    with pytest.raises(ErroDeColeta) as falha:
        leitura()
    # A exceção original pode levar o conteúdo recusado ou o caminho da máquina.
    assert falha.value.__cause__ is None
    assert falha.value.__context__ is None or falha.value.__suppress_context__
    return str(falha.value)


def _recusa_do_glossario(*verbetes: object, **campos: object) -> str:
    """
    Lê um glossário que deve ser recusado.

    Args:
        *verbetes (object): Os verbetes.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        str: O texto da exceção.
    """
    return _mensagem(lambda: ler_glossario(glossario(*verbetes, **campos)))


def _recusa_dos_resumos(**campos: object) -> str:
    """
    Lê um arquivo de resumos que deve ser recusado.

    Args:
        **campos (object): O resumo de cada CVE a acrescentar ou trocar.

    Returns:
        str: O texto da exceção.
    """
    return _mensagem(lambda: ler_resumos(resumos(**campos)))


# ---------------------------------------------------------------------------
# Impressão
# ---------------------------------------------------------------------------


def test_a_impressao_de_um_texto_conhecido() -> None:
    """O valor é fixo: mudar o cálculo invalidaria todos os resumos versionados."""
    assert tirar_impressao("Exemplo Servidor contains a vulnerability.") == "df4bef4bd77886a1"
    # Os bytes são os do UTF-8.
    assert tirar_impressao("é") == "4a99557e4033c353"


@pytest.mark.parametrize(
    "texto",
    ["um  texto", " um texto", "um texto ", "um\ttexto", "um\r\ntexto", f"um{chr(0xA0)}texto"],
)
def test_os_espacos_nao_mudam_a_impressao(texto: str) -> None:
    assert juntar_espacos(texto) == "um texto"
    assert tirar_impressao(texto) == tirar_impressao("um texto")


@pytest.mark.parametrize("texto", ["um Texto", "umtexto", "um texto.", "outro texto"])
def test_qualquer_outra_mudanca_muda_a_impressao(texto: str) -> None:
    assert tirar_impressao(texto) != tirar_impressao("um texto")


# ---------------------------------------------------------------------------
# TOML
# ---------------------------------------------------------------------------


def test_le_o_glossario_na_forma_em_que_ele_e_escrito() -> None:
    corpo = """
        # Comentário
        sem_verbete = ["CWE-19"]

        [[verbete]]
        codigo = "a"
        cwes = ["CWE-22"]

        [verbete.pt]
        nome = "a falha"
        o_que_e = "É."
        o_que_permite = "Permite."
        como_evitar = "Evite."

        [[verbete]]
        codigo = "b"
        cwes = ["CWE-78"]
        pt = { nome = "b", o_que_e = "c", o_que_permite = "d", como_evitar = "e" }
    """
    assert ler_glossario(corpo.encode()) == (
        (
            Verbete("a", ("CWE-22",), TextosDoVerbete("a falha", "É.", "Permite.", "Evite.")),
            Verbete("b", ("CWE-78",), TextosDoVerbete("b", "c", "d", "e")),
        ),
        frozenset({"CWE-19"}),
    )


def test_le_os_resumos_na_forma_em_que_eles_sao_escritos() -> None:
    corpo = """
        [CVE-2026-1000]
        descricao = "0123456789abcdef"
        maliciosa = true
        pt = "Um."

        [CVE-2026-1001]
        descricao = "fedcba9876543210"
        pt = "Dois."
    """
    assert dict(ler_resumos(corpo.encode())) == {
        "CVE-2026-1000": Resumo("0123456789abcdef", True, "Um."),
        "CVE-2026-1001": Resumo("fedcba9876543210", False, "Dois."),
    }


@pytest.mark.parametrize(
    ("leitura", "arquivo"),
    [
        pytest.param(ler_glossario, "glossario.toml", id="glossario"),
        pytest.param(ler_resumos, "resumos.toml", id="resumos"),
    ],
)
@pytest.mark.parametrize(
    ("corpo", "motivo"),
    [
        pytest.param(b"a = ", "linha 1: não é um TOML válido", id="cortado"),
        pytest.param(b"a = 1\n\na = 2\n", "linha 3: não é um TOML válido", id="chave-repetida"),
        pytest.param(
            b"[CVE-2026-1000]\n[CVE-2026-1001]\n[CVE-2026-1000]\n",
            "linha 3: não é um TOML válido",
            id="tabela-repetida",
        ),
        pytest.param('a = "é"'.encode("latin-1"), "não é um TOML válido em UTF-8", id="latin-1"),
        pytest.param(b"a = " + b"9" * 5000, "não é um TOML válido em UTF-8", id="inteiro-enorme"),
        pytest.param(
            b"a = " + b"[" * 200_000, "não é um TOML válido em UTF-8", id="aninhado-demais"
        ),
    ],
)
def test_recusa_o_que_nao_e_toml_em_utf8(
    leitura: Callable[[bytes], object], arquivo: str, corpo: bytes, motivo: str
) -> None:
    assert _mensagem(lambda: leitura(corpo)) == f"textos: {arquivo}: {motivo}"


# ---------------------------------------------------------------------------
# Glossário: campos
# ---------------------------------------------------------------------------


def test_le_o_glossario_minimo() -> None:
    """Controle positivo das recusas."""
    assert ler_glossario(glossario()) == (
        (
            Verbete(
                codigo="exemplo",
                cwes=("CWE-9", "CWE-22"),
                pt=TextosDoVerbete(
                    nome="exemplo de falha",
                    o_que_e="O programa faz o que não devia.",
                    o_que_permite="Ler o que não devia.",
                    como_evitar="Confira antes.",
                ),
                en=None,
            ),
        ),
        frozenset({"CWE-19", "CWE-669"}),
    )


def test_le_os_textos_dos_dois_idiomas_sem_os_misturar() -> None:
    portugues = textos_do_verbete(nome="a", o_que_e="b", o_que_permite="c", como_evitar="d")
    ingles = textos_do_verbete(nome="e", o_que_e="f", o_que_permite="g", como_evitar="h")
    (lido,), _ = ler_glossario(glossario(verbete(pt=portugues, en=ingles)))
    assert lido.pt == TextosDoVerbete("a", "b", "c", "d")
    assert lido.en == TextosDoVerbete("e", "f", "g", "h")


def test_le_o_glossario_sem_nenhum_cwe_sem_verbete() -> None:
    _, sem_verbete = ler_glossario(glossario(sem_verbete=[]))
    assert sem_verbete == frozenset()


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        pytest.param({"outra": 1}, "tem chave desconhecida", id="chave-desconhecida"),
        pytest.param({"verbete": AUSENTE}, "campo verbete: não existe", id="sem-verbetes"),
        pytest.param({"verbete": "x"}, "campo verbete: não é uma lista", id="verbete-texto"),
        pytest.param({"verbete": ["x"]}, "verbete 1: não é um objeto", id="verbete-nao-tabela"),
        pytest.param(
            {"sem_verbete": AUSENTE}, "campo sem_verbete: não existe", id="sem-a-lista-dos-sem"
        ),
        pytest.param(
            {"sem_verbete": ["CWE-x"]},
            "campo sem_verbete: tem um valor que não é um identificador CWE",
            id="sem-verbete-fora-da-forma",
        ),
        pytest.param(
            {"sem_verbete": ["CWE-669", "CWE-19"]},
            "campo sem_verbete: CWE-19 está fora da ordem numérica",
            id="sem-verbete-fora-da-ordem",
        ),
        pytest.param(
            {"sem_verbete": ["CWE-19", "CWE-19"]},
            "campo sem_verbete: CWE-19 está repetido",
            id="sem-verbete-repetido",
        ),
        pytest.param(
            {"sem_verbete": ["CWE-19", "CWE-22"]},
            "campo sem_verbete: CWE-22 tem verbete",
            id="com-e-sem-verbete",
        ),
    ],
)
def test_recusa_a_raiz_do_glossario(campos: dict[str, object], motivo: str) -> None:
    assert _recusa_do_glossario(**campos) == f"textos: glossario.toml: {motivo}"


@pytest.mark.parametrize("codigo", ["a", "a-b", "csrf", "a" * 40])
def test_le_o_codigo_na_forma(codigo: str) -> None:
    verbetes, _ = ler_glossario(glossario(verbete(codigo=codigo)))
    assert [lido.codigo for lido in verbetes] == [codigo]


@pytest.mark.parametrize(
    ("codigo", "motivo"),
    [
        pytest.param(AUSENTE, "não existe", id="ausente"),
        pytest.param(1, "não é texto", id="numero"),
        pytest.param("", "está em branco", id="vazio"),
        pytest.param("a" * 41, "passa de 40 caracteres", id="longo"),
        pytest.param("A", "não tem a forma de um código", id="maiuscula"),
        pytest.param("ação", "não tem a forma de um código", id="acento"),
        pytest.param("a1", "não tem a forma de um código", id="digito"),
        pytest.param("a b", "não tem a forma de um código", id="espaco"),
        pytest.param("a_b", "não tem a forma de um código", id="sublinhado"),
        pytest.param("-a", "não tem a forma de um código", id="hifen-antes"),
        pytest.param("a-", "não tem a forma de um código", id="hifen-depois"),
        pytest.param("a--b", "não tem a forma de um código", id="hifen-duplo"),
        pytest.param("a/../b", "não tem a forma de um código", id="caminho"),
    ],
)
def test_recusa_o_codigo_fora_da_forma(codigo: object, motivo: str) -> None:
    # Pela posição: um código recusado não pode aparecer na mensagem.
    assert _recusa_do_glossario(verbete(codigo=codigo)) == (
        f"textos: glossario.toml: verbete 1: campo codigo: {motivo}"
    )


def test_conta_a_posicao_do_verbete_a_partir_de_um() -> None:
    assert _recusa_do_glossario(verbete(), verbete(codigo="X")) == (
        "textos: glossario.toml: verbete 2: campo codigo: não tem a forma de um código"
    )


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        pytest.param({"outra": 1}, "tem chave desconhecida", id="chave-desconhecida"),
        pytest.param({"cwes": AUSENTE}, "campo cwes: não existe", id="sem-cwes"),
        pytest.param({"cwes": []}, "campo cwes: está vazio", id="cwes-vazio"),
        pytest.param({"cwes": [22]}, "campo cwes: não é texto", id="cwe-numero"),
        pytest.param(
            {"cwes": ["CWE-" + "1" * 27]}, "campo cwes: passa de 30 caracteres", id="cwe-longo"
        ),
        pytest.param(
            {"cwes": ["22"]},
            "campo cwes: tem um valor que não é um identificador CWE",
            id="cwe-fora-da-forma",
        ),
        pytest.param(
            {"cwes": ["CWE-22", "CWE-22"]}, "campo cwes: CWE-22 está repetido", id="cwe-repetido"
        ),
        # Em ordem de texto esta estaria certa.
        pytest.param(
            {"cwes": ["CWE-100", "CWE-22"]},
            "campo cwes: CWE-22 está fora da ordem numérica",
            id="cwe-fora-da-ordem",
        ),
        pytest.param({"pt": AUSENTE}, "campo pt: não existe", id="sem-textos"),
        pytest.param({"pt": "x"}, "campo pt: não é um objeto", id="textos-nao-tabela"),
        pytest.param(
            {"pt": textos_do_verbete(outra="x")},
            "campo pt: tem chave desconhecida",
            id="texto-desconhecido",
        ),
        # O inglês pode faltar; presente, passa pela mesma conferência.
        pytest.param({"en": "x"}, "campo en: não é um objeto", id="ingles-nao-tabela"),
        pytest.param(
            {"en": textos_do_verbete(outra="x")},
            "campo en: tem chave desconhecida",
            id="texto-desconhecido-em-ingles",
        ),
        pytest.param({"es": textos_do_verbete()}, "tem chave desconhecida", id="outro-idioma"),
        pytest.param(
            {"pt": AUSENTE, "en": textos_do_verbete()}, "campo pt: não existe", id="so-ingles"
        ),
    ],
)
def test_recusa_o_verbete(campos: dict[str, object], motivo: str) -> None:
    assert _recusa_do_glossario(verbete(**campos)) == (f"textos: glossario.toml: exemplo: {motivo}")


# ---------------------------------------------------------------------------
# Glossário: entre verbetes
# ---------------------------------------------------------------------------


def test_le_os_verbetes_em_ordem_de_codigo() -> None:
    verbetes, _ = ler_glossario(
        glossario(
            verbete(codigo="a", cwes=["CWE-1"]),
            # O hífen conta na ordem: sem ele, "ac" viria depois de "ab".
            verbete(codigo="a-c", cwes=["CWE-3"]),
            # O CWE menor que o do anterior: a ordem numérica é só dentro do verbete.
            verbete(codigo="ab", cwes=["CWE-2"]),
        )
    )
    assert [lido.codigo for lido in verbetes] == ["a", "a-c", "ab"]


def test_recusa_verbete_fora_da_ordem() -> None:
    assert _recusa_do_glossario(
        verbete(codigo="b", cwes=["CWE-1"]), verbete(codigo="a", cwes=["CWE-2"])
    ) == ("textos: glossario.toml: a: campo codigo: está fora da ordem alfabética")


@pytest.mark.parametrize(
    "codigos",
    [
        pytest.param(("a", "a"), id="vizinhos"),
        # A repetição vem antes da ordem: o motivo é o que ajuda a corrigir.
        pytest.param(("a", "b", "a"), id="separados"),
    ],
)
def test_recusa_codigo_repetido(codigos: tuple[str, ...]) -> None:
    verbetes = (
        verbete(codigo=codigo, cwes=[f"CWE-{numero}"])
        for numero, codigo in enumerate(codigos, start=1)
    )
    assert _recusa_do_glossario(*verbetes) == (
        "textos: glossario.toml: a: campo codigo: está repetido"
    )


def test_recusa_o_cwe_em_dois_verbetes() -> None:
    assert _recusa_do_glossario(
        verbete(codigo="a", cwes=["CWE-1", "CWE-2"]),
        verbete(codigo="b", cwes=["CWE-3"]),
        verbete(codigo="c", cwes=["CWE-2", "CWE-4"]),
    ) == ("textos: glossario.toml: c: campo cwes: CWE-2 já está em outro verbete")


# ---------------------------------------------------------------------------
# Resumos
# ---------------------------------------------------------------------------


def test_le_o_resumo_minimo() -> None:
    """Controle positivo das recusas."""
    assert dict(ler_resumos(resumos())) == {
        _CVE: Resumo("df4bef4bd77886a1", False, "O servidor de exemplo tem uma falha.")
    }


def test_le_a_marca_de_versao_maliciosa() -> None:
    assert ler_resumos(resumos(**{_CVE: resumo(maliciosa=True)}))[_CVE].maliciosa


def test_le_o_arquivo_sem_nenhum_resumo() -> None:
    assert dict(ler_resumos(b"")) == {}


def test_os_resumos_lidos_nao_mudam() -> None:
    lidos = ler_resumos(resumos())
    assert not hasattr(lidos, "__setitem__")


@pytest.mark.parametrize(
    ("campos", "motivo"),
    [
        pytest.param({"outra": 1}, "tem chave desconhecida", id="chave-desconhecida"),
        pytest.param({"descricao": AUSENTE}, "campo descricao: não existe", id="sem-impressao"),
        pytest.param({"descricao": 1}, "campo descricao: não é texto", id="impressao-numero"),
        pytest.param(
            {"descricao": "a" * 31},
            "campo descricao: passa de 30 caracteres",
            id="impressao-muito-longa",
        ),
        pytest.param({"pt": AUSENTE}, "campo pt: não existe", id="sem-texto"),
        pytest.param({"maliciosa": False}, "campo maliciosa: só pode ser true", id="falsa"),
        pytest.param({"maliciosa": 1}, "campo maliciosa: só pode ser true", id="um"),
        pytest.param({"maliciosa": "true"}, "campo maliciosa: só pode ser true", id="texto"),
    ],
)
def test_recusa_o_resumo(campos: dict[str, object], motivo: str) -> None:
    assert _recusa_dos_resumos(**{_CVE: resumo(**campos)}) == (
        f"textos: resumos.toml: {_CVE}: {motivo}"
    )


@pytest.mark.parametrize(
    "impressao",
    [
        pytest.param("0123456789abcde", id="um-a-menos"),
        pytest.param("0123456789abcdef0", id="um-a-mais"),
        pytest.param("0123456789ABCDEF", id="maiusculas"),
        pytest.param("0123456789abcdeg", id="fora-do-hexadecimal"),
        pytest.param("0123456789abcde٣", id="digito-de-outro-alfabeto"),
        pytest.param(" 123456789abcdef", id="espaco"),
    ],
)
def test_recusa_a_impressao_fora_da_forma(impressao: str) -> None:
    assert _recusa_dos_resumos(**{_CVE: resumo(descricao=impressao)}) == (
        f"textos: resumos.toml: {_CVE}: campo descricao: "
        "não tem 16 dígitos hexadecimais minúsculos"
    )


def test_le_a_impressao_nas_duas_pontas_do_alfabeto() -> None:
    """Controle positivo da forma da impressão."""
    lidos = ler_resumos(resumos(**{_CVE: resumo(descricao="0123456789abcdef")}))
    assert lidos[_CVE].descricao == "0123456789abcdef"


def test_recusa_o_resumo_que_nao_e_tabela() -> None:
    assert _recusa_dos_resumos(**{_CVE: "x"}) == f"textos: resumos.toml: {_CVE}: não é um objeto"


@pytest.mark.parametrize("cve", ["cve-2026-10002", "CVE-2026-1", "CVE-2026-10002/../x", "exemplo"])
def test_recusa_a_cve_fora_da_forma(cve: str) -> None:
    # Pela posição: uma CVE recusada não pode aparecer na mensagem.
    assert _recusa_dos_resumos(**{cve: resumo()}) == (
        "textos: resumos.toml: resumo 2: não é de um identificador CVE"
    )


def test_le_os_resumos_em_ordem_de_cve() -> None:
    """A ordem é numérica: em texto, 9999 viria depois de 10000."""
    cves = ["CVE-2025-99999", "CVE-2026-9999", "CVE-2026-10000", "CVE-2026-123158"]
    lidos = ler_resumos(em_toml({cve: resumo() for cve in cves}))
    assert list(lidos) == cves


@pytest.mark.parametrize(
    "cves",
    [
        pytest.param(("CVE-2026-10000", "CVE-2026-9999"), id="sequencia"),
        pytest.param(("CVE-2026-10000", "CVE-2025-99999"), id="ano"),
        # Em ordem com o primeiro, e fora de ordem com o vizinho.
        pytest.param(("CVE-2026-1000", "CVE-2026-3000", "CVE-2026-2000"), id="vizinho"),
    ],
)
def test_recusa_o_resumo_fora_da_ordem(cves: tuple[str, ...]) -> None:
    corpo = em_toml({cve: resumo() for cve in cves})
    assert _mensagem(lambda: ler_resumos(corpo)) == (
        f"textos: resumos.toml: {cves[-1]}: está fora da ordem de CVE"
    )


# ---------------------------------------------------------------------------
# Textos
# ---------------------------------------------------------------------------


@_IDIOMAS
@pytest.mark.parametrize("texto", _TEXTOS_ACEITOS)
def test_le_o_texto_sem_mudar_nada(texto: str, idioma: str) -> None:
    textos = textos_do_verbete(o_que_e=texto, como_evitar=texto)
    verbetes, _ = ler_glossario(glossario(verbete(**{idioma: textos})))
    lido = getattr(verbetes[0], idioma)
    assert (lido.o_que_e, lido.como_evitar) == (texto, texto)
    assert ler_resumos(resumos(**{_CVE: resumo(pt=texto)}))[_CVE].texto == texto


@_IDIOMAS
@pytest.mark.parametrize("campo", _CAMPOS_DO_VERBETE)
@pytest.mark.parametrize(("valor", "motivo"), _TEXTOS_RECUSADOS)
def test_recusa_o_texto_de_um_verbete(campo: str, valor: object, motivo: str, idioma: str) -> None:
    textos = textos_do_verbete(**{campo: valor})
    assert _recusa_do_glossario(verbete(**{idioma: textos})) == (
        f"textos: glossario.toml: exemplo: campo {idioma}: campo {campo}: {motivo}"
    )


@_IDIOMAS
@pytest.mark.parametrize("campo", _CAMPOS_DO_VERBETE)
def test_recusa_o_verbete_sem_um_dos_textos(campo: str, idioma: str) -> None:
    textos = textos_do_verbete(**{campo: AUSENTE})
    assert _recusa_do_glossario(verbete(**{idioma: textos})) == (
        f"textos: glossario.toml: exemplo: campo {idioma}: campo {campo}: não existe"
    )


@pytest.mark.parametrize(("valor", "motivo"), _TEXTOS_RECUSADOS)
def test_recusa_o_texto_de_um_resumo(valor: object, motivo: str) -> None:
    assert _recusa_dos_resumos(**{_CVE: resumo(pt=valor)}) == (
        f"textos: resumos.toml: {_CVE}: campo pt: {motivo}"
    )


@_IDIOMAS
@pytest.mark.parametrize(("campo", "teto"), _TETOS_DO_VERBETE)
def test_o_teto_de_cada_texto_de_um_verbete(campo: str, teto: int, idioma: str) -> None:
    # No teto exato, contado em caracteres e não em bytes.
    no_teto = textos_do_verbete(**{campo: "é" * teto})
    verbetes, _ = ler_glossario(glossario(verbete(**{idioma: no_teto})))
    assert getattr(getattr(verbetes[0], idioma), campo) == "é" * teto

    acima = textos_do_verbete(**{campo: "é" * (teto + 1)})
    assert _recusa_do_glossario(verbete(**{idioma: acima})) == (
        f"textos: glossario.toml: exemplo: campo {idioma}: campo {campo}: "
        f"passa de {teto} caracteres"
    )


def test_o_teto_do_texto_de_um_resumo() -> None:
    assert ler_resumos(resumos(**{_CVE: resumo(pt="é" * 220)}))[_CVE].texto == "é" * 220
    assert _recusa_dos_resumos(**{_CVE: resumo(pt="é" * 221)}) == (
        f"textos: resumos.toml: {_CVE}: campo pt: passa de 220 caracteres"
    )


# ---------------------------------------------------------------------------
# Arquivos
# ---------------------------------------------------------------------------


def _gravar(pasta: Path, arquivos: dict[str, bytes]) -> None:
    """
    Grava os arquivos de textos numa pasta.

    Args:
        pasta (Path): A pasta.
        arquivos (dict[str, bytes]): O conteúdo de cada arquivo.
    """
    for nome, conteudo in arquivos.items():
        (pasta / nome).write_bytes(conteudo)


def test_carrega_os_dois_arquivos_de_uma_pasta(tmp_path: Path) -> None:
    _gravar(tmp_path, {"glossario.toml": glossario(), "resumos.toml": resumos()})
    verbetes, sem_verbete = ler_glossario(glossario())
    assert carregar_textos(tmp_path) == Textos(verbetes, sem_verbete, ler_resumos(resumos()))


@pytest.mark.parametrize("ausente", ["glossario.toml", "resumos.toml"])
def test_recusa_a_pasta_sem_um_dos_arquivos(tmp_path: Path, ausente: str) -> None:
    arquivos = {"glossario.toml": glossario(), "resumos.toml": resumos()}
    del arquivos[ausente]
    _gravar(tmp_path, arquivos)
    assert _mensagem(lambda: carregar_textos(tmp_path)) == f"textos: {ausente}: não pode ser lido"


@pytest.mark.parametrize("malformado", ["glossario.toml", "resumos.toml"])
def test_recusa_a_pasta_com_um_arquivo_malformado(tmp_path: Path, malformado: str) -> None:
    arquivos = {"glossario.toml": glossario(), "resumos.toml": resumos()} | {malformado: b"a = "}
    _gravar(tmp_path, arquivos)
    assert _mensagem(lambda: carregar_textos(tmp_path)) == (
        f"textos: {malformado}: linha 1: não é um TOML válido"
    )


def test_os_arquivos_versionados_passam_na_conferencia() -> None:
    textos = carregar_textos()
    # Não estão vazios: sem isto, a conferência passaria sem conferir nada.
    assert textos.verbetes
    assert textos.sem_verbete
    assert textos.resumos
    # A conferência alcançou todos eles: os códigos e as CVEs saem na ordem que a leitura exige.
    codigos = [lido.codigo for lido in textos.verbetes]
    assert codigos == sorted(set(codigos))
    sequencias = [tuple(map(int, cve.split("-")[1:])) for cve in textos.resumos]
    assert all(antes < depois for antes, depois in pairwise(sequencias))


# ---------------------------------------------------------------------------
# Inglês obrigatório
# ---------------------------------------------------------------------------


def _sem_ingles(verbetes: tuple[Verbete, ...]) -> list[str]:
    """
    Aponta os verbetes sem os textos em inglês.

    A leitura aceita o verbete sem eles; a obrigação é do glossário do projeto, e esta conferência
    a cobra no portão.

    Args:
        verbetes (tuple[Verbete, ...]): Os verbetes lidos.

    Returns:
        list[str]: Os códigos dos verbetes sem inglês, na ordem do glossário.
    """
    return [lido.codigo for lido in verbetes if lido.en is None]


def test_aponta_so_o_verbete_sem_ingles() -> None:
    verbetes, _ = ler_glossario(
        glossario(
            verbete(codigo="a", cwes=["CWE-1"], en=textos_do_verbete()),
            verbete(codigo="b", cwes=["CWE-2"]),
        )
    )
    assert _sem_ingles(verbetes) == ["b"]


def test_todo_verbete_do_glossario_tem_o_ingles() -> None:
    verbetes = carregar_textos().verbetes
    # A conferência alcançou todos os verbetes do arquivo, e não só os primeiros.
    escritos = (PASTA / "glossario.toml").read_text(encoding="utf-8").count("\n[[verbete]]\n")
    assert len(verbetes) == escritos > 0
    assert _sem_ingles(verbetes) == []

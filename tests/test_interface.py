"""
Testes dos textos da interface e dos idiomas que um modelo permite gerar.

Cada recusa troca um ponto do arquivo versionado, que é o controle positivo: ele passa inteiro.
Isolamento: o arquivo versionado e pastas temporárias; nada usa a rede.
"""

import ast
import copy
import tomllib
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import cast

import pytest

from falhaviva import paginas
from falhaviva.erros import ErroDeColeta
from falhaviva.modelo import Catalogo, Item, Modelo
from falhaviva.paginas.frases import nome_da_tecnologia
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import (
    CHAVES,
    CHAVES_DE_PLURAL,
    Interface,
    carregar_interface,
    idiomas_completos,
    ler_interface,
    sem_palavra_sozinha,
    textos_do_verbete,
    textos_dos_verbetes,
    verbetes_que_faltam,
    verbetes_usados,
)
from falhaviva.tecnologias import Tecnologia
from falhaviva.textos import PASTA, TextosDoVerbete, Verbete
from tests.construtores import em_toml

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Uma tabela do arquivo, como o tomllib a lê.
type _Tabela = dict[str, object]

_ARQUIVO = PASTA / "interface.toml"

# O começo de toda mensagem de recusa.
_ONDE = "textos da interface: interface.toml"

# Um conjunto pequeno de textos, para o preenchimento não depender das frases do projeto.
_PEQUENA = Interface(
    Idioma.PT,
    {
        "acao.aviso": "Sem campo",
        "acao.atualizar.versao": "{pacote} e {versao} e {pacote}",
        "registro.linha.um": "{n} falha em {semana}",
        "registro.linha.varios": "{n} falhas em {semana}",
    },
)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _tabela() -> _Tabela:
    """
    Lê o arquivo versionado, sem conferência.

    Returns:
        _Tabela: A raiz.
    """
    return tomllib.loads(_ARQUIVO.read_text(encoding="utf-8"))


def _em(raiz: _Tabela, chave: str) -> _Tabela:
    """
    Acha a tabela de uma chave.

    Args:
        raiz (_Tabela): A raiz.
        chave (str): A chave, com pontos.

    Returns:
        _Tabela: A tabela.
    """
    tabela = raiz
    for nome in chave.split("."):
        tabela = cast(_Tabela, tabela[nome])
    return tabela


def _ler(raiz: _Tabela) -> dict[Idioma, Interface]:
    """
    Grava uma tabela em TOML e a lê com conferência.

    Args:
        raiz (_Tabela): A raiz.

    Returns:
        dict[Idioma, Interface]: Os textos de cada idioma.
    """
    return dict(ler_interface(em_toml(raiz)))


def _recusa(mudar: Callable[[_Tabela], object]) -> str:
    """
    Muda o arquivo versionado e dá a mensagem da recusa.

    Args:
        mudar (Callable[[_Tabela], object]): A mudança, feita na raiz.

    Returns:
        str: A mensagem.
    """
    raiz = _tabela()
    antes = copy.deepcopy(raiz)
    mudar(raiz)
    assert raiz != antes
    with pytest.raises(ErroDeColeta) as excecao:
        _ler(raiz)
    return str(excecao.value)


def _trocar(chave: str, **textos: object) -> Callable[[_Tabela], object]:
    """
    Dá a mudança que troca textos de uma chave.

    Args:
        chave (str): A chave, com pontos.
        **textos (object): O valor de cada idioma.

    Returns:
        Callable[[_Tabela], object]: A mudança.
    """
    return lambda raiz: _em(raiz, chave).update(textos)


# ---------------------------------------------------------------------------
# Arquivo versionado
# ---------------------------------------------------------------------------


def test_o_arquivo_versionado_traz_todas_as_chaves_nos_dois_idiomas() -> None:
    interface = carregar_interface()
    assert list(interface) == list(Idioma)
    formas = {f"{chave}.{forma}" for chave in CHAVES_DE_PLURAL for forma in ("um", "varios")}
    for idioma, lida in interface.items():
        assert lida.idioma is idioma
        assert set(lida.textos) == {*CHAVES, *formas}
    # Os idiomas não estão trocados nem são o mesmo.
    assert interface[Idioma.PT].texto("acao-curta.atualizar") == "Atualizar"
    assert interface[Idioma.EN].texto("acao-curta.atualizar") == "Update"


def test_o_arquivo_relido_de_uma_tabela_e_o_mesmo() -> None:
    """Controle positivo das recusas: só a mudança de cada uma é que derruba a leitura."""
    assert _ler(_tabela()) == dict(carregar_interface())


def test_toda_chave_declarada_e_usada_por_uma_pagina() -> None:
    usados: set[str] = set()
    for modulo in Path(paginas.__path__[0]).glob("*.py"):
        if modulo.name != "interface.py":
            arvore = ast.parse(modulo.read_text(encoding="utf-8"))
            usados |= {
                no.value
                for no in ast.walk(arvore)
                if isinstance(no, ast.Constant) and isinstance(no.value, str)
            }
    assert {*CHAVES, *CHAVES_DE_PLURAL} <= usados
    # Controle: uma chave que ninguém usa não está lá.
    assert "acao.inventada" not in usados


@pytest.mark.parametrize(
    ("tecnologia", "pt", "en"),
    [
        (Tecnologia.PHP, "PHP e CMS", "PHP and CMS"),
        (Tecnologia.JAVA, "Java", "Java"),
        (Tecnologia.PYTHON, "Python e IA", "Python and AI"),
        (Tecnologia.JS, "JavaScript", "JavaScript"),
        (Tecnologia.DOTNET, ".NET", ".NET"),
        (Tecnologia.CI, "Repositórios e CI", "Repositories and CI"),
        (Tecnologia.LINUX, "Linux", "Linux"),
        (Tecnologia.DADOS, "Bancos de dados", "Databases"),
        (Tecnologia.OUTRAS, "Outras linguagens", "Other languages"),
    ],
)
def test_o_nome_de_cada_tecnologia(tecnologia: Tecnologia, pt: str, en: str) -> None:
    interface = carregar_interface()
    assert nome_da_tecnologia(tecnologia, interface[Idioma.PT]) == pt
    assert nome_da_tecnologia(tecnologia, interface[Idioma.EN]) == en


# ---------------------------------------------------------------------------
# Preenchimento
# ---------------------------------------------------------------------------


def test_da_o_texto_sem_campo() -> None:
    assert _PEQUENA.texto("acao.aviso") == "Sem campo"


def test_preenche_cada_vez_que_o_campo_aparece() -> None:
    assert _PEQUENA.texto("acao.atualizar.versao", pacote="a", versao=2) == "a e 2 e a"


def test_o_valor_com_chaves_sai_como_esta() -> None:
    """Um nome de pacote não pode puxar outro campo, nem uma referência do ``re.sub``."""
    texto = _PEQUENA.texto("acao.atualizar.versao", pacote="{versao}", versao=r"\1\g<0>")
    assert texto == r"{versao} e \1\g<0> e {versao}"


@pytest.mark.parametrize(
    "campos",
    [
        pytest.param({}, id="nenhum"),
        pytest.param({"pacote": "a"}, id="falta-um"),
        pytest.param({"pacote": "a", "versao": "1", "outro": "x"}, id="sobra-um"),
    ],
)
def test_recusa_campos_que_nao_sao_os_do_texto(campos: dict[str, str]) -> None:
    with pytest.raises(ValueError, match=r"^acao\.atualizar\.versao: os campos não são os do"):
        _PEQUENA.texto("acao.atualizar.versao", **campos)


@pytest.mark.parametrize(
    ("n", "texto"),
    [
        (0, "0 falhas em maio"),
        (1, "1 falha em maio"),
        (2, "2 falhas em maio"),
        (11, "11 falhas em maio"),
    ],
)
def test_o_plural_so_e_um_com_um(n: int, texto: str) -> None:
    assert _PEQUENA.plural("registro.linha", n, semana="maio") == texto


def test_o_plural_recusa_campos_que_nao_sao_os_do_texto() -> None:
    with pytest.raises(ValueError, match=r"^registro\.linha\.varios: os campos não são os do"):
        _PEQUENA.plural("registro.linha", 2)


# ---------------------------------------------------------------------------
# Recusas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("corpo", "motivo"),
    [
        pytest.param(b"a = ", "linha 1: não é um TOML válido", id="toml"),
        pytest.param(b"\xff", "não é um TOML válido em UTF-8", id="utf-8"),
        pytest.param(b"", "campo tecnologia: não existe", id="vazio"),
    ],
)
def test_recusa_o_arquivo(corpo: bytes, motivo: str) -> None:
    with pytest.raises(ErroDeColeta) as excecao:
        ler_interface(corpo)
    assert str(excecao.value) == f"{_ONDE}: {motivo}"


@pytest.mark.parametrize(
    ("mudar", "motivo"),
    [
        pytest.param(lambda raiz: raiz.update(nova={}), "tem chave desconhecida", id="na-raiz"),
        pytest.param(
            lambda raiz: _em(raiz, "acao").update(nova={"pt": "a", "en": "b"}),
            "campo acao: tem chave desconhecida",
            id="numa-tabela",
        ),
        pytest.param(
            lambda raiz: _em(raiz, "acao.aviso").update(es="a"),
            "campo acao: campo aviso: tem chave desconhecida",
            id="idioma",
        ),
        pytest.param(
            lambda raiz: _em(raiz, "registro.linha").update(muitos={"pt": "{n}", "en": "{n}"}),
            "campo registro: campo linha: tem chave desconhecida",
            id="forma-do-plural",
        ),
        pytest.param(lambda raiz: raiz.pop("aviso"), "campo aviso: não existe", id="falta-tabela"),
        pytest.param(
            lambda raiz: _em(raiz, "acao").pop("aviso"),
            "campo acao: campo aviso: não existe",
            id="falta-chave",
        ),
        pytest.param(
            lambda raiz: _em(raiz, "registro.linha").pop("um"),
            "campo registro: campo linha: campo um: não existe",
            id="falta-um",
        ),
        pytest.param(
            lambda raiz: _em(raiz, "registro.linha").pop("varios"),
            "campo registro: campo linha: campo varios: não existe",
            id="falta-varios",
        ),
        pytest.param(
            lambda raiz: _em(raiz, "acao").update(aviso="a"),
            "campo acao: campo aviso: não é um objeto",
            id="chave-sem-tabela",
        ),
    ],
)
def test_recusa_a_chave(mudar: Callable[[_Tabela], object], motivo: str) -> None:
    assert _recusa(mudar) == f"{_ONDE}: {motivo}"


@pytest.mark.parametrize("idioma", list(Idioma))
def test_recusa_a_chave_sem_um_dos_idiomas(idioma: Idioma) -> None:
    motivo = _recusa(lambda raiz: _em(raiz, "acao.aviso").pop(idioma.value))
    assert motivo == f"{_ONDE}: campo acao: campo aviso: campo {idioma}: não existe"


@pytest.mark.parametrize("idioma", list(Idioma))
@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        pytest.param(1, "não é texto", id="numero"),
        pytest.param("", "está em branco", id="vazio"),
        pytest.param("  ", "está em branco", id="so-espacos"),
        pytest.param("a" * 401, "passa de 400 caracteres", id="longo"),
        pytest.param(
            f"a{chr(0x202E)}b", "tem caractere de controle ou de formatação", id="controle"
        ),
        pytest.param("a <b", "tem < ou >", id="menor"),
        pytest.param("a >b", "tem < ou >", id="maior"),
        pytest.param("a ", "tem espaço nas pontas, repetido ou diferente do comum", id="ponta"),
        pytest.param("veja www.exemplo", "tem endereço", id="endereco"),
        pytest.param("a {", "tem { ou } fora de um campo", id="abre"),
        pytest.param("a }", "tem { ou } fora de um campo", id="fecha"),
        pytest.param("a {}", "tem { ou } fora de um campo", id="sem-nome"),
        pytest.param("a {B}", "tem { ou } fora de um campo", id="maiuscula"),
        pytest.param("a {b!r}", "tem { ou } fora de um campo", id="conversao"),
        pytest.param("a {b:3}", "tem { ou } fora de um campo", id="formato"),
        pytest.param("a {b.c}", "tem { ou } fora de um campo", id="atributo"),
        pytest.param("a {{b}}", "tem { ou } fora de um campo", id="dupla"),
    ],
)
def test_recusa_o_texto(texto: object, motivo: str, idioma: Idioma) -> None:
    assert _recusa(_trocar("acao.aviso", **{idioma.value: texto})) == (
        f"{_ONDE}: campo acao: campo aviso: campo {idioma}: {motivo}"
    )


def test_aceita_o_texto_no_teto() -> None:
    """Controle positivo do tamanho e das chaves de um campo."""
    raiz = _tabela()
    texto = "{b} " + "a" * 396
    _trocar("acao.aviso", pt=texto, en=texto)(raiz)
    assert _ler(raiz)[Idioma.EN].texto("acao.aviso", b=1) == "1 " + "a" * 396


@pytest.mark.parametrize(
    "textos",
    [
        pytest.param({"pt": "a {b}", "en": "a"}, id="falta-no-ingles"),
        pytest.param({"pt": "a", "en": "a {b}"}, id="sobra-no-ingles"),
        pytest.param({"pt": "a {b}", "en": "a {c}"}, id="outro-nome"),
    ],
)
def test_recusa_campos_diferentes_entre_os_idiomas(textos: dict[str, str]) -> None:
    assert _recusa(_trocar("acao.aviso", **textos)) == (
        f"{_ONDE}: campo acao: campo aviso: campo en: não tem os mesmos campos de pt"
    )


def test_a_ordem_dos_campos_muda_com_o_idioma() -> None:
    """Controle positivo da paridade: os mesmos campos, noutra ordem e repetidos."""
    raiz = _tabela()
    _trocar("acao.aviso", pt="{a} de {b}", en="{b} {a} {b}")(raiz)
    assert _ler(raiz)[Idioma.EN].texto("acao.aviso", a=1, b=2) == "2 1 2"


@pytest.mark.parametrize(
    ("um", "varios", "motivo"),
    [
        pytest.param("{a}", "{n} {a}", "não tem {n}", id="um-sem-quantidade"),
        pytest.param("a", "b", "não tem {n}", id="nenhum-com-quantidade"),
        pytest.param("{n} {a}", "{a}", "um e varios não têm os mesmos campos", id="varios-sem"),
        pytest.param("{n}", "{n} {a}", "um e varios não têm os mesmos campos", id="um-sem-outro"),
    ],
)
def test_recusa_o_plural(um: str, varios: str, motivo: str) -> None:
    def mudar(raiz: _Tabela) -> None:
        """
        Troca as duas formas nos dois idiomas.

        Args:
            raiz (_Tabela): A raiz.
        """
        _trocar("registro.linha.um", pt=um, en=um)(raiz)
        _trocar("registro.linha.varios", pt=varios, en=varios)(raiz)

    assert _recusa(mudar) == f"{_ONDE}: campo registro.linha: {motivo}"


# ---------------------------------------------------------------------------
# Pasta
# ---------------------------------------------------------------------------


def test_carrega_o_arquivo_de_uma_pasta(tmp_path: Path) -> None:
    raiz = _tabela()
    _trocar("acao.aviso", pt="Outro", en="Other")(raiz)
    (tmp_path / "interface.toml").write_bytes(em_toml(raiz))
    assert carregar_interface(tmp_path)[Idioma.PT].texto("acao.aviso") == "Outro"


def test_recusa_a_pasta_sem_o_arquivo(tmp_path: Path) -> None:
    with pytest.raises(ErroDeColeta) as excecao:
        carregar_interface(tmp_path)
    assert str(excecao.value) == f"{_ONDE}: não pode ser lido"


# ---------------------------------------------------------------------------
# Idiomas de um modelo
# ---------------------------------------------------------------------------


_PORTUGUES = TextosDoVerbete("nome", "o que é", "o que permite", "como evitar")
_INGLES = TextosDoVerbete("name", "what", "allows", "avoid")

_COM_INGLES = Verbete("com-ingles", ("CWE-1",), _PORTUGUES, _INGLES)
_SEM_INGLES = Verbete("sem-ingles", ("CWE-2",), _PORTUGUES)
_OUTRO_SEM = Verbete("outro-sem", ("CWE-3",), _PORTUGUES)


def _modelo(*tipos: str, glossario: tuple[Verbete, ...]) -> Modelo:
    """
    Monta um modelo com um item.

    Args:
        *tipos (str): Os tipos do item.
        glossario (tuple[Verbete, ...]): Os verbetes do modelo.

    Returns:
        Modelo: O modelo.
    """
    item = Item(
        cve="CVE-2026-10001",
        entrada=date(2026, 11, 27),
        fabricante="Exemplo",
        produto="Servidor",
        nome="Nome",
        descricao="Descrição.",
        cwes=(),
        ransomware=False,
        links=(),
        avisos=(),
        motivos=(),
        tecnologias=(),
        pacotes=(),
        tipos=tipos,
        resumo=None,
        acao=None,
        sem_suporte=False,
    )
    momento = datetime(2026, 11, 27, tzinfo=UTC)
    return Modelo(
        formato=1,
        cobertura_desde=date(2025, 12, 1),
        coletado_em=momento,
        catalogo=Catalogo("2026.11.27", momento),
        itens=(item,),
        glossario=glossario,
    )


def test_os_textos_de_um_verbete_em_cada_idioma() -> None:
    assert textos_do_verbete(_COM_INGLES, Idioma.PT) == _PORTUGUES
    assert textos_do_verbete(_COM_INGLES, Idioma.EN) == _INGLES
    assert textos_do_verbete(_SEM_INGLES, Idioma.EN) is None


def test_o_modelo_com_todos_os_textos_tem_os_dois_idiomas() -> None:
    modelo = _modelo("com-ingles", glossario=(_COM_INGLES,))
    assert verbetes_que_faltam(modelo) == {Idioma.PT: (), Idioma.EN: ()}
    assert idiomas_completos(modelo) == (Idioma.PT, Idioma.EN)


def test_um_verbete_sem_ingles_tira_o_ingles() -> None:
    modelo = _modelo(
        "sem-ingles", "com-ingles", "outro-sem", glossario=(_COM_INGLES, _OUTRO_SEM, _SEM_INGLES)
    )
    assert verbetes_que_faltam(modelo) == {Idioma.PT: (), Idioma.EN: ("outro-sem", "sem-ingles")}
    assert idiomas_completos(modelo) == (Idioma.PT,)


def test_o_verbete_que_ninguem_usa_nao_conta() -> None:
    modelo = _modelo("com-ingles", glossario=(_SEM_INGLES, _COM_INGLES))
    assert verbetes_usados(modelo) == (_COM_INGLES,)
    assert idiomas_completos(modelo) == (Idioma.PT, Idioma.EN)
    # Controle: usado, o mesmo verbete conta.
    usado = replace(modelo, itens=(replace(modelo.itens[0], tipos=("sem-ingles",)),))
    assert verbetes_usados(usado) == (_SEM_INGLES,)
    assert idiomas_completos(usado) == (Idioma.PT,)


def test_os_textos_dos_verbetes_usados() -> None:
    modelo = _modelo("com-ingles", glossario=(_COM_INGLES, _SEM_INGLES))
    assert textos_dos_verbetes(modelo, Idioma.PT) == {"com-ingles": _PORTUGUES}
    assert textos_dos_verbetes(modelo, Idioma.EN) == {"com-ingles": _INGLES}


def test_recusa_os_textos_de_um_idioma_a_que_falta_verbete() -> None:
    modelo = _modelo("com-ingles", "sem-ingles", glossario=(_COM_INGLES, _SEM_INGLES))
    with pytest.raises(ValueError, match=r"^sem-ingles: não tem texto em en$"):
        textos_dos_verbetes(modelo, Idioma.EN)
    # Controle: em português não falta nenhum.
    assert set(textos_dos_verbetes(modelo, Idioma.PT)) == {"com-ingles", "sem-ingles"}


# ---------------------------------------------------------------------------
# Formas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("idioma", "partes"),
    [
        (Idioma.PT, ("Consulte também o ", ", da CISA.")),
        (Idioma.EN, ("Check the ", " as well.")),
    ],
)
def test_o_que_um_texto_tem_em_volta_do_campo(idioma: Idioma, partes: tuple[str, str]) -> None:
    assert carregar_interface()[idioma].em_volta("parado.consulte", "kev") == partes


@pytest.mark.parametrize(
    "texto", ["sem campo", "{outro}", "{kev} e {outro}", "{outro} e {kev}", "{kev} e {kev}"]
)
def test_recusa_o_texto_em_que_o_campo_nao_e_o_unico(texto: str) -> None:
    def em_volta(texto: str) -> tuple[str, str]:
        return Interface(Idioma.PT, {"parado.consulte": texto}).em_volta("parado.consulte", "kev")

    with pytest.raises(ValueError, match=r"^parado\.consulte: o campo não é o único do texto$"):
        em_volta(texto)
    # Controle: com o campo uma vez só, dá o que há em volta.
    assert em_volta("antes {kev} depois") == ("antes ", " depois")


def test_as_formas_de_um_plural_deixam_a_quantidade_por_preencher() -> None:
    portugues = carregar_interface()[Idioma.PT]
    assert portugues.formas("resposta.total", tecnologias="PHP", semanas=26) == (
        "PHP: {n} falha nas últimas 26 semanas.",
        "PHP: {n} falhas nas últimas 26 semanas.",
    )


def test_recusa_as_formas_com_campos_que_nao_sao_os_do_texto() -> None:
    portugues = carregar_interface()[Idioma.PT]
    with pytest.raises(ValueError, match=r"^resposta\.total\.um: os campos não são os do texto$"):
        portugues.formas("resposta.total", semanas=26)


# ---------------------------------------------------------------------------
# Palavra sozinha
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "Marque o que você usa para ver só o que interessa.",
            "Marque o que você usa para ver só o que\xa0interessa.",
        ),
        ("Veja no aviso se há versão corrigida", "Veja no aviso se há versão\xa0corrigida"),
        ("um dois três quatro cinco ", "um dois três quatro\xa0cinco "),
    ],
)
def test_junta_as_duas_ultimas_palavras_da_frase(texto: str, esperado: str) -> None:
    assert sem_palavra_sozinha(texto) == esperado


@pytest.mark.parametrize(
    "texto", ["Outras linguagens", "Ver as 89 anteriores", "", "um dois três quatro\xa0cinco"]
)
def test_o_rotulo_e_a_frase_ja_junta_ficam_como_vieram(texto: str) -> None:
    assert sem_palavra_sozinha(texto) == texto
    # Controle: com a quinta palavra, o rótulo ganha a junção.
    assert sem_palavra_sozinha("um dois três quatro cinco") == "um dois três quatro\xa0cinco"


def test_os_textos_dos_verbetes_nao_deixam_palavra_sozinha() -> None:
    longos = TextosDoVerbete(
        "um nome de cinco palavras",
        "o que é, em cinco palavras",
        "o que permite a quem ataca",
        "como evitar no código da aplicação",
    )
    verbete = Verbete("longo", ("CWE-1",), longos, _INGLES)
    textos = textos_dos_verbetes(_modelo("longo", glossario=(verbete,)), Idioma.PT)["longo"]
    assert textos == TextosDoVerbete(
        "um nome de cinco palavras",
        "o que é, em cinco\xa0palavras",
        "o que permite a quem\xa0ataca",
        "como evitar no código da\xa0aplicação",
    )

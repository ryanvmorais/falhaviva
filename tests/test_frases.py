"""
Testes do nome, da ação, do aviso, das versões e do comando de um item.

Cada caso vem com o vizinho que dá outra frase, e cada nome recusado, com o controle aceito.
Isolamento: itens montados à mão e os textos versionados da interface; nenhum comando é executado.
"""

from collections.abc import Callable
from dataclasses import replace
from datetime import date

import pytest

from falhaviva.classificacao import Motivo
from falhaviva.explicacao import Acao
from falhaviva.ghsa import Faixa, Pacote
from falhaviva.modelo import Item
from falhaviva.paginas.frases import (
    Versoes,
    acao_curta,
    acao_em_destaque,
    apoio_da_acao,
    comando_de_versao,
    endereco_do_aviso,
    frase_da_acao,
    no_comeco,
    nome_do_ecossistema,
    nome_do_item,
    nomes_das_tecnologias,
    passos_da_acao,
    resumo_do_item,
    texto_do_aviso,
    versoes_do_pacote,
)
from falhaviva.paginas.idiomas import Idioma
from falhaviva.paginas.interface import Interface, carregar_interface
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_PT = carregar_interface()[Idioma.PT]
_EN = carregar_interface()[Idioma.EN]

# Faixas com e sem versão corrigida.
_CORRIGIDA = Faixa("< 1.2.3", "1.2.3")
_OUTRA_CORRIGIDA = Faixa(">= 2, < 2.0.1", "2.0.1")
_SEM = Faixa("<= 3", None)

_AVISO = "https://example.com/aviso"
_GHSA = "https://github.com/advisories/GHSA-jfh8-c2jp-5v3q"
_NVD = "https://nvd.nist.gov/vuln/detail/CVE-2026-10001"

# O item que atinge quem programa, sem pacote.
_ITEM = Item(
    cve="CVE-2026-10001",
    entrada=date(2026, 11, 27),
    fabricante="Exemplo",
    produto="Servidor",
    nome="Nome",
    descricao="Descrição.",
    cwes=(),
    ransomware=False,
    links=(_AVISO,),
    avisos=(_GHSA,),
    motivos=(Motivo.PACOTE,),
    tecnologias=(Tecnologia.JS,),
    pacotes=(),
    tipos=(),
    resumo=None,
    acao=Acao.AVISO,
    sem_suporte=False,
)


# ---------------------------------------------------------------------------
# Construtores
# ---------------------------------------------------------------------------


def _pacote(nome: str, *faixas: Faixa, ecossistema: str = "npm") -> Pacote:
    """
    Monta um pacote.

    Args:
        nome (str): O nome.
        *faixas (Faixa): As faixas.
        ecossistema (str, optional): O ecossistema. Padrão: ``"npm"``.

    Returns:
        Pacote: O pacote.
    """
    return Pacote(ecossistema, nome, faixas)


def _item(acao: Acao | None, *pacotes: Pacote) -> Item:
    """
    Monta um item com uma ação.

    Args:
        acao (Acao | None): A ação.
        *pacotes (Pacote): Os pacotes.

    Returns:
        Item: O item.
    """
    return replace(_ITEM, acao=acao, pacotes=pacotes)


# ---------------------------------------------------------------------------
# Nome
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "no_titulo"),
    [
        ("injeção de SQL", "Injeção de SQL"),
        ("ética", "Ética"),
        ("XSS e mais", "XSS e mais"),
        ("a", "A"),
    ],
)
def test_no_comeco_so_muda_a_primeira_letra(texto: str, no_titulo: str) -> None:
    assert no_comeco(texto) == no_titulo


@pytest.mark.parametrize(
    ("fabricante", "produto", "nome"),
    [
        # O produto não diz o fabricante.
        pytest.param("Drupal", "Core", "Drupal Core", id="junta"),
        pytest.param("Linux", "Kernel", "Linux Kernel", id="junta-outro"),
        # O produto contém o nome do fabricante.
        pytest.param("WordPress", "WordPress Core", "WordPress Core", id="contem"),
        pytest.param("OWNCLOUD", "ownCloud", "ownCloud", id="contem-maiusculas"),
        pytest.param("Prettier", "eslint-config-prettier", "eslint-config-prettier", id="no-fim"),
        # A primeira palavra do produto está no nome do fabricante.
        pytest.param("Project MONAI", "MONAI Label", "MONAI Label", id="primeira-palavra"),
        pytest.param("Ray-Project", "Ray", "Ray", id="hifen"),
        pytest.param("Ray_Project", "RAY", "RAY", id="sublinhado"),
        # A segunda palavra não basta, nem um pedaço de palavra.
        pytest.param("Project MONAI", "Label MONAI", "Project MONAI Label MONAI", id="segunda"),
        pytest.param("CoreOS", "Core", "CoreOS Core", id="pedaco"),
    ],
)
def test_o_nome_do_item(fabricante: str, produto: str, nome: str) -> None:
    assert nome_do_item(replace(_ITEM, fabricante=fabricante, produto=produto)) == nome


# ---------------------------------------------------------------------------
# Ação
# ---------------------------------------------------------------------------


_FAIXAS_PT = "Atualize cada pacote para a versão corrigida da faixa que você usa"
_FAIXAS_EN = "Update each package to the fixed version for the range you use"
_CONTER_PT = "Remova a versão maliciosa e troque as credenciais antes de atualizar"
_CONTER_EN = "Remove the malicious version and rotate your credentials before updating"


@pytest.mark.parametrize(
    ("item", "pt", "en"),
    [
        pytest.param(
            _item(Acao.ATUALIZAR, _pacote("a", _CORRIGIDA)),
            "Atualize a para a 1.2.3 ou mais nova",
            "Update a to 1.2.3 or newer",
            id="atualizar-um-pacote-uma-faixa",
        ),
        pytest.param(
            _item(Acao.ATUALIZAR, _pacote("a", _CORRIGIDA, _OUTRA_CORRIGIDA)),
            _FAIXAS_PT,
            _FAIXAS_EN,
            id="atualizar-um-pacote-duas-faixas",
        ),
        pytest.param(
            _item(Acao.ATUALIZAR, _pacote("a", _CORRIGIDA, _SEM)),
            _FAIXAS_PT,
            _FAIXAS_EN,
            id="atualizar-uma-das-faixas-sem-correcao",
        ),
        pytest.param(
            _item(Acao.ATUALIZAR, _pacote("a", _CORRIGIDA), _pacote("b", _CORRIGIDA)),
            _FAIXAS_PT,
            _FAIXAS_EN,
            id="atualizar-dois-pacotes",
        ),
        # A leitura recusa este item; a frase, ainda assim, não inventa uma versão.
        pytest.param(
            _item(Acao.ATUALIZAR, _pacote("a", _SEM)),
            _FAIXAS_PT,
            _FAIXAS_EN,
            id="atualizar-sem-versao",
        ),
        pytest.param(_item(Acao.CONTER), _CONTER_PT, _CONTER_EN, id="conter-sem-pacote"),
        pytest.param(
            _item(Acao.CONTER, _pacote("a", _CORRIGIDA)), _CONTER_PT, _CONTER_EN, id="conter"
        ),
        pytest.param(
            _item(Acao.SEM_CORRECAO, _pacote("a", _SEM)),
            "Sem correção registrada para a: confira o aviso",
            "No recorded fix for a: check the advisory",
            id="sem-correcao-um-pacote",
        ),
        pytest.param(
            _item(Acao.SEM_CORRECAO, _pacote("a", _SEM), _pacote("b", _SEM)),
            "Sem correção registrada: confira o aviso",
            "No recorded fix: check the advisory",
            id="sem-correcao-dois-pacotes",
        ),
        pytest.param(
            _item(Acao.AVISO),
            "Veja no aviso se há versão corrigida",
            "Check the advisory to see whether there is a fixed version",
            id="aviso",
        ),
    ],
)
def test_a_frase_da_acao(item: Item, pt: str, en: str) -> None:
    assert frase_da_acao(item, _PT) == pt
    assert frase_da_acao(item, _EN) == en


@pytest.mark.parametrize(
    ("acao", "pt", "en"),
    [
        (Acao.ATUALIZAR, "Atualizar", "Update"),
        (Acao.CONTER, "Conter: versão maliciosa", "Contain: malicious version"),
        (Acao.SEM_CORRECAO, "Sem correção registrada", "No recorded fix"),
        (Acao.AVISO, "Conferir o aviso", "Check the advisory"),
    ],
)
def test_a_forma_curta_da_acao(acao: Acao, pt: str, en: str) -> None:
    assert acao_curta(_item(acao), _PT) == pt
    assert acao_curta(_item(acao), _EN) == en


@pytest.mark.parametrize(
    ("item", "pt", "en"),
    [
        pytest.param(
            _item(Acao.SEM_CORRECAO, _pacote("a", _SEM)),
            "não registra uma versão corrigida deste pacote.",
            "does not record a fixed version of this package.",
            id="sem-correcao-um-pacote",
        ),
        pytest.param(
            _item(Acao.SEM_CORRECAO, _pacote("a", _SEM), _pacote("b", _SEM)),
            "não registra uma versão corrigida destes pacotes.",
            "does not record a fixed version of these packages.",
            id="sem-correcao-dois-pacotes",
        ),
        pytest.param(
            _item(Acao.AVISO),
            "não liga esta falha a um pacote.",
            "does not link this flaw to a package.",
            id="aviso",
        ),
    ],
)
def test_o_apoio_da_acao(item: Item, pt: str, en: str) -> None:
    for interface, trecho in ((_PT, pt), (_EN, en)):
        apoio = apoio_da_acao(item, interface)
        assert apoio is not None
        assert trecho in apoio


@pytest.mark.parametrize("acao", [Acao.ATUALIZAR, Acao.CONTER])
def test_a_acao_que_dispensa_apoio(acao: Acao) -> None:
    assert apoio_da_acao(_item(acao, _pacote("a", _CORRIGIDA)), _PT) is None


_REMOVER = "Remova a versão maliciosa dos projetos, das máquinas e da CI."
_TROCAR = "Troque as credenciais que estavam ao alcance dela: tokens, chaves e senhas."
_ATUALIZAR = "Só então atualize para uma versão da lista abaixo."
_VOLTAR = "Só então volte a usar o pacote, na versão que o aviso indicar."


@pytest.mark.parametrize(
    ("pacotes", "ultimo"),
    [
        pytest.param((), _VOLTAR, id="sem-pacote"),
        pytest.param((_pacote("a", _SEM),), _VOLTAR, id="sem-correcao"),
        pytest.param((_pacote("a", _SEM, _CORRIGIDA),), _ATUALIZAR, id="uma-faixa-corrigida"),
        pytest.param(
            (_pacote("a", _SEM), _pacote("b", _CORRIGIDA)), _ATUALIZAR, id="um-pacote-corrigido"
        ),
    ],
)
def test_os_passos_de_uma_versao_maliciosa(pacotes: tuple[Pacote, ...], ultimo: str) -> None:
    passos = passos_da_acao(_item(Acao.CONTER, *pacotes), _PT)
    assert passos == (_REMOVER, _TROCAR, ultimo)


def test_os_passos_em_ingles() -> None:
    assert passos_da_acao(_item(Acao.CONTER, _pacote("a", _CORRIGIDA)), _EN) == (
        "Remove the malicious version from your projects, machines and CI.",
        "Rotate the credentials it could reach: tokens, keys and passwords.",
        "Only then update to a version from the list below.",
    )
    assert passos_da_acao(_item(Acao.CONTER), _EN)[-1] == (
        "Only then go back to using the package, at the version the advisory gives."
    )


@pytest.mark.parametrize("acao", [acao for acao in Acao if acao is not Acao.CONTER])
def test_as_outras_acoes_nao_tem_passos(acao: Acao) -> None:
    assert passos_da_acao(_item(acao, _pacote("a", _CORRIGIDA)), _PT) == ()


@pytest.mark.parametrize("dizer", [frase_da_acao, acao_curta, apoio_da_acao, passos_da_acao])
def test_o_item_sem_acao_e_recusado(dizer: Callable[[Item, Interface], object]) -> None:
    with pytest.raises(ValueError, match=r"^CVE-2026-10001: não tem ação$"):
        dizer(_item(None), _PT)


# ---------------------------------------------------------------------------
# Aviso
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("links", "avisos", "endereco"),
    [
        pytest.param((_AVISO, "https://example.com/outro"), (_GHSA,), _AVISO, id="primeiro"),
        pytest.param((_NVD, _AVISO), (_GHSA,), _AVISO, id="depois-do-nvd"),
        pytest.param(("https://NVD.nist.gov/a", _AVISO), (), _AVISO, id="nvd-em-maiusculas"),
        pytest.param(
            ("https://nvd.nist.gov.example.com/a",),
            (_GHSA,),
            "https://nvd.nist.gov.example.com/a",
            id="so-parece-o-nvd",
        ),
        pytest.param((_NVD,), (_GHSA, "https://example.com/b"), _GHSA, id="ghsa"),
        pytest.param((), (_GHSA,), _GHSA, id="sem-notas"),
        pytest.param(("https://nvd.nist.gov/outra",), (), _NVD, id="so-o-nvd"),
        pytest.param((), (), _NVD, id="sem-nada"),
    ],
)
def test_o_endereco_do_aviso(
    links: tuple[str, ...], avisos: tuple[str, ...], endereco: str
) -> None:
    assert endereco_do_aviso(replace(_ITEM, links=links, avisos=avisos)) == endereco


def test_o_texto_do_aviso_diz_o_dominio() -> None:
    assert texto_do_aviso(_ITEM, _PT) == "Abrir o aviso (example.com)"
    assert texto_do_aviso(_ITEM, _EN) == "Open the advisory (example.com)"
    # O domínio é o do endereço escolhido, e não o do primeiro.
    ghsa = replace(_ITEM, links=(_NVD,))
    assert texto_do_aviso(ghsa, _PT) == "Abrir o aviso (github.com)"


# ---------------------------------------------------------------------------
# Versões
# ---------------------------------------------------------------------------


def test_cada_faixa_diz_a_sua_correcao() -> None:
    """A faixa sem correção não herda a da vizinha."""
    pacote = _pacote("a", _CORRIGIDA, _SEM, _OUTRA_CORRIGIDA)
    assert versoes_do_pacote(pacote, _PT) == (
        Versoes("< 1.2.3", "1.2.3", True),
        Versoes("<= 3", "sem correção registrada", False),
        Versoes(">= 2, < 2.0.1", "2.0.1", True),
    )
    assert versoes_do_pacote(pacote, _EN)[1] == Versoes("<= 3", "no recorded fix", False)


def test_as_faixas_com_a_mesma_correcao_ficam_juntas() -> None:
    pacote = _pacote("a", Faixa("= 1", "3"), _SEM, Faixa("= 2", "3"), Faixa("= 9", None))
    assert versoes_do_pacote(pacote, _PT) == (
        Versoes("= 1 | = 2", "3", True),
        Versoes("<= 3 | = 9", "sem correção registrada", False),
    )


# ---------------------------------------------------------------------------
# Comando
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("ecossistema", "nome", "comando"),
    [
        ("pip", "litellm", "pip show litellm"),
        ("pip", "Zope.Interface_2-x", "pip show Zope.Interface_2-x"),
        ("pip", "a", "pip show a"),
        ("npm", "n8n", "npm ls n8n"),
        ("npm", "@react-native-community/cli", "npm ls @react-native-community/cli"),
        ("npm", "a.b_c-d", "npm ls a.b_c-d"),
        ("composer", "drupal/core", "composer show drupal/core"),
        ("composer", "a.b_c-d/e.f_g-h", "composer show a.b_c-d/e.f_g-h"),
        (
            "maven",
            "org.apache.struts:struts2-core",
            'mvn dependency:tree "-Dincludes=org.apache.struts:struts2-core"',
        ),
        ("maven", "A.b_c-d:E.f_g-h", 'mvn dependency:tree "-Dincludes=A.b_c-d:E.f_g-h"'),
        ("go", "gitea.dev", "go list -m gitea.dev"),
        ("go", "git-hub.com/Aqua_s-e.c/trivy/v2", "go list -m git-hub.com/Aqua_s-e.c/trivy/v2"),
    ],
)
def test_o_comando_de_cada_ecossistema(ecossistema: str, nome: str, comando: str) -> None:
    """Controle positivo dos nomes recusados."""
    assert comando_de_versao(_pacote(nome, _CORRIGIDA, ecossistema=ecossistema)) == comando


# Um nome aceito por ecossistema, em que cada sinal hostil é posto.
_ACEITOS = {
    "pip": "exemplo",
    "npm": "exemplo",
    "composer": "exemplo/pacote",
    "maven": "org.exemplo:pacote",
    "go": "exemplo.dev/pacote",
}


@pytest.mark.parametrize("ecossistema", list(_ACEITOS))
@pytest.mark.parametrize(
    "hostil",
    [
        " ",
        ";",
        "&",
        "|",
        "$(a)",
        "`a`",
        '"',
        "'",
        "\\",
        "\n",
        ">",
        "<",
        "*",
        "?",
        "%a%",
        "!",
        "{nome}",
        "(",
        "#",
        "=",
        ",",
        "é",
        # Um dígito de outro alfabeto, que \d aceitaria.
        chr(0x0661),
    ],
)
def test_recusa_o_nome_com_sinal_do_terminal(ecossistema: str, hostil: str) -> None:
    aceito = _ACEITOS[ecossistema]
    assert comando_de_versao(_pacote(aceito, _CORRIGIDA, ecossistema=ecossistema)) is not None
    for nome in (hostil + aceito, aceito + hostil, aceito[:3] + hostil + aceito[3:]):
        assert comando_de_versao(_pacote(nome, _CORRIGIDA, ecossistema=ecossistema)) is None


@pytest.mark.parametrize("ecossistema", list(_ACEITOS))
def test_recusa_o_nome_que_o_comando_leria_como_opcao(ecossistema: str) -> None:
    for opcao in ("-", "--", "-g "):
        nome = opcao + _ACEITOS[ecossistema]
        assert comando_de_versao(_pacote(nome, _CORRIGIDA, ecossistema=ecossistema)) is None


@pytest.mark.parametrize(
    ("ecossistema", "nome"),
    [
        ("pip", ""),
        ("pip", ".exemplo"),
        ("pip", "exemplo-"),
        ("pip", "exemplo/pacote"),
        ("pip", "exemplo@1"),
        ("npm", ""),
        ("npm", "Exemplo"),
        ("npm", "@exemplo"),
        ("npm", "@Exemplo/pacote"),
        ("npm", "@-exemplo/pacote"),
        ("npm", "@exemplo/-pacote"),
        ("npm", "exemplo/pacote"),
        ("npm", "@exemplo/pacote/outro"),
        ("npm", "exemplo@1"),
        ("npm", ".exemplo"),
        ("composer", ""),
        ("composer", "exemplo"),
        ("composer", "Exemplo/pacote"),
        ("composer", "exemplo/Pacote"),
        ("composer", "exemplo/-pacote"),
        ("composer", "exemplo/pacote/outro"),
        ("composer", "exemplo/pacote:1"),
        ("maven", ""),
        ("maven", "org.exemplo"),
        ("maven", "org.exemplo:"),
        ("maven", "org.exemplo:-pacote"),
        ("maven", "org.exemplo:pacote:1"),
        ("maven", "org/exemplo:pacote"),
        ("go", ""),
        ("go", "exemplo"),
        ("go", "exemplo/pacote"),
        ("go", "Exemplo.dev/pacote"),
        ("go", "exemplo.dev/"),
        ("go", "exemplo.dev//pacote"),
        ("go", "exemplo.dev/../pacote"),
        ("go", "exemplo.dev/-pacote"),
        ("go", "exemplo.-dev/pacote"),
        ("go", "exemplo.dev/pacote@v1"),
    ],
)
def test_recusa_o_nome_fora_da_forma(ecossistema: str, nome: str) -> None:
    assert comando_de_versao(_pacote(nome, _CORRIGIDA, ecossistema=ecossistema)) is None


@pytest.mark.parametrize("ecossistema", ["actions", "nuget", "rubygems", "", "PIP"])
def test_o_ecossistema_sem_comando(ecossistema: str) -> None:
    assert comando_de_versao(_pacote("exemplo", _CORRIGIDA, ecossistema=ecossistema)) is None


# ---------------------------------------------------------------------------
# Tecnologias, resumo, destaque e ecossistema
# ---------------------------------------------------------------------------


def test_os_nomes_das_tecnologias_na_ordem_do_modelo() -> None:
    uma = replace(_ITEM, tecnologias=(Tecnologia.PYTHON,))
    duas = replace(_ITEM, tecnologias=(Tecnologia.PYTHON, Tecnologia.JAVA))
    assert nomes_das_tecnologias(uma, _PT) == "Python e IA"
    assert nomes_das_tecnologias(duas, _PT) == "Python e IA, Java"
    assert nomes_das_tecnologias(duas, _EN) == "Python and AI, Java"


def test_o_resumo_so_vale_em_portugues() -> None:
    com = replace(_ITEM, resumo="Um resumo.", descricao="A description.")
    assert resumo_do_item(com, Idioma.PT) == ("Um resumo.", Idioma.PT)
    assert resumo_do_item(com, Idioma.EN) == ("A description.", Idioma.EN)
    sem = replace(com, resumo=None)
    assert resumo_do_item(sem, Idioma.PT) == ("A description.", Idioma.EN)
    assert resumo_do_item(sem, Idioma.EN) == ("A description.", Idioma.EN)


@pytest.mark.parametrize(
    ("acao", "destaque"),
    [
        (Acao.CONTER, True),
        (Acao.ATUALIZAR, True),
        (Acao.SEM_CORRECAO, False),
        (Acao.AVISO, False),
    ],
)
def test_so_a_acao_que_a_fonte_sustenta_tem_destaque(acao: Acao, destaque: bool) -> None:
    assert acao_em_destaque(_item(acao)) is destaque


def test_recusa_o_destaque_do_item_sem_acao() -> None:
    with pytest.raises(ValueError, match=r"^CVE-2026-10001: não tem ação$"):
        acao_em_destaque(_item(None))


@pytest.mark.parametrize(
    ("ecossistema", "nome"),
    [
        ("actions", "GitHub Actions"),
        ("composer", "Packagist"),
        ("erlang", "Hex"),
        ("go", "Go"),
        ("maven", "Maven"),
        ("npm", "npm"),
        ("nuget", "NuGet"),
        ("other", "Outro ecossistema"),
        ("pip", "PyPI"),
        ("pub", "pub.dev"),
        ("rubygems", "RubyGems"),
        ("rust", "crates.io"),
        ("swift", "Swift"),
        ("inventado", "Outro ecossistema"),
    ],
)
def test_o_nome_do_ecossistema(ecossistema: str, nome: str) -> None:
    pacote = _pacote("exemplo", _CORRIGIDA, ecossistema=ecossistema)
    assert nome_do_ecossistema(pacote, _PT) == nome


def test_o_ecossistema_desconhecido_em_ingles() -> None:
    assert nome_do_ecossistema(_pacote("a", ecossistema="other"), _EN) == "Other ecosystem"

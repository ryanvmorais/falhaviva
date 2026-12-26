"""
Testes dos arquivos que as páginas carregam: a leitura, as fontes e a folha de estilo.

A folha é lida como texto, com as variáveis de cor de cada tema. Isolamento: os arquivos versionados
e pastas temporárias; nada usa a rede.
"""

import hashlib
import re
from pathlib import Path
from xml.etree import ElementTree

import pytest

from falhaviva.erros import ErroDeColeta, Etapa
from falhaviva.paginas.estaticos import (
    ALTURA_DA_PREVIA,
    ARQUIVOS,
    IMAGENS_DA_PREVIA,
    LARGURA_DA_PREVIA,
    PASTA,
    carregar_estaticos,
)
from falhaviva.paginas.idiomas import Idioma
from falhaviva.tecnologias import Tecnologia

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_FONTES = PASTA / "fontes"

_HASHES = {
    "archivo.woff2": "6caa268ee4cafb23d73dbdbc350fd6935eee61b6d92310456e0c7e6851a5b283",
    "spline-sans-mono.woff2": "3e355132a84a52a1c8ec2a69c45830566d6d8a959a6d252cc5da0703409cc6ad",
}

# As cores do desenho, na ordem da tabela do design: papel, claro e escuro.
_CORES = [
    ("papel", "#E6ECE2", "#111815"),
    ("tinta", "#14201A", "#E7EEE4"),
    ("apoio", "#45544A", "#A7B5AA"),
    ("linha", "#B7C4B8", "#37453D"),
    ("sinal", "#A80F45", "#FF7A9F"),
    ("texto-do-sinal", "#FFFFFF", "#111815"),
    ("realce", "#D6DFD2", "#1E2924"),
    ("tambor", "#171C19", "#060907"),
    ("texto-do-tambor", "#EDF2EA", "#EDF2EA"),
    ("apoio-do-tambor", "#AAB8AD", "#A7B5AA"),
    ("linha-do-tambor", "#323C36", "#29332D"),
    ("traco", "#93A297", "#8A998E"),
    ("tremor", "#FF6E98", "#FF6E98"),
    # A única com transparência: escurece a página sob o menu aberto do celular.
    ("veu", "#14201A80", "#00000099"),
]

# Comentário da folha, que pode citar o que o resto dela não pode ter.
_COMENTARIO = re.compile(r"/\*.*?\*/", re.DOTALL)

_FOLHA = _COMENTARIO.sub("", (PASTA / "estilo.css").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _gravar_todos(pasta: Path) -> None:
    """
    Grava um conteúdo qualquer em cada arquivo.

    Args:
        pasta (Path): A pasta de destino.
    """
    for nome in ARQUIVOS:
        destino = pasta / nome
        destino.parent.mkdir(exist_ok=True)
        destino.write_bytes(f"conteúdo de {nome}".encode())


def _cores(escuro: bool) -> list[tuple[str, str]]:
    """
    Lê as cores de um tema.

    Args:
        escuro (bool): Se é o tema escuro.

    Returns:
        list[tuple[str, str]]: Cada papel e a cor dele, em hexadecimal, na ordem da folha.
    """
    blocos = re.findall(r":root \{(.*?)\}", _FOLHA, re.DOTALL)
    return re.findall(r"--([a-z-]+): (#[0-9A-F]{6}(?:[0-9A-F]{2})?);", blocos[1 if escuro else 0])


def _luminancia(cor: str) -> float:
    """
    Calcula a luminância relativa de uma cor, como a WCAG a define.

    Args:
        cor (str): A cor, em hexadecimal.

    Returns:
        float: De 0, o preto, a 1, o branco.
    """
    canais = [int(cor[posicao : posicao + 2], 16) / 255 for posicao in (1, 3, 5)]
    vermelho, verde, azul = (
        canal / 12.92 if canal <= 0.04045 else ((canal + 0.055) / 1.055) ** 2.4 for canal in canais
    )
    return 0.2126 * vermelho + 0.7152 * verde + 0.0722 * azul


def _contraste(uma: str, outra: str) -> float:
    """
    Calcula o contraste entre duas cores, como a WCAG o define.

    Args:
        uma (str): Uma cor.
        outra (str): A outra.

    Returns:
        float: De 1 a 21.
    """
    escura, clara = sorted((_luminancia(uma), _luminancia(outra)))
    return (clara + 0.05) / (escura + 0.05)


# ---------------------------------------------------------------------------
# Leitura
# ---------------------------------------------------------------------------


def test_le_os_arquivos_do_pacote() -> None:
    estaticos = carregar_estaticos()
    assert tuple(estaticos.arquivos) == ARQUIVOS
    assert estaticos.arquivos["estilo.css"] == (PASTA / "estilo.css").read_bytes()


def test_a_pasta_so_tem_o_que_vai_ao_ar_e_o_leiame() -> None:
    na_pasta = {c.relative_to(PASTA).as_posix() for c in PASTA.rglob("*") if c.is_file()}
    assert na_pasta == {*ARQUIVOS, "fontes/LEIAME.md"}


def test_o_caminho_traz_a_impressao() -> None:
    estaticos = carregar_estaticos()
    assert re.fullmatch(r"[0-9a-f]{16}", estaticos.impressao)
    assert estaticos.caminho("estilo.css") == f"/estaticos/{estaticos.impressao}/estilo.css"


def test_recusa_o_caminho_de_um_arquivo_que_nao_vai_ao_ar() -> None:
    with pytest.raises(KeyError, match=r"^'fontes/LEIAME\.md'$"):
        carregar_estaticos().caminho("fontes/LEIAME.md")


def test_a_imagem_da_previa_de_cada_idioma_tem_as_medidas_declaradas() -> None:
    imagens = {idioma: (PASTA / IMAGENS_DA_PREVIA[idioma]).read_bytes() for idioma in Idioma}
    for imagem in imagens.values():
        assert imagem.startswith(b"\x89PNG\r\n\x1a\n")
        # Num PNG, a largura e a altura são os dois inteiros a partir do byte 16.
        medidas = tuple(int.from_bytes(imagem[i : i + 4]) for i in (16, 20))
        assert medidas == (LARGURA_DA_PREVIA, ALTURA_DA_PREVIA)
    # A imagem tem texto: a de um idioma não serve ao outro.
    assert imagens[Idioma.PT] != imagens[Idioma.EN]


@pytest.mark.parametrize("nome", ARQUIVOS)
def test_a_impressao_muda_com_qualquer_arquivo(tmp_path: Path, nome: str) -> None:
    _gravar_todos(tmp_path)
    antes = carregar_estaticos(tmp_path).impressao
    # Controle: os mesmos bytes dão a mesma impressão.
    assert carregar_estaticos(tmp_path).impressao == antes
    (tmp_path / nome).write_bytes(b"outro")
    assert carregar_estaticos(tmp_path).impressao != antes


def test_a_impressao_muda_quando_dois_arquivos_trocam_de_conteudo(tmp_path: Path) -> None:
    _gravar_todos(tmp_path)
    antes = carregar_estaticos(tmp_path).impressao
    um, outro = tmp_path / ARQUIVOS[0], tmp_path / ARQUIVOS[1]
    de_um, do_outro = um.read_bytes(), outro.read_bytes()
    um.write_bytes(do_outro)
    outro.write_bytes(de_um)
    assert carregar_estaticos(tmp_path).impressao != antes


def test_a_impressao_muda_quando_um_arquivo_cede_o_fim_ao_seguinte(tmp_path: Path) -> None:
    _gravar_todos(tmp_path)
    um, seguinte = (tmp_path / nome for nome in sorted(ARQUIVOS)[:2])
    um.write_bytes(b"ab")
    seguinte.write_bytes(b"c")
    antes = carregar_estaticos(tmp_path).impressao
    um.write_bytes(b"a")
    seguinte.write_bytes(b"bc")
    assert carregar_estaticos(tmp_path).impressao != antes


@pytest.mark.parametrize("nome", ARQUIVOS)
def test_recusa_a_pasta_sem_um_arquivo(tmp_path: Path, nome: str) -> None:
    _gravar_todos(tmp_path)
    (tmp_path / nome).unlink()
    with pytest.raises(ErroDeColeta) as erro:
        carregar_estaticos(tmp_path)
    assert erro.value.etapa is Etapa.ESTATICOS
    assert str(erro.value) == f"arquivos das páginas: {nome}: não pode ser lido"
    # Sem encadear: a exceção original traria o caminho da máquina.
    assert erro.value.__cause__ is None
    assert erro.value.__suppress_context__


# ---------------------------------------------------------------------------
# Fontes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("nome", _HASHES)
def test_a_fonte_tem_o_hash_registrado(nome: str) -> None:
    conteudo = (_FONTES / nome).read_bytes()
    assert hashlib.sha256(conteudo).hexdigest() == _HASHES[nome]
    leiame = (_FONTES / "LEIAME.md").read_text(encoding="utf-8")
    assert re.search(rf"^\| `{re.escape(nome)}` +\| `{_HASHES[nome]}` \|$", leiame, re.MULTILINE)


def test_toda_fonte_que_vai_ao_ar_tem_hash() -> None:
    assert {n for n in ARQUIVOS if n.endswith(".woff2")} == {f"fontes/{n}" for n in _HASHES}


def test_a_licenca_das_fontes_vai_ao_ar() -> None:
    licenca = carregar_estaticos().arquivos["fontes/OFL.txt"].decode()
    assert licenca.startswith("Copyright 2020 The Archivo Project Authors ")
    assert "\nCopyright 2022 The Spline Sans Mono Project Authors " in licenca
    assert "\nSIL OPEN FONT LICENSE Version 1.1 - 26 February 2007\n" in licenca


def test_o_git_nao_muda_os_bytes_das_fontes() -> None:
    atributos = (Path(__file__).parents[1] / ".gitattributes").read_text(encoding="utf-8")
    assert "*.woff2 binary" in atributos.splitlines()


# ---------------------------------------------------------------------------
# Cores
# ---------------------------------------------------------------------------


def test_as_cores_de_cada_tema_sao_as_do_desenho() -> None:
    assert _cores(escuro=False) == [(papel, claro) for papel, claro, _ in _CORES]
    assert _cores(escuro=True) == [(papel, escuro) for papel, _, escuro in _CORES]


@pytest.mark.parametrize("escuro", [False, True])
@pytest.mark.parametrize(
    ("frente", "fundo", "minimo"),
    [
        # Texto.
        ("tinta", "papel", 4.5),
        ("apoio", "papel", 4.5),
        ("sinal", "papel", 4.5),
        ("texto-do-sinal", "sinal", 4.5),
        ("tinta", "realce", 4.5),
        ("texto-do-tambor", "tambor", 4.5),
        ("apoio-do-tambor", "tambor", 4.5),
        # Desenho que diz algo: o traço do registro e o tremor, também sobre a faixa da semana.
        ("traco", "tambor", 3),
        ("traco", "linha-do-tambor", 3),
        ("tremor", "tambor", 3),
        ("tremor", "linha-do-tambor", 3),
    ],
)
def test_o_contraste_das_cores(escuro: bool, frente: str, fundo: str, minimo: float) -> None:
    cores = dict(_cores(escuro))
    assert _contraste(cores[frente], cores[fundo]) >= minimo


def test_o_calculo_do_contraste() -> None:
    """Guarda da guarda: os extremos, e os dois cinzas em volta do mínimo."""
    assert _contraste("#000000", "#FFFFFF") == pytest.approx(21)
    assert _contraste("#FFFFFF", "#FFFFFF") == 1
    assert _contraste("#777777", "#FFFFFF") < 4.5 <= _contraste("#767676", "#FFFFFF")


def test_nenhuma_cor_fora_das_variaveis() -> None:
    cores = re.findall(r"#[0-9A-Fa-f]{3,8}\b|\b(?:rgb|hsl|oklch)a?\(", _FOLHA)
    # Controle: as dos dois temas, e só elas.
    assert len(cores) == 2 * len(_CORES)


# ---------------------------------------------------------------------------
# Ícone
# ---------------------------------------------------------------------------


def test_o_icone_usa_as_cores_do_desenho_e_nada_de_fora() -> None:
    icone = (PASTA / "icone.svg").read_text(encoding="utf-8")
    # A árvore inteira: um script, um estilo ou um recurso de fora mudaria a lista.
    # O arquivo é do projeto, e não de uma fonte.
    arvore = ElementTree.fromstring(icone)  # noqa: S314
    marcas = [no.tag.removeprefix("{http://www.w3.org/2000/svg}") for no in arvore.iter()]
    assert marcas == ["svg", "title", "rect", "path"]
    cores = dict(_cores(escuro=False))
    assert re.findall(r"#[0-9A-F]{6}", icone) == [cores["tambor"], cores["tremor"]]
    assert "href" not in icone


# ---------------------------------------------------------------------------
# Tamanhos, recursos e ajustes
# ---------------------------------------------------------------------------


def test_nenhum_tamanho_de_letra_fora_da_escala() -> None:
    tamanhos = re.findall(r"font-size: ([^;]+);", _FOLHA)
    assert tamanhos
    assert [t for t in tamanhos if not re.fullmatch(r"var\(--letra-[a-z]+\)", t)] == []


def test_a_escala_dos_tamanhos() -> None:
    blocos = re.findall(r":root \{(.*?)\}", _FOLHA, re.DOTALL)
    # O primeiro vale em qualquer largura; o do tema escuro não tem tamanho; o do celular troca.
    assert [re.findall(r"--letra-([a-z]+): (\d+)px;", bloco) for bloco in blocos] == [
        [
            ("titulo", "46"),
            ("destaque", "30"),
            ("bloco", "22"),
            ("cve", "22"),
            ("abertura", "18"),
            ("nome", "18"),
            ("corpo", "16"),
            ("apoio", "14"),
            ("marca", "20"),
        ],
        [],
        [("titulo", "30"), ("destaque", "24"), ("bloco", "20"), ("cve", "18"), ("abertura", "16")],
    ]


def test_toda_variavel_usada_existe() -> None:
    usadas = set(re.findall(r"var\(--([a-z-]+)\)", _FOLHA))
    declaradas = set(re.findall(r"--([a-z-]+):", _FOLHA))
    assert "papel" in usadas
    assert usadas <= declaradas


def test_a_folha_so_carrega_o_que_vai_ao_ar() -> None:
    recursos = re.findall(r"url\(([^)]*)\)", _FOLHA)
    assert recursos == ['"fontes/archivo.woff2"', '"fontes/spline-sans-mono.woff2"']
    assert {recurso.strip('"') for recurso in recursos} <= set(ARQUIVOS)
    assert "@import" not in _FOLHA
    assert "//" not in _FOLHA


def test_a_fonte_que_chega_tarde_nao_desloca_a_pagina() -> None:
    assert _FOLHA.count("@font-face") == 2
    assert re.findall(r"font-display: ([a-z]+);", _FOLHA) == ["optional", "optional"]


@pytest.mark.parametrize(
    "consulta",
    [
        "(prefers-color-scheme: dark)",
        "(prefers-reduced-motion: reduce)",
        "(forced-colors: active)",
    ],
)
def test_a_folha_atende_cada_preferencia(consulta: str) -> None:
    assert f"@media {consulta} {{" in _FOLHA


def test_o_leiaute_de_celular_tem_uma_largura_so() -> None:
    assert re.findall(r"\(width < (\d+)px\)", _FOLHA) == ["760", "760", "760"]


def test_na_largura_do_meio_os_grupos_do_rodape_descem_para_baixo_da_ficha() -> None:
    """
    Entre 760 e 1199 px, os grupos ao lado espremem a ficha, e o rótulo dela quebra.

    A faixa vem depois das regras do desktop, na mesma camada: antes delas, perderia para elas.
    """
    faixa = "@media (760px <= width < 1200px) {"
    inicio = _FOLHA.find(faixa)
    assert inicio > _FOLHA.find("\n  .grupos {") > _FOLHA.find("\n  .rodape-topo {") > 0
    regras = _FOLHA[inicio : _FOLHA.index("\n  }\n", inicio)]
    assert re.search(r"\.rodape-topo \{\s*grid-template-columns: minmax\(0, 1fr\);\s*\}", regras)
    assert re.search(r"\.grupos \{\s*margin-top: 0;\s*\}", regras)


def test_o_foco_e_visivel() -> None:
    assert re.search(r":focus-visible \{\s*outline: 3px solid currentColor;", _FOLHA)
    assert not re.search(r"outline: (?:none|0)", _FOLHA)


def test_o_cabecalho_e_o_rodape_fecham_o_conteudo_com_a_mesma_linha() -> None:
    """A linha embaixo do cabeçalho e a de cima do rodapé têm a mesma espessura e a mesma cor."""
    cabecalho = re.search(r"\n  \.cabecalho \{[^}]*?border-bottom: ([^;]+);", _FOLHA)
    rodape = re.search(r"\n  \.rodape \{[^}]*?border-top: ([^;]+);", _FOLHA)
    assert cabecalho and rodape
    assert rodape[1] == cabecalho[1]


def test_o_banner_aberto_nao_encobre_o_foco() -> None:
    """
    O cartão fixo cobre o pé da janela, e o Tab só rola até o elemento entrar nela.

    As alturas em que isto basta foram medidas no navegador; aqui fica o que não pode sumir.
    """
    aberto = r"html:has\(\.banner:not\(\[hidden\]\)\)"
    medida = r"var\(--recuo-do-banner, (\d+)px\)"
    rolagem = re.search(
        aberto + r" \{\s*scroll-padding-bottom: min\(" + medida + r", 60vh \+ (\d+)px\);", _FOLHA
    )
    # O espaço do rodapé é trocado pelo recuo, e não somado a ele: sobraria um vazio.
    fim = re.search(aberto + r" \.rodape \{\s*padding-bottom: " + medida + ";", _FOLHA)
    assert rolagem and fim
    # O fim da página precisa do mesmo espaço: ali já não há o que rolar.
    assert rolagem[1] == fim[1]
    # A tela baixa, em que o cartão inteiro não caberia, é a que o limita à mesma fração.
    baixa = re.search(
        r"@media \(height < \d+px\) \{\s*\.banner \{\s*max-height: 60vh;\s*overflow-y: auto;",
        _FOLHA,
    )
    assert baixa
    # A folga cobre a distância do cartão até o pé da janela.
    regra = re.search(r"\n  \.banner \{(.*?)\}", _FOLHA, re.DOTALL)
    assert regra
    distancia = re.search(r"bottom: (\d+)px;", regra[1])
    assert distancia
    assert int(rolagem[2]) > int(distancia[1])


def test_o_recuo_do_banner_e_a_altura_medida_dele() -> None:
    """
    O cartão muda de altura com o idioma, a largura e o zoom: o recuo é medido, não fixo.

    O ``medicao.js`` grava a medida em ``--recuo-do-banner``, que a folha lê; o navegador conferiu a
    folga entre a última linha do rodapé e o cartão. Aqui fica a ligação entre os dois.
    """
    script = (PASTA / "medicao.js").read_text(encoding="utf-8")
    assert "new ResizeObserver(() => medirRecuo(banner)).observe(banner);" in script
    corpo = re.search(r"const medirRecuo = \(banner\) => \{(.*?)\n\};", script, re.DOTALL)
    assert corpo
    # O offsetHeight ignora transformação; escondido, o cartão mede 0 e a medida anterior fica.
    assert "banner.offsetHeight === 0" in corpo[1]
    assert "banner.offsetHeight + distancia + FOLGA_DO_RECUO" in corpo[1]
    assert '"--recuo-do-banner"' in corpo[1]
    assert "var(--recuo-do-banner," in _FOLHA


def test_sem_script_o_que_depende_dele_some_e_com_ele_o_que_o_substitui() -> None:
    assert re.search(
        r"html:not\(\.com-script\) \.so-com-script,\s*"
        r"html\.com-script \.so-sem-script \{\s*display: none !important;",
        _FOLHA,
    )


def test_o_aviso_de_dado_parado_so_aparece_com_a_classe_do_preparo() -> None:
    """Escondido com ``display``, também do leitor de tela; sem script, a classe não existe."""
    assert re.search(r"\n  \.dado-parado \{\s*display: none;", _FOLHA)
    assert re.search(r"\n  html\.parado \.dado-parado \{\s*display: block;\s*\}", _FOLHA)
    assert re.findall(r"\.dado-parado \{\s*display: (\w+);", _FOLHA) == ["none", "block"]


def test_o_texto_so_para_leitor_de_tela_nao_e_tirado_dele() -> None:
    regra = re.search(r"\.so-para-leitor \{(.*?)\}", _FOLHA, re.DOTALL)
    assert regra
    assert "clip-path: inset(50%);" in regra[1]
    assert "display" not in regra[1]
    assert "visibility" not in regra[1]


def test_o_controle_de_uma_linha_cobre_a_linha_inteira() -> None:
    assert re.search(r"\.linha \{[^}]*position: relative;", _FOLHA)
    assert re.search(r"\.linha button \{\s*position: absolute;\s*inset: 0;", _FOLHA)


def test_a_linha_marcada_muda_mais_que_a_cor() -> None:
    """O sinal na caixa e o peso do nome dizem o mesmo que a cor (RNF-04)."""
    marcada = r'\.linha:has\(> \[aria-pressed="true"\]\)'
    assert re.search(r"\.linha \.caixa svg \{\s*display: none;", _FOLHA)
    assert re.search(rf"{marcada} \.caixa svg \{{\s*display: block;\s*\}}", _FOLHA)
    assert re.search(rf"{marcada} \.nome \{{\s*font-weight: 700;\s*\}}", _FOLHA)
    assert re.search(rf"{marcada} \{{\s*color: var\(--texto-do-tambor\);\s*\}}", _FOLHA)
    fundo = r"border-color: var\(--tremor\);\s*background: var\(--tremor\);"
    assert re.search(rf"{marcada} \.caixa \{{\s*{fundo}\s*\}}", _FOLHA)
    traco = r"stroke: var\(--tremor\);\s*stroke-width: 2\.25px;"
    assert re.search(rf"{marcada} \.traco \{{\s*{traco}\s*\}}", _FOLHA)
    # No alto contraste, o fundo da caixa é trocado, e a cor do sinal dela não seria vista.
    _, ajustes = _FOLHA.split("@media (forced-colors: active) {")
    assert re.search(r"\.linha \.caixa svg,[^{}]*\{\s*stroke: CanvasText;\s*\}", ajustes)


def test_a_coluna_do_nome_em_cada_largura_e_idioma() -> None:
    """O inglês só muda no celular, depois da medida que ele troca."""
    assert re.findall(r"--coluna-do-nome: (\d+)px;", _FOLHA) == ["184", "132", "144"]
    assert re.search(r"@media \(width < 760px\) \{\s*:root \{[^}]*\}\s*:root:lang\(en\) \{", _FOLHA)


def test_o_que_some_numa_largura_aparece_na_outra() -> None:
    geral, *celulares = re.split(r"@media \(width < 760px\) \{", _FOLHA)
    de_paginas = celulares[-1]
    assert re.search(r"\.so-no-celular \{\s*display: none;", "".join([geral, *celulares[:-1]]))
    assert re.search(r"\.so-no-celular \{\s*display: revert;", de_paginas)
    assert re.search(r"\.so-no-largo \{\s*display: none;", de_paginas)
    # A regra do celular não é escondida pela do largo, que vem antes.
    assert _FOLHA.count(".so-no-largo {") == 1


def test_cada_largura_mostra_um_menu_so() -> None:
    antes, depois_das_cores, moldura, _ = re.split(r"@media \(width < 760px\) \{", _FOLHA)
    geral = antes + depois_das_cores
    assert re.search(r"\n  \.menu-celular \{\s*display: none;\s*\}", geral)
    assert re.search(r"\.menu-celular \{\s*display: block;\s*\}", moldura)
    assert re.search(r"\.cabecalho \.menu \{\s*display: none;\s*\}", moldura)
    # Controle: fora do celular, nada esconde o menu em linha.
    assert not re.search(r"\.menu \{\s*display: none;", geral)


def test_o_icone_do_menu_nao_mexe_no_traco_do_registro() -> None:
    """A classe ``traco`` nomeia também o traço do registro: cada regra fica presa ao dono."""
    seletores = [s.strip() for s in re.findall(r"([^{};]*\.traco\b[^{};]*)\{", _FOLHA)]
    # Nenhuma regra começa pelo traço: cada uma tem em volta o ícone ou o registro.
    assert [s for s in seletores if re.match(r"\.traco", s)] == []
    das_partes = [s for s in seletores if re.search(r"\.traco-(?:cima|meio|baixo)", s)]
    assert len(das_partes) == 5
    assert [s for s in das_partes if ".menu-botao .traco-" not in s] == []
    # Controle: o padrão acha as regras dos dois.
    assert any(".menu-botao .traco" in s for s in seletores)
    assert any(".registro .traco" in s for s in seletores)


def test_no_alto_contraste_o_veu_some() -> None:
    [ajustes] = re.findall(r"@media \(forced-colors: active\) \{(.*?)\n  \}\n", _FOLHA, re.DOTALL)
    assert re.search(r"details\[open\] > \.menu-botao::before \{\s*display: none;\s*\}", ajustes)
    # Controle: fora dele, o véu tem a cor dele.
    assert re.search(r"::before \{[^}]*background: var\(--veu\);", _FOLHA)


def test_o_marcador_de_um_bloco_nao_aparece_ao_lado_da_seta() -> None:
    assert re.search(r"\.dobra > summary \{[^}]*list-style: none;", _FOLHA)
    assert re.search(r"\.dobra > summary::-webkit-details-marker \{\s*display: none;\s*\}", _FOLHA)


# ---------------------------------------------------------------------------
# Escolha
# ---------------------------------------------------------------------------


def test_a_faixa_da_lista_so_aparece_com_escolha() -> None:
    """Sem script não há escolha, e a faixa tem o único botão da lista."""
    paginas, escolha = _FOLHA.split("@layer escolha {")
    assert re.search(r"\.faixa \{\s*display: none;", paginas)
    assert re.search(r"html\[data-escolha\] \.faixa \{\s*display: flex;\s*\}", escolha)
    assert re.findall(r"\.faixa \{\s*display: (\w+);", _FOLHA) == ["none", "flex"]


def test_a_escolha_tem_uma_regra_por_tecnologia() -> None:
    regras = re.findall(
        r'^ *html\[data-escolha~="([a-z]+)"\] \[data-tec~="([a-z]+)"\]', _FOLHA, re.MULTILINE
    )
    assert regras == [(tecnologia, tecnologia) for tecnologia in Tecnologia]


def test_a_escolha_esconde_o_resto_e_devolve_o_marcado() -> None:
    assert re.search(r"html\[data-escolha\] \[data-tec\] \{\s*display: none;\s*\}", _FOLHA)
    assert re.search(r'\[data-tec~="outras"\] \{\s*display: revert-layer;\s*\}', _FOLHA)


def test_a_camada_da_escolha_vem_depois_das_que_ela_esconde() -> None:
    """Numa camada anterior, o ``revert-layer`` não devolveria o ``display`` do que foi marcado."""
    camadas = re.search(r"@layer ([a-z, ]+);", _FOLHA)
    assert camadas
    ordem = ["base", "moldura", "paginas", "escolha", "ajustes"]
    assert camadas[1].split(", ") == ordem
    assert re.findall(r"@layer ([a-z]+) \{", _FOLHA) == ordem

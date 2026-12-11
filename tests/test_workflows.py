"""
Testes do que os workflows prometem e que o zizmor não confere.

O uv do CI é uma versão que a Action fixada por SHA já conhece, com checksum, e não a mais nova do
dia; a revisão de dependências barra a vulnerabilidade em qualquer escopo do grafo; a auditoria do
lock passa pelo filtro que só reprova em severidade alta, crítica ou desconhecida; um run só é
cancelado por outro do mesmo pull request, para nenhum commit da ``main`` ficar sem conferência;
e os testes dos scripts rodam no CI e no hook, com algum arquivo a rodar.

Da publicação: só dispara pelos três gatilhos e só na ``main`` da origem, depois do mesmo portão do
CI; a credencial só existe nos dois passos que enviam, o do site e o do disparo de reserva; nenhum
valor é interpolado num comando; e o que envia e o que mede têm versão fixa, o mesmo domínio do site
e os mesmos limites.
Isolamento: os workflows e a configuração são lidos como texto (sem biblioteca de YAML); nada é
executado nem fala com a rede.
"""

import json
import re
import shlex
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

from falhaviva.identificador import eh_identificador_de_medicao
from falhaviva.paginas.enderecos import SITE, Pagina, caminho, caminho_da_falha
from falhaviva.paginas.idiomas import Idioma

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# A raiz do repositório, um nível acima da pasta de testes, e a pasta dos workflows.
_RAIZ = Path(__file__).resolve().parents[1]
_WORKFLOWS = _RAIZ / ".github" / "workflows"

# Os arquivos que o `node --test` roda.
_TESTES_DOS_SCRIPTS = "tests/js/*.test.js"

# Os workflows que rodam em pull request e também na `main`, onde nenhum run pode ser cancelado.
# Um outro com os mesmos gatilhos entra na conferência sozinho.
_EM_PR_E_NA_MAIN = {"ci.yml", "codeql.yml"}

# A concorrência deles: um grupo por pull request e, fora de pull request, um por run.
_CONCORRENCIA = [
    "group: ${{ github.workflow }}-"
    "${{ github.event_name == 'pull_request' && github.ref || github.run_id }}",
    "cancel-in-progress: ${{ github.event_name == 'pull_request' }}",
]

# O workflow que publica, a pasta da ferramenta que envia e a das medições.
_PUBLICAR = _WORKFLOWS / "publicar.yml"
_HOSPEDAGEM = _RAIZ / "hospedagem"
_MEDICOES = _RAIZ / ".github" / "lighthouse"
_MODOS = ("celular", "computador")

# A falha medida, que tem resumo e, por isso, página.
_CVE_MEDIDA = "CVE-2025-55182"

# O que vai ao ar: um push que muda algo daqui publica.
_VAI_AO_AR = ["falhaviva/**", "hospedagem/**", ".python-version", ".github/workflows/publicar.yml"]

# Só na `main` da origem, e só o que ainda é a ponta dela.
_NA_ORIGEM = "github.repository == 'ryanvmorais/falhaviva' && github.ref == 'refs/heads/main'"
_NA_PONTA = "if: steps.ponta.outputs.atual == 'true'"

# Os passos da publicação, na ordem. Os de depois da ponta só rodam nela.
_ATE_A_PONTA = [
    "Confere o identificador da medição",
    "Baixa o código",
    "Instala o uv",
    "Instala o Python",
    "Coleta",
    "Gera o site",
    "Compara com o que está no ar",
    "Confere a ponta da main",
]
_DEPOIS_DA_PONTA = [
    "Instala o Node",
    "Instala o wrangler",
    "Envia o site",
    "Confere o que está no ar",
    "Envia o disparo de reserva",
]

# A espera por uma versão nova, em dias, a mesma em todo lugar.
_ESPERA = "7"


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _linhas(workflow: Path) -> list[str]:
    """
    Lê as linhas de um workflow, sem os comentários e as vazias.

    Args:
        workflow (Path): O arquivo.

    Returns:
        list[str]: As linhas, com o recuo.
    """
    texto = workflow.read_text(encoding="utf-8")
    return [x for x in texto.splitlines() if x.strip() and not x.lstrip().startswith("#")]


def _passos_que_usam(workflow: Path, action: str) -> list[list[str]]:
    """
    Separa os passos de um workflow que usam uma Action.

    Args:
        workflow (Path): O arquivo.
        action (str): A Action, como ``dono/nome``.

    Returns:
        list[list[str]]: As linhas de cada passo que a usa, sem o recuo.
    """
    passos: list[list[str]] = [[]]
    for linha in _linhas(workflow):
        # Um passo abre por `- ` no recuo da lista de passos, e um recuo menor o encerra.
        if linha.startswith("      - ") or not linha.startswith("       "):
            passos.append([])
        passos[-1].append(linha.strip())
    return [passo for passo in passos if any(f"uses: {action}@" in linha for linha in passo)]


def _gatilhos(workflow: Path) -> set[str]:
    """
    Lista os eventos que disparam um workflow.

    Args:
        workflow (Path): O arquivo.

    Returns:
        set[str]: Os nomes das chaves de dois espaços abaixo de ``on:``.
    """
    linhas = _linhas(workflow)
    gatilhos = set()
    for linha in linhas[linhas.index("on:") + 1 :]:
        if not linha.startswith(" "):
            break
        achado = re.match(r"  (\w+):", linha)
        if achado:
            gatilhos.add(achado[1])
    return gatilhos


def _jobs(workflow: Path) -> dict[str, list[str]]:
    """
    Separa os jobs de um workflow.

    Args:
        workflow (Path): O arquivo.

    Returns:
        dict[str, list[str]]: As linhas de cada job, com o recuo, pelo nome da chave.
    """
    linhas = _linhas(workflow)
    jobs: dict[str, list[str]] = {}
    nome = ""
    for linha in linhas[linhas.index("jobs:") + 1 :]:
        achado = re.fullmatch(r"  ([\w-]+):", linha)
        if achado:
            nome = achado[1]
            jobs[nome] = []
        else:
            jobs[nome].append(linha)
    return jobs


def _passos(job: list[str]) -> list[list[str]]:
    """
    Separa os passos de um job.

    Args:
        job (list[str]): As linhas do job, com o recuo.

    Returns:
        list[list[str]]: As linhas de cada passo, sem o recuo e sem o traço que o abre.
    """
    passos: list[list[str]] = []
    for linha in job[job.index("    steps:") + 1 :]:
        if linha.startswith("      - "):
            passos.append([])
            linha = linha.replace("- ", "  ", 1)
        passos[-1].append(linha.strip())
    return passos


def _passos_da_publicacao() -> dict[str, list[str]]:
    """
    Separa os passos do job que publica, pelo nome.

    Returns:
        dict[str, list[str]]: As linhas de cada passo, sem o recuo, na ordem do workflow.
    """
    passos = _passos(_jobs(_PUBLICAR)["publicar"])
    nomeados = {passo[0].removeprefix("name: "): passo for passo in passos}
    assert len(nomeados) == len(passos)
    return nomeados


def _comandos(workflow: Path) -> list[str]:
    """
    Lista os comandos de um workflow, o bloco inteiro de um ``run:`` de várias linhas num só.

    Args:
        workflow (Path): O arquivo.

    Returns:
        list[str]: O texto de cada ``run:``.
    """
    comandos: list[str] = []
    recuo_do_bloco: int | None = None
    for linha in _linhas(workflow):
        recuo = len(linha) - len(linha.lstrip())
        if recuo_do_bloco is not None and recuo > recuo_do_bloco:
            comandos[-1] += f"{linha.strip()}\n"
            continue
        recuo_do_bloco = None
        achado = re.match(r" +(?:- )?run: (.*)", linha)
        if achado:
            comandos.append("")
            if achado[1][:1] in {"|", ">"}:
                recuo_do_bloco = linha.index("run:")
            else:
                comandos[-1] = achado[1]
    return comandos


def _bloco(linhas: list[str], chave: str) -> list[str]:
    """
    Lê o que está dentro de uma chave.

    Args:
        linhas (list[str]): As linhas, com o recuo.
        chave (str): A linha da chave, com o recuo.

    Returns:
        list[str]: As linhas de dentro, sem o recuo.
    """
    recuo = len(chave) - len(chave.lstrip())
    dentro = []
    for linha in linhas[linhas.index(chave) + 1 :]:
        if len(linha) - len(linha.lstrip()) <= recuo:
            break
        dentro.append(linha.strip())
    return dentro


def _json(arquivo: Path) -> Any:
    """
    Lê um arquivo JSON.

    Args:
        arquivo (Path): O arquivo.

    Returns:
        Any: O valor.
    """
    return json.loads(arquivo.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Testes
# ---------------------------------------------------------------------------


def test_todo_setup_uv_instala_uma_versao_que_a_action_conhece() -> None:
    arquivos = sorted(_WORKFLOWS.glob("*.yml"))
    usos = {arquivo.name: _passos_que_usam(arquivo, "astral-sh/setup-uv") for arquivo in arquivos}

    # Controle positivo: os usos foram achados, e nenhum se perdeu na separação em passos.
    citacoes = sum(
        "uses: astral-sh/setup-uv@" in linha for arquivo in arquivos for linha in _linhas(arquivo)
    )
    assert citacoes >= 4
    assert sum(len(passos) for passos in usos.values()) == citacoes

    sem_versao = [
        nome
        for nome, passos in usos.items()
        for passo in passos
        if "version: latest-known" not in passo
    ]
    assert sem_versao == []


def test_a_revisao_de_dependencias_barra_em_todos_os_escopos() -> None:
    passos = _passos_que_usam(
        _WORKFLOWS / "dependency-review.yml", "actions/dependency-review-action"
    )

    assert len(passos) == 1
    assert "fail-on-severity: high" in passos[0]
    assert "fail-on-scopes: runtime, development, unknown" in passos[0]


def test_a_auditoria_do_lock_passa_pelo_filtro_de_severidade() -> None:
    for nome in ("ci.yml", "pip-audit.yml"):
        # O comando longo vem quebrado com `\` no fim da linha; junta antes de procurar.
        texto = re.sub(r" \\\n\s+", " ", (_WORKFLOWS / nome).read_text(encoding="utf-8"))
        auditorias = [linha for linha in texto.splitlines() if "pip-audit --requirement" in linha]

        # O pip-audit grava o JSON e o filtro decide; sem o filtro, qualquer aviso reprovaria.
        assert len(auditorias) == 1, nome
        assert "--format json --output auditoria.json" in auditorias[0], nome
        assert "run: uv run --no-project scripts/auditoria_severidade.py auditoria.json" in texto, (
            nome
        )


def test_so_um_push_no_mesmo_pull_request_cancela_um_run() -> None:
    concorrencia = {}
    for arquivo in _WORKFLOWS.glob("*.yml"):
        if {"push", "pull_request"} <= _gatilhos(arquivo):
            linhas = _linhas(arquivo)
            inicio = linhas.index("concurrency:")
            concorrencia[arquivo.name] = [x.strip() for x in linhas[inicio + 1 : inicio + 3]]

    # Controle positivo: os gatilhos foram lidos, e os workflows esperados estão na conferência.
    assert concorrencia.keys() >= _EM_PR_E_NA_MAIN
    assert {nome: c for nome, c in concorrencia.items() if c != _CONCORRENCIA} == {}


def test_os_testes_dos_scripts_rodam_no_ci_e_no_hook() -> None:
    """Sem nenhum arquivo para o padrão, o ``node --test`` termina com sucesso."""
    padrao = re.escape(_TESTES_DOS_SCRIPTS)
    linhas = _linhas(_WORKFLOWS / "ci.yml")
    assert [x for x in linhas if "node --test" in x and "run:" in x] == [
        f'        run: node --test "{_TESTES_DOS_SCRIPTS}"'
    ]
    # No job do check obrigatório, com o Node instalado antes.
    qualidade = linhas[linhas.index("  qualidade:") : linhas.index("  seguranca:")]
    assert "    name: Qualidade" in qualidade
    instala = next(n for n, x in enumerate(qualidade) if "uses: actions/setup-node@" in x)
    assert instala < qualidade.index(f'        run: node --test "{_TESTES_DOS_SCRIPTS}"')
    hook = (_RAIZ / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    assert re.search(
        rf'^  passo "node --test" node --test --test-reporter=dot "{padrao}"$', hook, re.MULTILINE
    )

    # Todo arquivo da pasta é um teste que o padrão alcança: um com outro nome nunca rodaria.
    achados = sorted(_RAIZ.glob(_TESTES_DOS_SCRIPTS))
    assert [x.name for x in achados] == [
        "consentimento.test.js",
        "escolha.test.js",
        "menu.test.js",
        "reserva.test.js",
    ]
    assert sorted((_RAIZ / "tests" / "js").rglob("*.*")) == achados


def test_o_codeql_le_as_tres_linguagens() -> None:
    linhas = _linhas(_WORKFLOWS / "codeql.yml")
    assert "        language: [actions, python, javascript-typescript]" in linhas


# ---------------------------------------------------------------------------
# Publicação: quando e onde roda
# ---------------------------------------------------------------------------


def test_a_publicacao_so_tem_os_tres_gatilhos() -> None:
    linhas = _linhas(_PUBLICAR)
    assert _gatilhos(_PUBLICAR) == {"schedule", "push", "workflow_dispatch"}
    assert _bloco(linhas, "  schedule:") == ['- cron: "17 8,20 * * *"']
    assert "branches: [main]" in _bloco(linhas, "  push:")
    entrada = _bloco(linhas, "  workflow_dispatch:")
    assert entrada[:2] == ["inputs:", "sem-comparacao:"]
    assert entrada[3:] == ["type: boolean", "default: false"]


def test_um_push_publica_o_mesmo_que_a_ponta_confere() -> None:
    caminhos = [x.removeprefix("- ") for x in _bloco(_linhas(_PUBLICAR), "    paths:")]
    assert [shlex.split(x) for x in caminhos] == [[x] for x in _VAI_AO_AR]

    # O comando é uma linha só para o shell: as barras do fim a continuam.
    passo = "\n".join(_passos_da_publicacao()["Confere a ponta da main"]).replace("\\\n", "")
    achado = re.search(r"^git --glob-pathspecs diff --quiet HEAD FETCH_HEAD -- (.+)$", passo, re.M)
    assert achado
    assert shlex.split(achado[1]) == [*_VAI_AO_AR, "||", "codigo=$?"]
    assert "git fetch --no-tags --depth=1 origin refs/heads/main" in passo

    # Um caminho com erro de digitação nunca publicaria nada.
    assert [x for x in _VAI_AO_AR if not any(_RAIZ.glob(x))] == []


def test_a_ponta_que_mudou_pula_o_envio_e_a_que_nao_foi_lida_reprova() -> None:
    passo = _passos_da_publicacao()["Confere a ponta da main"]
    assert "id: ponta" in passo
    caso = passo[passo.index('case "$codigo" in') :]
    assert caso[1:4] == ["0)", 'echo "atual=true" >> "$GITHUB_OUTPUT"', ";;"]
    assert caso[4:6] == ["1)", 'echo "atual=false" >> "$GITHUB_OUTPUT"']
    assert caso[6].startswith('echo "::notice title=Nada enviado::')
    assert caso[7:] == [";;", "*)", 'exit "$codigo"', ";;", "esac"]


def test_uma_publicacao_por_vez_e_nenhuma_cancelada() -> None:
    assert _bloco(_linhas(_PUBLICAR), "concurrency:") == [
        "group: publicar",
        "cancel-in-progress: false",
    ]


def test_todo_job_da_publicacao_so_roda_na_main_da_origem() -> None:
    jobs = _jobs(_PUBLICAR)
    assert list(jobs) == ["portao", "publicar", "medir"]
    assert f"    if: {_NA_ORIGEM}" in jobs["portao"]
    assert f"    if: {_NA_ORIGEM}" in jobs["publicar"]
    assert _bloco(jobs["medir"], "    if: >-") == [
        f"{_NA_ORIGEM} &&",
        "needs.publicar.outputs.atual == 'true'",
    ]
    # Um job que depende de outro não roda se ele falhar, desde que a condição não o dispense.
    assert "    needs: portao" in jobs["publicar"]
    assert "    needs: publicar" in jobs["medir"]
    assert _bloco(jobs["publicar"], "    outputs:") == ["atual: ${{ steps.ponta.outputs.atual }}"]


def test_nenhuma_falha_da_publicacao_e_ignorada() -> None:
    texto = "\n".join(_linhas(_PUBLICAR))
    # Controle positivo: a condição que o upload usa é achada, e é a única que dispensa o sucesso.
    assert re.findall(r"always\(\)|failure\(\)|!?cancelled\(\)", texto) == ["!cancelled()"]
    assert "continue-on-error" not in texto
    assert re.findall(r"\|\| *(.+)", texto) == ["codigo=$?"]


def test_o_portao_da_publicacao_e_o_do_ci() -> None:
    portao = _passos(_jobs(_PUBLICAR)["portao"])
    assert "run: uv run pytest --cov" in portao[-3]
    assert len(portao) == 10
    assert portao == _passos(_jobs(_WORKFLOWS / "ci.yml")["qualidade"])


def test_os_passos_da_publicacao_seguem_a_ordem() -> None:
    passos = _passos_da_publicacao()
    assert list(passos) == [*_ATE_A_PONTA, *_DEPOIS_DA_PONTA]
    assert [x for x in _DEPOIS_DA_PONTA if _NA_PONTA not in passos[x]] == []
    # Antes do envio, o que falha para a execução: nenhum passo tem condição.
    assert [x for x in _ATE_A_PONTA if any(y.startswith("if:") for y in passos[x])] == []

    falhaviva = "uv run --no-sync python -m falhaviva"
    assert passos["Coleta"][-1] == f"{falhaviva} coletar --saida dados/modelo.json --anotar"
    assert (
        passos["Gera o site"][-1]
        == f"run: {falhaviva} gerar --modelo dados/modelo.json --saida site"
    )
    assert passos["Confere o que está no ar"][-1] == f"run: {falhaviva} conferir --site site"


def test_a_comparacao_so_e_pulada_a_pedido() -> None:
    passo = _passos_da_publicacao()["Compara com o que está no ar"]
    assert passo[1:] == [
        "env:",
        "SEM_COMPARACAO: ${{ inputs.sem-comparacao }}",
        "run: |",
        'if [[ "$SEM_COMPARACAO" == "true" ]]; then',
        'echo "::warning title=Sem comparação::'
        'A comparação com o que está no ar foi pulada, a pedido de quem disparou a execução."',
        "exit 0",
        "fi",
        "uv run --no-sync python -m falhaviva comparar --site site",
    ]


@pytest.mark.parametrize(
    "valor",
    ["G-ABCDE12345", "", "G-", "G-abcde12345", "G-ABCDE1234", "G-ABCDE123456", "xG-ABCDE12345"],
)
def test_a_medicao_e_conferida_antes_de_tudo_com_a_forma_do_pacote(valor: str) -> None:
    passo = _passos_da_publicacao()["Confere o identificador da medição"]
    assert passo[1:4] == ["env:", "GA_MEASUREMENT_ID: ${{ vars.GA_MEASUREMENT_ID }}", "run: |"]
    achado = re.fullmatch(r'if \[\[ ! "\$GA_MEASUREMENT_ID" =~ (\S+) \]\]; then', passo[4])
    assert achado
    assert passo[5].startswith('echo "::error::')
    # O valor não é repetido na mensagem.
    assert "$" not in passo[5]
    assert passo[6:] == ["exit 1", "fi"]
    assert achado[1].startswith("^") and achado[1].endswith("$")
    assert bool(re.search(achado[1], valor)) == eh_identificador_de_medicao(valor)


# ---------------------------------------------------------------------------
# Publicação: permissões, credencial e comandos
# ---------------------------------------------------------------------------


def test_a_publicacao_so_le_o_repositorio() -> None:
    linhas = _linhas(_PUBLICAR)
    assert _bloco(linhas, "permissions:") == ["contents: read"]
    assert sum("permissions:" in x for x in linhas) == 1


def _envio(nome: str, configuracao: str) -> list[str]:
    """
    Monta as linhas de um passo que envia um Worker com a credencial da hospedagem.

    Args:
        nome: O nome do passo.
        configuracao: O arquivo do wrangler, relativo a `hospedagem/`.

    Returns:
        As linhas do passo, sem a indentação.
    """
    return [
        f"name: {nome}",
        _NA_PONTA,
        "working-directory: hospedagem",
        "env:",
        "CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}",
        "CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}",
        f'run: node_modules/.bin/wrangler deploy --config {configuracao} --message "$GITHUB_SHA"',
    ]


def test_a_credencial_so_existe_nos_passos_que_enviam() -> None:
    passos = _passos_da_publicacao()
    site = _envio("Envia o site", "wrangler.json")
    disparo = _envio("Envia o disparo de reserva", "reserva/wrangler.json")
    assert passos["Envia o site"] == site
    assert passos["Envia o disparo de reserva"] == disparo
    # O disparo vai depois da conferência: uma falha no envio dele não esconde o resultado dela.
    assert list(passos)[-2:] == ["Confere o que está no ar", "Envia o disparo de reserva"]

    # Em nenhum outro lugar, nem por herança, em nenhum workflow.
    arquivos = sorted(_WORKFLOWS.glob("*.yml"))
    citacoes = [(a.name, x.strip()) for a in arquivos for x in _linhas(a) if "secrets" in x]
    assert citacoes == [("publicar.yml", x) for x in [*site, *disparo] if "secrets" in x]

    # Só o job que publica alcança o ambiente onde ela está.
    ambientes = [
        (arquivo.name, nome)
        for arquivo in arquivos
        for nome, job in _jobs(arquivo).items()
        if any(x.startswith("    environment:") for x in job)
    ]
    assert ambientes == [("publicar.yml", "publicar")]
    assert "    environment: producao" in _jobs(_PUBLICAR)["publicar"]


def test_o_token_da_execucao_so_chega_a_coleta() -> None:
    passos = _passos_da_publicacao()
    assert "GITHUB_TOKEN: ${{ github.token }}" in passos["Coleta"]
    citacoes = [x.strip() for x in _linhas(_PUBLICAR) if re.search(r"token", x, re.IGNORECASE)]
    assert citacoes == [
        "GITHUB_TOKEN: ${{ github.token }}",
        "CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}",
        "CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}",
    ]
    baixas = _passos_que_usam(_PUBLICAR, "actions/checkout")
    assert len(baixas) == 3
    assert [x for x in baixas if "persist-credentials: false" not in x] == []


def test_o_ambiente_de_um_job_nao_leva_o_que_e_de_um_passo() -> None:
    """Uma variável do job ou do workflow chegaria a todos os passos."""
    assert "env:" not in _linhas(_PUBLICAR)
    com_ambiente = [nome for nome, job in _jobs(_PUBLICAR).items() if "    env:" in job]
    assert com_ambiente == ["medir"]
    nomes = [x.partition(":")[0] for x in _bloco(_jobs(_PUBLICAR)["medir"], "    env:")]
    assert nomes == ["LHCI_VERSION", "npm_config_min_release_age", "MODO"]


def test_nenhum_valor_e_interpolado_num_comando() -> None:
    comandos = {arquivo.name: _comandos(arquivo) for arquivo in _WORKFLOWS.glob("*.yml")}

    # Controle positivo: os comandos de uma e de várias linhas foram lidos, e nenhum se perdeu.
    for nome, lidos in comandos.items():
        linhas = _linhas(_WORKFLOWS / nome)
        assert len(lidos) == sum(bool(re.match(r" +(?:- )?run:", x)) for x in linhas)
        assert all(lidos)
    assert any("git fetch" in x and "esac" in x for x in comandos["publicar.yml"])
    assert "uv run mypy" in comandos["ci.yml"]

    assert [(n, x) for n, lidos in comandos.items() for x in lidos if "${{" in x] == []


def test_nenhum_cache_entra_no_job_que_publica() -> None:
    passos = _passos_da_publicacao()
    assert "enable-cache: false" in passos["Instala o uv"]
    assert "package-manager-cache: false" in passos["Instala o Node"]
    assert "actions/cache" not in "\n".join(_linhas(_PUBLICAR))


# ---------------------------------------------------------------------------
# Publicação: versões e hospedagem
# ---------------------------------------------------------------------------


def test_o_wrangler_e_instalado_do_lock_sem_script_e_sem_a_credencial() -> None:
    assert _passos_da_publicacao()["Instala o wrangler"] == [
        "name: Instala o wrangler",
        _NA_PONTA,
        "working-directory: hospedagem",
        "run: npm ci --ignore-scripts",
    ]
    pacote = _json(_HOSPEDAGEM / "package.json")
    versao = pacote["devDependencies"]["wrangler"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", versao)
    assert pacote["devDependencies"].keys() == {"wrangler"}
    assert "dependencies" not in pacote
    # Um pacote da raiz não tem script, que o `npm ci` rodaria sem a opção.
    assert "scripts" not in pacote

    lock = _json(_HOSPEDAGEM / "package-lock.json")["packages"]
    assert lock["node_modules/wrangler"]["version"] == versao
    arvore = {nome: dado for nome, dado in lock.items() if nome}
    assert len(arvore) > 1
    fora = [
        nome
        for nome, dado in arvore.items()
        if not dado.get("resolved", "").startswith("https://registry.npmjs.org/")
        or not dado.get("integrity", "").startswith("sha512-")
    ]
    assert fora == []


def test_a_espera_por_uma_versao_nova_e_a_mesma_em_todo_lugar() -> None:
    npmrc = (_HOSPEDAGEM / ".npmrc").read_text(encoding="utf-8").splitlines()
    assert [x for x in npmrc if x and not x.startswith("#")] == [
        f"min-release-age={_ESPERA}",
        "ignore-scripts=true",
        "save-exact=true",
    ]
    assert f'      npm_config_min_release_age: "{_ESPERA}"' in _jobs(_PUBLICAR)["medir"]
    projeto = tomllib.loads((_RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    assert projeto["tool"]["uv"]["exclude-newer"] == f"{_ESPERA} days"

    dependabot = _linhas(_RAIZ / ".github" / "dependabot.yml")
    esperas = [x.strip() for x in dependabot if "default-days:" in x]
    assert esperas == [f"default-days: {_ESPERA}"] * 3


def test_o_dependabot_sobe_o_wrangler_uma_vez_por_mes() -> None:
    linhas = _linhas(_RAIZ / ".github" / "dependabot.yml")
    npm = [x.strip() for x in linhas[linhas.index('  - package-ecosystem: "npm"') :]]
    assert npm[1:4] == ['directory: "/hospedagem"', "schedule:", 'interval: "monthly"']


def test_o_lighthouse_tem_versao_fixa() -> None:
    medir = _jobs(_PUBLICAR)["medir"]
    assert any(re.fullmatch(r' +LHCI_VERSION: "\d+\.\d+\.\d+"', x) for x in medir)
    assert (
        '        run: npx --yes "@lhci/cli@$LHCI_VERSION" autorun '
        '--config=".github/lighthouse/$MODO.json"'
    ) in medir


def test_a_hospedagem_serve_o_dominio_do_site_e_so_ele() -> None:
    config = _json(_HOSPEDAGEM / "wrangler.json")
    data = config.pop("compatibility_date")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", data)
    assert config == {
        "$schema": "node_modules/wrangler/config-schema.json",
        "name": "falhaviva",
        "workers_dev": False,
        "preview_urls": False,
        "routes": [{"pattern": urlsplit(SITE).hostname, "custom_domain": True}],
        "assets": {
            "directory": "../site",
            "not_found_handling": "404-page",
            "html_handling": "auto-trailing-slash",
        },
        "observability": {"enabled": False},
        "send_metrics": False,
    }


# ---------------------------------------------------------------------------
# Publicação: medição
# ---------------------------------------------------------------------------


def test_as_duas_medicoes_olham_as_mesmas_paginas_com_os_mesmos_limites() -> None:
    celular, computador = (_json(_MEDICOES / f"{modo}.json")["ci"] for modo in _MODOS)
    assert celular["collect"]["url"] == computador["collect"]["url"]
    assert celular["collect"]["numberOfRuns"] == computador["collect"]["numberOfRuns"] == 3
    assert celular["assert"] == computador["assert"]
    # O que muda entre elas é só o aparelho. A política impede o Lighthouse de pedir o robots.txt
    # por script, e a nota cairia sem motivo.
    assert celular["collect"]["settings"] == {"formFactor": "mobile", "skipAudits": ["robots-txt"]}
    assert computador["collect"]["settings"] == {"preset": "desktop", "skipAudits": ["robots-txt"]}

    assert sorted(x.name for x in _MEDICOES.iterdir()) == [f"{modo}.json" for modo in _MODOS]
    medir = _jobs(_PUBLICAR)["medir"]
    assert f"        modo: [{', '.join(_MODOS)}]" in medir
    assert "      MODO: ${{ matrix.modo }}" in medir


def _paginas_medidas(idioma: Idioma) -> list[str]:
    """
    Monta os endereços das quatro páginas medidas num idioma.

    Args:
        idioma (Idioma): O idioma.

    Returns:
        list[str]: A inicial, a lista, o glossário e a falha medida, nessa ordem.
    """
    return [
        f"{SITE}{endereco}"
        for endereco in (
            caminho(Pagina.INICIAL, idioma),
            caminho(Pagina.LISTA, idioma),
            caminho(Pagina.GLOSSARIO, idioma),
            caminho_da_falha(_CVE_MEDIDA, idioma),
        )
    ]


def test_as_paginas_medidas_existem_no_site() -> None:
    textos = (_RAIZ / "falhaviva" / "textos" / "resumos.toml").read_text(encoding="utf-8")
    assert _CVE_MEDIDA in tomllib.loads(textos)
    enderecos = _json(_MEDICOES / "celular.json")["ci"]["collect"]["url"]
    assert enderecos[:4] == _paginas_medidas(Idioma.PT)


@pytest.mark.parametrize("modo", _MODOS)
def test_cada_pagina_medida_tem_a_equivalente_em_ingles(modo: str) -> None:
    # O texto em inglês muda as linhas e as marcas de idioma: cada página pode cair num limite em
    # que a portuguesa passa.
    enderecos = _json(_MEDICOES / f"{modo}.json")["ci"]["collect"]["url"]
    assert enderecos == _paginas_medidas(Idioma.PT) + _paginas_medidas(Idioma.EN)


def test_a_medicao_so_reprova_pelo_que_e_estavel() -> None:
    limites = _json(_MEDICOES / "celular.json")["ci"]["assert"]
    assert limites["aggregationMethod"] == "median-run"
    assert limites["assertions"] == {
        "categories:accessibility": ["error", {"minScore": 0.95}],
        "categories:best-practices": ["error", {"minScore": 0.95}],
        "categories:seo": ["error", {"minScore": 0.95}],
        "color-contrast": ["error", {"minScore": 1}],
        "unsized-images": ["error", {"minScore": 1}],
        "target-size": ["error", {"minScore": 1}],
        "errors-in-console": ["error", {"minScore": 1}],
        "cumulative-layout-shift": ["error", {"maxNumericValue": 0.1}],
        "categories:performance": ["warn", {"minScore": 0.9}],
        "total-byte-weight": ["warn", {"maxNumericValue": 204800}],
    }


@pytest.mark.parametrize("modo", _MODOS)
def test_o_relatorio_fica_na_execucao_e_nao_fora_dela(modo: str) -> None:
    assert _json(_MEDICOES / f"{modo}.json")["ci"]["upload"] == {
        "target": "filesystem",
        "outputDir": f".lighthouseci/{modo}",
    }
    (passo,) = _passos_que_usam(_PUBLICAR, "actions/upload-artifact")
    assert "if: ${{ !cancelled() }}" in passo
    assert passo[passo.index("with:") + 1 :] == [
        "name: lighthouse-${{ matrix.modo }}",
        "path: .lighthouseci/${{ matrix.modo }}",
        "include-hidden-files: true",
        "if-no-files-found: error",
        "retention-days: 14",
    ]


# ---------------------------------------------------------------------------
# Todos os workflows
# ---------------------------------------------------------------------------


def test_todo_job_tem_runner_fixo_e_prazo() -> None:
    jobs = {
        f"{arquivo.name}:{nome}": job
        for arquivo in _WORKFLOWS.glob("*.yml")
        for nome, job in _jobs(arquivo).items()
    }
    assert jobs.keys() >= {"ci.yml:qualidade", "publicar.yml:publicar", "publicar.yml:medir"}
    assert [x for x, job in jobs.items() if "    runs-on: ubuntu-26.04" not in job] == []
    prazo = re.compile(r"    timeout-minutes: \d+")
    assert [x for x, job in jobs.items() if not any(map(prazo.fullmatch, job))] == []


def test_o_node_e_o_mesmo_em_todo_workflow() -> None:
    passos = [
        passo
        for arquivo in _WORKFLOWS.glob("*.yml")
        for passo in _passos_que_usam(arquivo, "actions/setup-node")
    ]
    assert len(passos) == 4
    assert {x for passo in passos for x in passo if x.startswith("node-version:")} == {
        "node-version: 26"
    }
    assert [x for x in passos if "package-manager-cache: false" not in x] == []

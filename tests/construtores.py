"""
Respostas das fontes e arquivos de textos, mínimos e válidos, com um campo trocável por vez.

Os textos são inventados; nenhum catálogo real é versionado. Cada construtor monta a forma
aceita, que é o controle positivo, e recebe por nome o que o teste quer trocar.
"""

import json
from typing import Final

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------


class _Ausente:
    """O tipo de ``AUSENTE``."""


# Como valor de um campo, tira o campo do objeto (o None é o null do JSON).
AUSENTE: Final = _Ausente()

# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------


def _trocar(base: dict[str, object], campos: dict[str, object]) -> dict[str, object]:
    """
    Troca, acrescenta ou tira campos de um objeto.

    Args:
        base (dict[str, object]): O objeto válido.
        campos (dict[str, object]): Os campos a trocar; ``AUSENTE`` tira o campo.

    Returns:
        dict[str, object]: O objeto com as trocas.
    """
    trocado = base | campos
    return {campo: valor for campo, valor in trocado.items() if valor is not AUSENTE}


def em_bytes(valor: object) -> bytes:
    """
    Codifica um valor como a fonte o enviaria.

    Args:
        valor (object): O valor.

    Returns:
        bytes: O JSON em UTF-8.
    """
    return json.dumps(valor).encode()


# ---------------------------------------------------------------------------
# KEV
# ---------------------------------------------------------------------------


def item_kev(**campos: object) -> dict[str, object]:
    """
    Monta um item do catálogo KEV, dentro do período coberto.

    Args:
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O item, com todos os campos que o catálogo tem.
    """
    base: dict[str, object] = {
        "cveID": "CVE-2026-10001",
        "vendorProject": "Exemplo",
        "product": "Servidor",
        "vulnerabilityName": "Exemplo Servidor Deserialization Vulnerability",
        "dateAdded": "2026-11-27",
        "shortDescription": "Exemplo Servidor contains a vulnerability.",
        "requiredAction": "Apply mitigations.",
        "dueDate": "2026-12-18",
        "knownRansomwareCampaignUse": "Unknown",
        "forensicTriage": "No",
        "notes": "https://example.com/aviso ; https://nvd.nist.gov/vuln/detail/CVE-2026-10001",
        "cwes": ["CWE-502"],
    }
    return _trocar(base, campos)


def catalogo_kev(*itens: object, **campos: object) -> bytes:
    """
    Monta um catálogo KEV.

    Args:
        *itens (object): Os itens. Sem nenhum, o catálogo tem um ``item_kev()``.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        bytes: O catálogo, com o ``count`` certo se ele não for trocado.
    """
    lista = list(itens) or [item_kev()]
    base: dict[str, object] = {
        "title": "Catálogo de exemplo",
        "catalogVersion": "2026.11.27",
        "dateReleased": "2026-11-27T18:03:12.5733Z",
        "count": len(lista),
        "vulnerabilities": lista,
    }
    return em_bytes(_trocar(base, campos))


# ---------------------------------------------------------------------------
# GHSA
# ---------------------------------------------------------------------------


def faixa_ghsa(
    ecossistema: object = "npm", nome: object = "exemplo", **campos: object
) -> dict[str, object]:
    """
    Monta uma faixa afetada de um aviso.

    Args:
        ecossistema (object, optional): O ecossistema do pacote. Padrão: ``"npm"``.
        nome (object, optional): O nome do pacote. Padrão: ``"exemplo"``.
        **campos (object): Os campos da faixa a trocar.

    Returns:
        dict[str, object]: A faixa, com todos os campos que a API tem.
    """
    base: dict[str, object] = {
        "package": _trocar({}, {"ecosystem": ecossistema, "name": nome}),
        "vulnerable_version_range": "< 1.2.3",
        "first_patched_version": "1.2.3",
        "vulnerable_functions": [],
    }
    return _trocar(base, campos)


def aviso_ghsa(**campos: object) -> dict[str, object]:
    """
    Monta um aviso revisado da CVE do ``item_kev()``.

    Args:
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O aviso, com os campos que o projeto lê e alguns dos que ele ignora.
    """
    base: dict[str, object] = {
        "ghsa_id": "GHSA-jfh8-c2jp-5v3q",
        "cve_id": "CVE-2026-10001",
        "html_url": "https://example.com/endereco-da-resposta",
        "summary": "Exemplo",
        "description": "Veja https://example.com/descricao",
        "type": "reviewed",
        "severity": "critical",
        "references": ["https://example.com/referencia"],
        "withdrawn_at": None,
        "vulnerabilities": [faixa_ghsa()],
    }
    return _trocar(base, campos)


# ---------------------------------------------------------------------------
# Textos
# ---------------------------------------------------------------------------


def _valor_em_toml(valor: object) -> str:
    """
    Escreve um valor em TOML.

    Args:
        valor (object): O valor; as tabelas saem na forma de uma linha só.

    Returns:
        str: O valor em TOML.
    """
    if isinstance(valor, dict):
        pares = (f"{_valor_em_toml(chave)} = {_valor_em_toml(v)}" for chave, v in valor.items())
        return "{" + ", ".join(pares) + "}"
    if isinstance(valor, list):
        return "[" + ", ".join(_valor_em_toml(item) for item in valor) + "]"
    # Texto, número e booleano se escrevem em TOML como em JSON.
    return json.dumps(valor, ensure_ascii=False)


def em_toml(tabela: dict[str, object]) -> bytes:
    """
    Codifica uma tabela como um arquivo TOML.

    Args:
        tabela (dict[str, object]): A tabela da raiz.

    Returns:
        bytes: O TOML em UTF-8.
    """
    linhas = (
        f"{_valor_em_toml(chave)} = {_valor_em_toml(valor)}\n" for chave, valor in tabela.items()
    )
    return "".join(linhas).encode()


def textos_do_verbete(**campos: object) -> dict[str, object]:
    """
    Monta os textos de um verbete num idioma.

    Args:
        **campos (object): Os textos a trocar.

    Returns:
        dict[str, object]: Os textos.
    """
    base: dict[str, object] = {
        "nome": "exemplo de falha",
        "o_que_e": "O programa faz o que não devia.",
        "o_que_permite": "Ler o que não devia.",
        "como_evitar": "Confira antes.",
    }
    return _trocar(base, campos)


def verbete(**campos: object) -> dict[str, object]:
    """
    Monta um verbete do glossário.

    Args:
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O verbete.
    """
    base: dict[str, object] = {
        "codigo": "exemplo",
        "cwes": ["CWE-9", "CWE-22"],
        "pt": textos_do_verbete(),
    }
    return _trocar(base, campos)


def glossario(*verbetes: object, **campos: object) -> bytes:
    """
    Monta o arquivo do glossário.

    Args:
        *verbetes (object): Os verbetes. Sem nenhum, o glossário tem um ``verbete()``.
        **campos (object): Os campos da raiz a trocar.

    Returns:
        bytes: O arquivo.
    """
    base: dict[str, object] = {
        "sem_verbete": ["CWE-19", "CWE-669"],
        "verbete": list(verbetes) or [verbete()],
    }
    return em_toml(_trocar(base, campos))


def resumo(**campos: object) -> dict[str, object]:
    """
    Monta o resumo de uma CVE, partido da descrição do ``item_kev()``.

    Args:
        **campos (object): Os campos a trocar.

    Returns:
        dict[str, object]: O resumo, sem a marca ``maliciosa``.
    """
    base: dict[str, object] = {
        "descricao": "df4bef4bd77886a1",
        "pt": "O servidor de exemplo tem uma falha.",
    }
    return _trocar(base, campos)


def resumos(**campos: object) -> bytes:
    """
    Monta o arquivo dos resumos.

    Args:
        **campos (object): O resumo de cada CVE a acrescentar ou trocar.

    Returns:
        bytes: O arquivo, com o resumo da CVE do ``item_kev()``.
    """
    return em_toml(_trocar({"CVE-2026-10001": resumo()}, campos))

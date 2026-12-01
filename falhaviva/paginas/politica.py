"""
A política de segurança de conteúdo das páginas.

Tudo o que uma página carrega sai do próprio site, e nada é escrito dentro dela. Só a medição abre
exceção, para os hosts do Google, e só quando existe.
"""

from collections.abc import Mapping
from types import MappingProxyType

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_PROPRIO = "'self'"
_NENHUM = "'none'"

# A ordem é a do texto da política.
_SEM_MEDICAO: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "default-src": (_NENHUM,),
        "script-src": (_PROPRIO,),
        "style-src": (_PROPRIO,),
        "font-src": (_PROPRIO,),
        "img-src": (_PROPRIO,),
        "connect-src": (_NENHUM,),
        "base-uri": (_NENHUM,),
        "form-action": (_NENHUM,),
        "frame-ancestors": (_NENHUM,),
    }
)

# Para onde a medição manda os dados.
_COLETA = ("https://*.google-analytics.com", "https://*.googletagmanager.com")

_COM_MEDICAO: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        **_SEM_MEDICAO,
        "script-src": (_PROPRIO, "https://www.googletagmanager.com"),
        "img-src": (_PROPRIO, *_COLETA),
        # No lugar do 'none', que não vale ao lado de um host.
        "connect-src": (*_COLETA, "https://*.analytics.google.com"),
    }
)

# ---------------------------------------------------------------------------
# Política
# ---------------------------------------------------------------------------


def diretivas(medicao: bool) -> Mapping[str, tuple[str, ...]]:
    """
    Dá o que cada diretiva permite.

    Args:
        medicao (bool): Se as páginas têm medição.

    Returns:
        Mapping[str, tuple[str, ...]]: As origens de cada diretiva, na ordem da política.
    """
    return _COM_MEDICAO if medicao else _SEM_MEDICAO


def politica(medicao: bool) -> str:
    """
    Escreve a política, como vai no cabeçalho HTTP.

    Args:
        medicao (bool): Se as páginas têm medição.

    Returns:
        str: O texto, numa linha.
    """
    return "; ".join(
        f"{diretiva} {' '.join(origens)}" for diretiva, origens in diretivas(medicao).items()
    )

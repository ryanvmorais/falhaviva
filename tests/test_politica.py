"""
Testes da política de segurança de conteúdo.

O texto inteiro é comparado: uma origem a mais ou a menos muda o que a página pode carregar.
Isolamento: funções puras.
"""

from falhaviva.paginas.politica import diretivas, politica

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_SEM_MEDICAO = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; "
    "connect-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
_COM_MEDICAO = (
    "default-src 'none'; script-src 'self' https://www.googletagmanager.com; style-src 'self'; "
    "font-src 'self'; img-src 'self' https://*.google-analytics.com "
    "https://*.googletagmanager.com; connect-src https://*.google-analytics.com "
    "https://*.googletagmanager.com https://*.analytics.google.com; base-uri 'none'; "
    "form-action 'none'; frame-ancestors 'none'"
)


# ---------------------------------------------------------------------------
# Política
# ---------------------------------------------------------------------------


def test_sem_medicao_so_o_proprio_site() -> None:
    assert politica(medicao=False) == _SEM_MEDICAO


def test_com_medicao_os_hosts_do_google_entram() -> None:
    assert politica(medicao=True) == _COM_MEDICAO


def test_o_que_cada_diretiva_permite() -> None:
    assert diretivas(medicao=False)["script-src"] == ("'self'",)
    assert diretivas(medicao=True)["script-src"] == ("'self'", "https://www.googletagmanager.com")

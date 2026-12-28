# Produção ou homologação: quem diz é o CHAMADOR, na credencial. A API valida.
#
# Até 12/2026 cada banco escolhia sozinho, pela sua variável de ambiente e com o
# seu padrão: sem `SICOOB_BASE_URL`, `INTER_BASE_URL` ou `ITAU_BASE_URL`, a
# chamada ia para a PRODUÇÃO desses bancos. Depois, por pouco tempo, uma
# variável do serviço (`AMBIENTE`) decidia por todos os consumidores de uma vez
# — o que amarrava a instalação a um ambiente só, e o consumidor não tinha voz.
#
# Agora o ambiente é **propriedade da credencial**: credencial de produção e de
# sandbox já são outras (certificado, client_id), então é nela que ele mora.
# - `POST /credenciais` recebe `ambiente` (`homologacao` | `producao`) e o grava
#   cifrado junto das credenciais; toda chamada com aquele token vai para lá;
# - quem manda `credentials` no corpo ou em `X-Bank-Credentials` põe
#   `"ambiente"` junto;
# - sem ambiente, é homologação: errar para o lado do sandbox custa um erro do
#   banco, errar para o lado da produção custa uma cobrança de verdade;
# - valor desconhecido é recusado (`422`), e não adivinhado;
# - banco sem sandbox conhecido (Itaú) é recusado em homologação, em vez de cair
#   na produção calado.
#
# Nada disto lê variável do serviço: o endereço sai desta tabela e do ambiente
# da credencial, e a carteira do C6 de `account_config.billing_scheme`. As
# antigas `<BANCO>_BASE_URL`/`_AUTH_URL` e `C6_BILLING_SCHEME` deixaram de valer
# — uma variável esquecida apontando para outro lugar decidia por todos.
from __future__ import annotations

from typing import Any

HOMOLOGACAO = "homologacao"
PRODUCAO = "producao"

#: Grafias aceitas. Qualquer outro valor é erro do chamador, não um palpite.
_SINONIMOS = {
    HOMOLOGACAO: HOMOLOGACAO, "homologação": HOMOLOGACAO, "hml": HOMOLOGACAO,
    "sandbox": HOMOLOGACAO,
    PRODUCAO: PRODUCAO, "produção": PRODUCAO, "production": PRODUCAO,
    "prd": PRODUCAO, "prod": PRODUCAO,
}

#: banco -> ambiente -> (base, auth). `None` = o banco não tem esse ambiente
#: conhecido aqui. `{base}` na auth é substituído pela base em uso.
ENDERECOS: dict[str, dict[str, tuple[str, str] | None]] = {
    "c6": {
        HOMOLOGACAO: ("https://baas-api-sandbox.c6bank.info", "{base}/v1/auth"),
        PRODUCAO: ("https://baas-api.c6bank.info", "{base}/v1/auth"),
    },
    "sicoob": {
        # No sandbox o token é estático, do portal (`access_token` na
        # credencial): a URL de autenticação não é chamada.
        HOMOLOGACAO: ("https://sandbox.sicoob.com.br/sicoob/sandbox",
                      "https://auth.sicoob.com.br/auth/realms/cooperado/protocol/openid-connect/token"),
        PRODUCAO: ("https://api.sicoob.com.br",
                   "https://auth.sicoob.com.br/auth/realms/cooperado/protocol/openid-connect/token"),
    },
    "inter": {
        HOMOLOGACAO: ("https://cdpj-sandbox.partners.uatinter.co", "{base}/oauth/v2/token"),
        PRODUCAO: ("https://cdpj.partners.bancointer.com.br", "{base}/oauth/v2/token"),
    },
    "itau": {
        HOMOLOGACAO: None,
        PRODUCAO: ("https://api.itau.com.br", "https://sts.itau.com.br/api/oauth/token"),
    },
}

#: Carteira de cobrança do C6: muda com o ambiente.
CARTEIRA_C6 = {HOMOLOGACAO: "21", PRODUCAO: "15"}


class AmbienteInvalido(ValueError):
    """`ambiente` com valor que a API não reconhece. `ValueError` porque os
    routers já traduzem esse erro de montagem do provider em 422."""


class AmbienteSemSandbox(ValueError):
    """O banco não tem endereço de homologação conhecido."""


def normalizar(valor: Any) -> str:
    """`homologacao` ou `producao`. Ausente/vazio é homologação; desconhecido,
    `AmbienteInvalido`."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return HOMOLOGACAO
    chave = str(valor).strip().lower()
    if chave not in _SINONIMOS:
        raise AmbienteInvalido(
            f"ambiente '{valor}' inválido: use 'homologacao' ou 'producao' "
            "(sem ambiente, vale homologação)")
    return _SINONIMOS[chave]


def da_credencial(credenciais: dict[str, Any] | None) -> str:
    """O ambiente que a credencial declara (homologação se não declara)."""
    return normalizar((credenciais or {}).get("ambiente"))


def endereco(banco: str, amb: Any = None) -> tuple[str, str]:
    """(base, auth) do banco no ambiente pedido. Lido da tabela na chamada,
    para o diagnóstico descrever o mesmo destino que o cliente HTTP usa."""
    padrao = ENDERECOS[banco][normalizar(amb)]
    if padrao is None:
        raise AmbienteSemSandbox(
            f"o banco '{banco}' não tem sandbox conhecido e a credencial é de "
            "homologação: a chamada iria para a produção. Para produção, cadastre a "
            "credencial com ambiente=producao")
    base, auth = padrao
    return base, auth.format(base=base)


def base_ou_none(banco: str, amb: Any = None) -> str | None:
    """A base do banco no ambiente, ou `None` se ele não tem esse ambiente."""
    if banco not in ENDERECOS:
        return None
    try:
        return endereco(banco, amb)[0]
    except AmbienteSemSandbox:
        return None


def carteira_c6(amb: Any = None) -> str:
    """A carteira padrão do C6 no ambiente; `account_config.billing_scheme`
    vence, e quem a lê decide isso antes de chamar aqui."""
    return CARTEIRA_C6[normalizar(amb)]

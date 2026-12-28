# Produção ou homologação: quem decide é a API, numa variável só.
#
# Até 12/2026 cada banco escolhia sozinho, cada um pela sua variável e com o
# seu padrão: o C6 caía no sandbox sem `C6_BASE_URL`, e Sicoob, Inter e Itaú
# caíam na PRODUÇÃO sem `SICOOB_BASE_URL`, `INTER_BASE_URL`, `ITAU_BASE_URL`.
# Uma instalação de homologação que esquecesse uma delas, com credencial real
# na mão, emitia cobrança de verdade — e nada na resposta dizia isso.
#
# Agora:
# - `AMBIENTE=producao` é a ÚNICA forma de falar com a produção dos bancos.
#   Sem a variável, ou com qualquer outro valor, é homologação;
# - o endereço de cada banco sai desta tabela, pelo ambiente;
# - `<BANCO>_BASE_URL` / `<BANCO>_AUTH_URL` continuam valendo, mas só para
#   apontar a um mock ou túnel — não escolhem o ambiente;
# - banco sem sandbox conhecido (Itaú) é RECUSADO em homologação, em vez de
#   cair na produção calado.
#
# Quem consome a API não escolhe o ambiente: ele é da instalação.
from __future__ import annotations

import os

HOMOLOGACAO = "homologacao"
PRODUCAO = "producao"

#: Grafias aceitas para produção. Qualquer outra coisa — inclusive erro de
#: digitação — é homologação: errar para o lado do sandbox custa um erro do
#: banco, errar para o lado da produção custa uma cobrança de verdade.
_PRODUCAO = {"producao", "produção", "production", "prd", "prod"}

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


class AmbienteSemSandbox(ValueError):
    """O banco não tem endereço de homologação conhecido. É `ValueError`
    porque os routers já traduzem esse erro de montagem do provider em 422."""


def ambiente() -> str:
    """`producao` só com `AMBIENTE` dizendo isso; senão `homologacao`."""
    valor = os.environ.get("AMBIENTE", "").strip().lower()
    return PRODUCAO if valor in _PRODUCAO else HOMOLOGACAO


def eh_producao() -> bool:
    return ambiente() == PRODUCAO


def endereco(banco: str) -> tuple[str, str]:
    """(base, auth) do banco no ambiente desta instalação.

    `<BANCO>_BASE_URL` e `<BANCO>_AUTH_URL` sobrepõem a tabela — para mock ou
    túnel —, mas não tiram o banco de homologação: o ambiente é só o
    `AMBIENTE`. Lido na chamada, e não no import, para o diagnóstico descrever
    o mesmo destino que o cliente HTTP vai usar."""
    chave = banco.upper()
    amb = ambiente()
    base_env = os.environ.get(f"{chave}_BASE_URL", "").strip()
    auth_env = os.environ.get(f"{chave}_AUTH_URL", "").strip()
    padrao = ENDERECOS[banco][amb]
    if padrao is None and not (base_env and auth_env):
        raise AmbienteSemSandbox(
            f"o banco '{banco}' não tem sandbox conhecido e esta instalação está em "
            f"homologação (AMBIENTE={amb}): a chamada iria para a produção. Para "
            f"homologar, defina {chave}_BASE_URL e {chave}_AUTH_URL com o sandbox do "
            "banco; para produção, AMBIENTE=producao")
    base = base_env or padrao[0]
    auth = auth_env or padrao[1].format(base=base)
    return base, auth


def carteira_c6() -> str:
    """`C6_BILLING_SCHEME` sobrepõe; senão a carteira do ambiente."""
    return os.environ.get("C6_BILLING_SCHEME", "").strip() or CARTEIRA_C6[ambiente()]

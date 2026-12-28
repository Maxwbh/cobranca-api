# Produção ou homologação é decisão da API, numa variável só: `AMBIENTE`.
#
# Até 12/2026 cada banco escolhia sozinho, cada um pela sua variável: sem
# `SICOOB_BASE_URL`, `INTER_BASE_URL` ou `ITAU_BASE_URL`, a chamada ia para a
# PRODUÇÃO desses bancos. Uma instalação de homologação que esquecesse uma delas,
# com a credencial real que o consumidor manda, emitia cobrança de verdade.
from __future__ import annotations

import pytest

from app.core import ambiente

SANDBOX = {
    "c6": "https://baas-api-sandbox.c6bank.info",
    "sicoob": "https://sandbox.sicoob.com.br/sicoob/sandbox",
    "inter": "https://cdpj-sandbox.partners.uatinter.co",
}
PRODUCAO = {
    "c6": "https://baas-api.c6bank.info",
    "sicoob": "https://api.sicoob.com.br",
    "inter": "https://cdpj.partners.bancointer.com.br",
    "itau": "https://api.itau.com.br",
}


@pytest.fixture(autouse=True)
def sem_variaveis_de_banco(monkeypatch):
    for banco in ("C6", "SICOOB", "INTER", "ITAU"):
        monkeypatch.delenv(f"{banco}_BASE_URL", raising=False)
        monkeypatch.delenv(f"{banco}_AUTH_URL", raising=False)
    monkeypatch.delenv("C6_BILLING_SCHEME", raising=False)


@pytest.mark.parametrize("banco", sorted(SANDBOX))
def test_sem_ambiente_e_homologacao(banco):
    assert ambiente.ambiente() == ambiente.HOMOLOGACAO
    assert ambiente.endereco(banco)[0] == SANDBOX[banco]


def test_o_sicoob_nao_vai_para_a_producao_sem_pedir():
    """O caso que motivou o módulo: sem SICOOB_BASE_URL, era api.sicoob.com.br."""
    from app.providers.sicoob import SicoobProvider

    cliente = SicoobProvider(account_config={}, credentials={
        "client_id": "cid", "access_token": "tok"})._client()
    assert str(cliente.base_url).startswith(SANDBOX["sicoob"]), cliente.base_url


@pytest.mark.parametrize("valor", ["producao", "PRODUÇÃO", " prd ", "production"])
def test_so_o_ambiente_leva_a_producao(monkeypatch, valor):
    monkeypatch.setenv("AMBIENTE", valor)
    assert ambiente.eh_producao()
    for banco, base in PRODUCAO.items():
        assert ambiente.endereco(banco)[0] == base


@pytest.mark.parametrize("valor", ["prodcao", "homolog", "", "qualquer", "true"])
def test_valor_desconhecido_cai_em_homologacao(monkeypatch, valor):
    """Errar para o lado do sandbox custa um erro do banco; errar para o lado da
    produção custa uma cobrança de verdade."""
    monkeypatch.setenv("AMBIENTE", valor)
    assert ambiente.ambiente() == ambiente.HOMOLOGACAO


def test_a_carteira_do_c6_segue_o_ambiente(monkeypatch):
    assert ambiente.carteira_c6() == "21"
    monkeypatch.setenv("AMBIENTE", "producao")
    assert ambiente.carteira_c6() == "15"


def test_variavel_de_banco_aponta_para_mock_sem_mudar_o_ambiente(monkeypatch):
    monkeypatch.setenv("SICOOB_BASE_URL", "https://mock.interno.test/sicoob")
    assert ambiente.endereco("sicoob")[0] == "https://mock.interno.test/sicoob"
    assert ambiente.ambiente() == ambiente.HOMOLOGACAO


def test_o_itau_sem_sandbox_e_recusado_em_homologacao():
    with pytest.raises(ambiente.AmbienteSemSandbox, match="AMBIENTE=producao"):
        ambiente.endereco("itau")


def test_o_itau_homologa_com_endereco_explicito(monkeypatch):
    monkeypatch.setenv("ITAU_BASE_URL", "https://sandbox.itau.test")
    monkeypatch.setenv("ITAU_AUTH_URL", "https://sandbox.itau.test/token")
    assert ambiente.endereco("itau") == ("https://sandbox.itau.test", "https://sandbox.itau.test/token")


def test_a_cobranca_no_itau_em_homologacao_e_422_e_nao_sai(client, monkeypatch):
    chamadas = []
    monkeypatch.setenv("ITAU_REGISTERED_READY", "true")
    monkeypatch.setenv("VAULT__empresa1__itau__client_id", "cid")
    monkeypatch.setenv("VAULT__empresa1__itau__client_secret", "sec")
    monkeypatch.setattr("app.clients.oauth_mtls.OAuthMtlsClient.request",
                        lambda self, *a, **kw: chamadas.append(a))
    r = client.post("/cobranca", json={
        "tenant_id": "empresa1", "provider": "on", "banco": "itau",
        "account_config": {"carteira": "109"},
        "cobranca": {"valor": 150.0, "vencimento": "2027-12-30", "seu_numero": "P1",
                     "pagador": {"nome": "A", "documento": "12345678909"}}})
    assert r.status_code == 422, r.text
    assert "não tem sandbox conhecido" in r.json()["detail"]
    assert chamadas == [], "nada pode sair para o banco"


def test_o_catalogo_diz_o_ambiente_e_a_base_de_cada_banco(client):
    b = client.get("/bancos").json()
    assert b["ambiente"] == {"nome": "homologacao", "variavel": "AMBIENTE"}
    bases = {x["id"]: x.get("base_url") for x in b["bancos"] if x.get("tipo") == "rest"}
    assert bases == {**SANDBOX, "itau": None}

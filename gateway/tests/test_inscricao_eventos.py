# O destino dos eventos é do CONSUMIDOR, não da configuração da API.
#
# Até 12/2026 a API mandava os eventos (liquidação, baixa, conclusão de job)
# para onde a SUA configuração dizia: `EVENT_WEBHOOK_URL/SECRET` para todo
# tenant, ou `SUB__<tenant>__URL/SECRET` por tenant — variáveis de ambiente do
# serviço. Dois defeitos:
#
# - acoplamento: ligar, trocar ou rotacionar o destino de um sistema exigia
#   editar a API e reiniciá-la. A API dependia do consumidor;
# - vazamento: o destino global valia para QUALQUER tenant sem destino próprio.
#   No dia em que entrasse um segundo consumidor, os eventos dos tenants dele
#   iriam para o primeiro.
#
# Agora o consumidor se inscreve pela própria API (`/config/webhook-eventos`),
# provando a posse do tenant com o token `bapi_` dele. Sem inscrição, o evento
# não vai para ninguém. As variáveis antigas são ignoradas.
from __future__ import annotations

import json

import httpx
import pytest
import respx

from app.core import forwarder
from app.core.subscriptions import resolve_callback

ROTA = "/config/webhook-eventos"
URL_A = "https://sistema-a.exemplo.com.br/webhooks/cobranca"
URL_B = "https://sistema-b.exemplo.com.br/webhooks/cobranca"


@pytest.fixture(autouse=True)
def cofre_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv("CREDENTIAL_DB_PATH", str(tmp_path / "creds.db"))


def _token(client, tenant: str) -> str:
    r = client.post("/credenciais", json={
        "tenant_id": tenant, "provider": "on", "banco": "c6",
        "credentials": {"client_id": "cid", "client_secret": "s3c"}})
    assert r.status_code == 201, r.text
    return r.json()["token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _inscrever(client, tenant: str, url: str, token: str):
    return client.put(ROTA, params={"tenant_id": tenant}, json={"url": url}, headers=_auth(token))


# --- as variáveis de ambiente antigas não valem mais ----------------------------

def test_variaveis_de_ambiente_antigas_sao_ignoradas(monkeypatch):
    monkeypatch.setenv("EVENT_WEBHOOK_URL", "https://consumidor-antigo.test/hook")
    monkeypatch.setenv("EVENT_WEBHOOK_SECRET", "segredo-antigo")
    monkeypatch.setenv("SUB__sistemaA__URL", "https://por-tenant.test/hook")
    monkeypatch.setenv("SUB__sistemaA__SECRET", "seg")
    assert resolve_callback("sistemaA") is None
    assert resolve_callback("qualquer") is None
    assert resolve_callback(None) is None


def test_forward_sem_destino_explicito_nao_usa_o_global(monkeypatch):
    monkeypatch.setenv("EVENT_WEBHOOK_URL", "https://consumidor-antigo.test/hook")
    assert forwarder.forward_event({"event": "x"}) is False


# --- a inscrição ----------------------------------------------------------------

def test_inscricao_devolve_o_segredo_uma_vez(client):
    token = _token(client, "sistemaA")
    r = _inscrever(client, "sistemaA", URL_A, token)
    assert r.status_code == 201, r.text
    corpo = r.json()
    assert corpo["url"] == URL_A and corpo["tenant_id"] == "sistemaA"
    assert corpo["secret"].startswith("whsec_") and len(corpo["secret"]) > 40
    assert resolve_callback("sistemaA") == (URL_A, corpo["secret"])

    consulta = client.get(ROTA, params={"tenant_id": "sistemaA"}, headers=_auth(token)).json()
    assert consulta["url"] == URL_A
    assert corpo["secret"] not in json.dumps(consulta), "o segredo só aparece na criação"
    assert consulta["secret"].startswith("whsec_") and consulta["secret"].endswith("…")


def test_trocar_a_url_mantem_o_segredo(client):
    token = _token(client, "sistemaA")
    segredo = _inscrever(client, "sistemaA", URL_A, token).json()["secret"]
    r = _inscrever(client, "sistemaA", URL_B, token)
    assert r.status_code == 200, r.text
    assert "secret" not in r.json() or r.json()["secret"].endswith("…")
    assert resolve_callback("sistemaA") == (URL_B, segredo)


def test_rotacionar_o_segredo(client):
    token = _token(client, "sistemaA")
    antigo = _inscrever(client, "sistemaA", URL_A, token).json()["secret"]
    r = client.post(f"{ROTA}/segredo", params={"tenant_id": "sistemaA"}, headers=_auth(token))
    assert r.status_code == 200, r.text
    novo = r.json()["secret"]
    assert novo.startswith("whsec_") and novo != antigo
    assert resolve_callback("sistemaA") == (URL_A, novo)


def test_remover_a_inscricao(client):
    token = _token(client, "sistemaA")
    _inscrever(client, "sistemaA", URL_A, token)
    assert client.delete(ROTA, params={"tenant_id": "sistemaA"}, headers=_auth(token)).status_code == 204
    assert resolve_callback("sistemaA") is None
    assert client.get(ROTA, params={"tenant_id": "sistemaA"}, headers=_auth(token)).status_code == 404


def test_tenants_nao_veem_o_destino_um_do_outro(client):
    ta, tb = _token(client, "sistemaA"), _token(client, "sistemaB")
    _inscrever(client, "sistemaA", URL_A, ta)
    _inscrever(client, "sistemaB", URL_B, tb)
    assert resolve_callback("sistemaA")[0] == URL_A
    assert resolve_callback("sistemaB")[0] == URL_B
    assert resolve_callback("sistemaC") is None, "tenant sem inscrição não herda destino de ninguém"


# --- posse do tenant ------------------------------------------------------------

def test_sem_token_nao_inscreve(client):
    r = client.put(ROTA, params={"tenant_id": "sistemaA"}, json={"url": URL_A})
    assert r.status_code == 401
    assert resolve_callback("sistemaA") is None


def test_token_de_outro_tenant_nao_inscreve(client):
    token_b = _token(client, "sistemaB")
    r = _inscrever(client, "sistemaA", URL_B, token_b)
    assert r.status_code == 403
    assert resolve_callback("sistemaA") is None


def test_token_invalido_nao_inscreve(client):
    r = _inscrever(client, "sistemaA", URL_A, "bapi_" + "x" * 43)
    assert r.status_code == 401


@pytest.mark.parametrize("url", ["http://sistema-a.exemplo.com.br/hook", "https://localhost/hook",
                                 "https://10.0.0.5/hook", "javascript:alert(1)"])
def test_url_que_o_banco_nao_alcanca_e_recusada(client, url):
    token = _token(client, "sistemaA")
    r = _inscrever(client, "sistemaA", url, token)
    assert r.status_code == 422, r.text
    assert resolve_callback("sistemaA") is None


# --- o teste do consumidor ------------------------------------------------------

@respx.mock
def test_ping_assinado_para_o_consumidor_validar(client):
    token = _token(client, "sistemaA")
    segredo = _inscrever(client, "sistemaA", URL_A, token).json()["secret"]
    rota = respx.post(URL_A).mock(return_value=httpx.Response(200))

    r = client.post(f"{ROTA}/teste", params={"tenant_id": "sistemaA"}, headers=_auth(token))
    assert r.status_code == 200, r.text
    assert r.json()["entregue"] is True and r.json()["status_code"] == 200

    enviado = rota.calls.last.request
    assert json.loads(enviado.content)["event"] == "ping"
    assert enviado.headers["x-signature"] == forwarder.sign(enviado.content, segredo)


@respx.mock
def test_ping_que_falha_diz_o_porque(client):
    token = _token(client, "sistemaA")
    _inscrever(client, "sistemaA", URL_A, token)
    respx.post(URL_A).mock(return_value=httpx.Response(401))
    r = client.post(f"{ROTA}/teste", params={"tenant_id": "sistemaA"}, headers=_auth(token)).json()
    assert r["entregue"] is False and r["status_code"] == 401


# --- de ponta a ponta: o evento do banco chega ao inscrito ----------------------

@respx.mock
def test_evento_do_banco_vai_para_o_inscrito(client, webhook_aberto):
    token = _token(client, "sistemaA")
    segredo = _inscrever(client, "sistemaA", URL_A, token).json()["secret"]
    rota = respx.post(URL_A).mock(return_value=httpx.Response(200))

    r = client.post("/webhooks/c6/sistemaA", json={"id": "C6-INSC", "status": "REGISTERED"})
    assert r.status_code == 200, r.text
    enviado = rota.calls.last.request
    assert json.loads(enviado.content)["id"] == "C6-INSC"
    assert enviado.headers["x-signature"] == forwarder.sign(enviado.content, segredo)

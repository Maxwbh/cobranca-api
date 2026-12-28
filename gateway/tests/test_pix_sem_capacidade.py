# Pix (cob/cobv, recebidos, devolução, lote) é o dialeto BACEN. O Itaú não o
# implementa, e as rotas de /pix chamavam o método sem checar: o
# `NotImplementedError` da base virava 500. Em produção (AMBIENTE=producao) não
# havia nada no caminho; em homologação a recusa do ambiente escondia o defeito.
from __future__ import annotations

import base64
import json

import pytest

CRED = base64.b64encode(json.dumps({"client_id": "c", "client_secret": "s"}).encode()).decode()

CORPO_PIX = {"tenant_id": "t", "provider": "on", "banco": "itau",
             "credentials": {"client_id": "c", "client_secret": "s"},
             "account_config": {"chave_pix": "x@y.com"}, "pix": {"valor": "10.00"}}
Q = "tenant_id=t&provider=on&banco=itau"
ROTAS = [
    ("post", "/pix", CORPO_PIX),
    ("get", f"/pix?{Q}&inicio=2026-01-01T00:00:00Z&fim=2026-01-02T00:00:00Z", None),
    ("get", f"/pix/recebidos?{Q}&inicio=2026-01-01T00:00:00Z&fim=2026-01-02T00:00:00Z", None),
    ("get", f"/pix/recebidos/E123?{Q}", None),
    ("get", f"/pix/abc123abc123abc123abc123abc12?{Q}", None),
    ("patch", f"/pix/abc123abc123abc123abc123abc12?{Q}", {"solicitacao_pagador": "x"}),
    ("get", f"/pix/lotes?{Q}&inicio=2026-01-01T00:00:00Z&fim=2026-01-02T00:00:00Z", None),
    ("get", f"/pix/lote/1?{Q}", None),
    ("get", f"/pix/recebidos/E123/devolucao/D1?{Q}", None),
    ("put", f"/pix/recebidos/E123/devolucao/D1?{Q}", {"valor": "1.00"}),
]


@pytest.mark.parametrize("ambiente", ["producao", "homologacao"])
@pytest.mark.parametrize("metodo,rota,corpo", ROTAS)
def test_banco_sem_pix_e_422_dizendo_para_onde_ir(client, monkeypatch, ambiente, metodo, rota, corpo):
    monkeypatch.setenv("AMBIENTE", ambiente)
    r = getattr(client, metodo)(rota, **({"json": corpo} if corpo else {}),
                                headers={"X-Bank-Credentials": CRED})
    assert r.status_code == 422, (rota, r.status_code, r.text[:200])
    assert "não oferece Pix" in r.json()["detail"]


def test_em_espanhol(client, monkeypatch):
    monkeypatch.setenv("AMBIENTE", "producao")
    r = client.post("/pix", json=CORPO_PIX, headers={"Accept-Language": "es"})
    assert r.status_code == 422
    assert r.json()["detail"] == ("el banco 'itau' no ofrece Pix; Pix existe en los bancos con "
                                  "el dialecto BACEN — hoy C6, Inter y Sicoob")

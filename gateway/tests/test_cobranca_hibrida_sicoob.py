# Cobrança híbrida (Res. BCB 587, art. 11-AA) no Sicoob (#83). O sandbox é
# mock de schema: o que a página pode afirmar é o CONTRATO que o mock devolve,
# e ela tem de dizer que é contrato, não comportamento.
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from app.providers.sicoob import SicoobProvider

RAIZ = Path(__file__).resolve().parents[2]
EVIDENCIA = RAIZ / "docs" / "homologacao" / "evidencia-sandbox-sicoob.json"
PAGINA = RAIZ / "docs" / "development" / "novidades-regulatorias-2027.md"


def _resultados() -> dict[str, dict]:
    dados = json.loads(EVIDENCIA.read_text(encoding="utf-8"))
    assert "mock de schema" in dados["limitacao"]
    return {r["caso"]: r for r in dados["resultados"]}


def test_o_qr_do_boleto_no_contrato_aponta_para_cobv():
    res = _resultados()
    for caso in ("B_02", "B_03"):
        qr = json.dumps(res[caso]["response_body"]["raw"])
        assert re.search(r"pix\.sicoob\.com\.br/qr/payload/v2/cobv/", qr), caso


def test_a_pagina_diz_que_e_contrato_e_nao_comportamento():
    texto = PAGINA.read_text(encoding="utf-8")
    assert "issues/83" in texto
    assert "pix.sicoob.com.br/qr/payload/v2/cobv/" in texto
    assert "mock de schema" in texto and "Nenhum boleto real foi emitido" in texto


def test_a_consulta_devolve_o_qr_que_o_sicoob_manda_em_qrcode():
    """A consulta lia só `pixCopiaECola`, e o Sicoob devolve `qrCode`: o QR do
    híbrido sumia na chamada do polling de liquidação."""
    raw = _resultados()["B_02"]["response_body"]["raw"]
    qr = raw["resultado"]["qrCode"]
    cliente = type("C", (), {"request": lambda self, *a, **k: raw})()
    prov = SicoobProvider(account_config={"numeroCliente": 1}, credentials={})
    prov._client = lambda: cliente
    out = prov.consultar("17654321")
    assert out.pix_copia_cola == qr
    assert out.pix_vinculado is True
    assert "a consulta do boleto perdia o QR — corrigido" in PAGINA.read_text(encoding="utf-8")


def test_a_consulta_pela_api_devolve_o_qr(client, monkeypatch):
    raw = _resultados()["B_02"]["response_body"]["raw"]
    monkeypatch.setattr("app.clients.oauth_mtls.OAuthMtlsClient.request",
                        lambda self, *a, **k: raw)
    r = client.get("/cobranca/17654321", params={"tenant_id": "t", "provider": "on",
                                                  "banco": "sicoob"},
                   headers={"X-Bank-Credentials": base64.b64encode(
                       json.dumps({"client_id": "x"}).encode()).decode()})
    assert r.status_code == 200, r.text
    assert r.json()["pix_copia_cola"] == raw["resultado"]["qrCode"]


def test_a_segunda_via_tambem_devolve_o_qr():
    """A segunda via do Sicoob traz o mesmo `qrCode` da consulta (B_03), e
    `GET /cobranca/{id}/pdf` devolvia só o PDF."""
    raw = _resultados()["B_03"]["response_body"]["raw"]
    qr = raw["resultado"]["qrCode"]
    cliente = type("C", (), {"request": lambda self, *a, **k: raw})()
    prov = SicoobProvider(account_config={"numeroCliente": 1}, credentials={})
    prov._client = lambda: cliente
    out = prov.pdf("17654321")
    assert out.pix_copia_cola == qr and out.pix_vinculado is True

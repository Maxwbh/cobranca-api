# Cobrança híbrida (Res. BCB 587, art. 11-AA) no Sicoob (#83). O sandbox é
# mock de schema: o que a página pode afirmar é o CONTRATO que o mock devolve,
# e ela tem de dizer que é contrato, não comportamento.
from __future__ import annotations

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


def test_a_pagina_registra_a_consulta_que_perde_o_qr_enquanto_ela_perder():
    """A consulta lê só `pixCopiaECola`, e o Sicoob devolve `qrCode`. Enquanto
    for assim, a página tem de dizer; corrigido, este teste cai e manda
    atualizar a página."""
    raw = _resultados()["B_02"]["response_body"]["raw"]
    assert raw["resultado"].get("qrCode")
    cliente = type("C", (), {"request": lambda self, *a, **k: raw})()
    prov = SicoobProvider(account_config={"numeroCliente": 1}, credentials={})
    prov._client = lambda: cliente
    if prov.consultar("17654321").pix_copia_cola is None:
        assert "a consulta do boleto perde o QR" in PAGINA.read_text(encoding="utf-8")
    else:
        raise AssertionError("a consulta do Sicoob passou a devolver o QR: "
                             "atualize a página de novidades regulatórias")

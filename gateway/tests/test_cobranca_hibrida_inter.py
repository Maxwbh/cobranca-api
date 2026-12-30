# Cobrança híbrida (Res. BCB 587, art. 11-AA) no Inter: o que a página do
# roadmap afirma tem de sair da evidência do sandbox e do inventário extraído
# da spec publicada, e o roteiro tem de ter os casos que medem o resto (#82).
#
# O § 2º só admite cobrança híbrida com Pix Cobrança COM VENCIMENTO. No Inter a
# location do QR distingue: a cob imediata vem em `pj-s/v2/<id>` e a cobrança
# do boleto em `pj-s/v2/cobv/<id>`.
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
EVIDENCIA = RAIZ / "docs" / "homologacao" / "evidencia-sandbox-inter.json"
INVENTARIO = RAIZ / "docs" / "homologacao" / "evidencia-cobranca-hibrida-inter.json"
PAGINA = RAIZ / "docs" / "development" / "novidades-regulatorias-2027.md"
ROTEIRO = RAIZ / "scripts" / "homologacao_inter.py"

_LOCATION = re.compile(r"uatinter\.co/(pj-s/v2/(?:cobv/)?)")


def _locations_por_caso() -> dict[str, set[str]]:
    resultados = json.loads(EVIDENCIA.read_text(encoding="utf-8"))["resultados"]
    return {r["caso"]: set(_LOCATION.findall(json.dumps(r))) for r in resultados}


def test_o_qr_do_boleto_hibrido_e_uma_cobv_e_o_da_cob_nao():
    por_caso = _locations_por_caso()
    boleto = set().union(*(l for c, l in por_caso.items() if c in ("B_01", "B_02", "C_01")))
    cob = set().union(*(l for c, l in por_caso.items() if c.startswith("P_0")))
    assert boleto == {"pj-s/v2/cobv/"}, boleto
    assert cob == {"pj-s/v2/"}, cob


def test_o_boleto_traz_o_txid_da_cobv():
    resultados = json.loads(EVIDENCIA.read_text(encoding="utf-8"))["resultados"]
    b01 = next(r for r in resultados if r["caso"] == "B_01")
    txid = b01["response_body"]["raw"]["consulta"]["pix"]["txid"]
    assert re.fullmatch(r"[a-zA-Z0-9]{26,35}", txid), txid


def test_o_inventario_da_spec_tem_o_meio_de_recebimento_e_a_rota_de_pagar():
    inv = json.loads(INVENTARIO.read_text(encoding="utf-8"))
    assert inv["origem_recebimento"] == ["BOLETO", "PIX"]
    assert "origemRecebimento" in inv["callback"]["item_campos"]
    assert inv["pagar_sandbox"]["corpo"]["pagarCom"] == ["BOLETO", "PIX"]
    assert "sandbox" in inv["pagar_sandbox"]["servidor"]


def test_a_pagina_diz_o_que_a_spec_e_a_evidencia_provam():
    texto = PAGINA.read_text(encoding="utf-8")
    assert "pj-s/v2/cobv/" in texto and "origemRecebimento" in texto
    assert "issues/82" in texto
    for caso in ("BH_01", "BH_05"):
        assert caso in texto, caso


def test_a_pagina_registra_o_webhook_recusado_enquanto_ele_for_recusado(client, monkeypatch):
    """O callback de cobrança do Inter é um ARRAY (spec). Enquanto a rota
    recusar array, a página tem de dizer isso; quando passar a aceitar, este
    teste cai e manda atualizar a página."""
    inv = json.loads(INVENTARIO.read_text(encoding="utf-8"))
    assert inv["callback"]["corpo_tipo"] == "array"
    item = {"codigoSolicitacao": "x", "situacao": "RECEBIDO",
            "dataHoraSituacao": "2026-08-26T14:00:00Z",
            "valorTotalRecebido": "150.00", "origemRecebimento": "PIX"}
    monkeypatch.setenv("WEBHOOK_TOKEN__INTER", "t")
    r = client.post("/webhooks/inter", json=[item], headers={"x-webhook-token": "t"})
    if r.status_code == 422 and "list" in r.text:
        assert "webhook de cobrança do Inter é recusado" in PAGINA.read_text(encoding="utf-8")
    else:
        raise AssertionError(
            f"/webhooks/inter respondeu {r.status_code} ao array da spec: "
            "atualize a página de novidades regulatórias")


def test_o_roteiro_tem_as_medicoes_na_ordem():
    roteiro = ROTEIRO.read_text(encoding="utf-8")
    posicoes = [roteiro.index(f'("BH_0{n}"') for n in range(1, 6)]
    assert posicoes == sorted(posicoes)
    # O pagamento vai ao servidor do sandbox: a rota não existe na produção.
    assert '"pagarCom": meio' in roteiro

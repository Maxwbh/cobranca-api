# Cobrança híbrida (Res. BCB 587, art. 11-AA) no C6 — o que a página do roadmap
# afirma tem de sair da evidência gravada, e o roteiro tem de ter os casos que
# medem o que ainda está em aberto (issue #81).
#
# O § 2º só admite cobrança híbrida com Pix Cobrança COM VENCIMENTO. A prova de
# que o Bolepix usa cobv é a location do QR: o C6 serve a cob imediata em
# `qrs1/v2/` e a cobv em `.../v2/cobv/`, e o Bolepix vem em `qrs2/v2/cobv/`.
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
EVIDENCIA = RAIZ / "docs" / "homologacao" / "evidencia-sandbox-c6.json"
PAGINA = RAIZ / "docs" / "development" / "novidades-regulatorias-2027.md"
ROTEIRO = RAIZ / "scripts" / "homologacao_c6.py"
PREENCHEDOR = RAIZ / "scripts" / "preencher_roteiro_c6.py"

_LOCATION = re.compile(r"qrcode-h\.c6pix\.com/(qrs\d/v2/(?:cobv/)?)")


def _locations_por_caso() -> dict[str, set[str]]:
    resultados = json.loads(EVIDENCIA.read_text(encoding="utf-8"))["resultados"]
    return {r["caso"]: set(_LOCATION.findall(json.dumps(r))) for r in resultados}


def test_o_qr_do_bolepix_e_uma_cobv_na_evidencia():
    por_caso = _locations_por_caso()
    bolepix = {c: l for c, l in por_caso.items() if c.startswith("BP_") and l}
    assert bolepix, "a evidência não tem QR de Bolepix"
    for caso, locations in bolepix.items():
        assert locations and all(l.endswith("cobv/") for l in locations), (caso, locations)


def test_a_location_distingue_cob_de_cobv():
    """Sem isso a prova acima não prova nada: a cob imediata (P_01) não pode
    vir numa location de cobv, e a cobv avulsa (P_02) tem de vir."""
    por_caso = _locations_por_caso()
    cob = set().union(*(l for c, l in por_caso.items() if c.startswith("P_01")))
    cobv = set().union(*(l for c, l in por_caso.items() if c.startswith("P_02")))
    assert cob and not any(l.endswith("cobv/") for l in cob), cob
    assert cobv and all(l.endswith("cobv/") for l in cobv), cobv


def test_o_bolepix_traz_uma_referencia_no_formato_de_txid():
    resultados = json.loads(EVIDENCIA.read_text(encoding="utf-8"))["resultados"]
    criado = next(r for r in resultados if r["caso"] == "BP_01_01")
    ref = criado["response_body"]["raw"]["payment_method"]["pix"]["reference"]
    assert re.fullmatch(r"[A-Za-z0-9]{26,35}", ref), ref


def test_a_pagina_diz_o_que_a_evidencia_prova_e_o_que_falta():
    texto = PAGINA.read_text(encoding="utf-8")
    assert "qrs2/v2/cobv/" in texto
    assert "BH_01" in texto and "BH_02" in texto
    assert "issues/81" in texto


def test_o_roteiro_tem_as_medicoes_e_elas_ficam_fora_do_formulario_do_banco():
    roteiro = ROTEIRO.read_text(encoding="utf-8")
    for caso in ("BH_01", "BH_02"):
        assert f'("{caso}"' in roteiro, caso
    # O BH_02 consulta a cobv DEPOIS do cancelamento: tem de vir depois do BP_04.
    assert roteiro.index('("BP_04"') < roteiro.index('("BH_02"')
    # O preenchedor do formulário do C6 casa por prefixo; BH não pode ser um.
    assert '"BH"' not in PREENCHEDOR.read_text(encoding="utf-8")

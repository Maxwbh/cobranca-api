# O 422 de capacidade ("este banco não oferece X; vá para Y") sai inteiro em
# espanhol, em todas as rotas que o usam.
#
# Até 12/2026 só caía no vocabulário de reserva, que troca palavra por palavra:
# "banco 'c6' no oferece coleção de cobranças; coleção y sumário de cobranças
# existem en el banco que os publica — hoje o Inter...". O detector genérico do
# test_erros_em_espanhol.py não pegava, porque "oferece", "existem", "hoje" e
# "tratam" não estão na lista dele. Aqui se cobra a frase traduzida inteira,
# para cada recurso e cada alternativa que os routers usam de verdade.
from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

from app.core.i18n_erros import traduzir_mensagem
from tests.test_erros_em_espanhol import ES, _sem_portugues

ROUTERS = Path(__file__).resolve().parents[1] / "app" / "routers"
MODULOS = ["bolepix", "checkout", "cobrancas", "conciliacao", "extrato", "pix_automatico"]


def _recursos(modulo: str) -> set[str]:
    """Os `recurso` que o router passa à checagem de capacidade: o argumento
    nomeado `recurso=` e, nas cobranças, o último argumento posicional de
    `_cap`/`_cap_antes`."""
    arvore = ast.parse((ROUTERS / f"{modulo}.py").read_text(encoding="utf-8"))
    achados = set()
    for no in ast.walk(arvore):
        if not isinstance(no, ast.Call):
            continue
        for kw in no.keywords:
            if kw.arg == "recurso" and isinstance(kw.value, ast.Constant):
                achados.add(kw.value.value)
        nome = getattr(no.func, "id", "")
        if nome in ("_cap", "_cap_antes") and no.args and isinstance(no.args[-1], ast.Constant):
            achados.add(no.args[-1].value)
    return achados


def _pares() -> list[tuple[str, str, str]]:
    pares = []
    for modulo in MODULOS:
        alternativa = importlib.import_module(f"app.routers.{modulo}")._ALTERNATIVA
        recursos = _recursos(modulo)
        assert recursos, f"{modulo}: nenhum recurso achado — a checagem mudou de forma?"
        pares += [(modulo, r, alternativa) for r in sorted(recursos)]
    return pares


@pytest.mark.parametrize("modulo,recurso,alternativa", _pares(),
                         ids=lambda v: v if len(v) < 30 else None)
def test_a_mensagem_de_capacidade_sai_inteira_em_espanhol(modulo, recurso, alternativa):
    pt = f"banco 'itau' não oferece {recurso}; {alternativa}"
    es = traduzir_mensagem(pt, "es")
    assert es.startswith("el banco 'itau' no ofrece "), f"{modulo}: {es}"
    assert not _sem_portugues(es), f"{modulo}: {es}"
    # O que o detector genérico não pega: verbo e advérbio portugueses que só
    # aparecem nestas alternativas.
    sobras = [p for p in (" oferece ", " existem ", " hoje ", " tratam ", " vem ", " os publica",
                          " exige ", " dialeto ", " nestes ", " concilie pelo ", " extrair")
              if p in f" {es} "]
    assert not sobras, f"{modulo}: português sobrando {sobras}: {es}"
    assert traduzir_mensagem(pt, "pt") == pt


@pytest.mark.parametrize("rota,params", [
    ("/cobrancas", {"banco": "c6", "inicio": "2026-01-01", "fim": "2026-01-10"}),
    ("/cobrancas/sumario", {"banco": "c6", "inicio": "2026-01-01", "fim": "2026-01-10"}),
    ("/extrato", {"banco": "itau", "start_date": "2026-01-01", "end_date": "2026-01-10"}),
    ("/conciliacao/recebiveis", {"banco": "sicoob", "start_date": "2026-01-01", "end_date": "2026-01-10"}),
    ("/conciliacao/transacoes", {"banco": "sicoob", "start_date": "2026-01-01", "end_date": "2026-01-10"}),
])
def test_a_rota_responde_o_422_de_capacidade_em_espanhol(client, rota, params):
    r = client.get(rota, params={"tenant_id": "t", "provider": "on", **params}, headers=ES)
    assert r.status_code == 422, r.text
    detalhe = r.json()["detail"]
    assert detalhe.startswith(f"el banco '{params['banco']}' no ofrece "), detalhe
    assert " existem " not in detalhe and " hoje " not in detalhe, detalhe

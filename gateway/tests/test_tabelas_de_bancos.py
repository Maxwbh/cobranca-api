# Toda tabela de bancos da documentação diz o que a engine faz, célula por célula.
#
# Revisão de 01/12/2026, medida contra a engine:
#   - README, "Bancos Suportados": o retorno do Sicoob (756) e do Sicredi
#     (748) dizia só 240, e a engine tem mapa próprio de 400 e de 240 para os
#     dois. Oito bancos ficavam numa linha "+ 8 bancos", que escondia que o
#     Citibank (745) gera remessa 400 mas lê o retorno com o layout genérico,
#     e que Banestes (021) e HSBC (399) não têm CNAB nenhum. A coluna "PIX"
#     não dizia se era o Pix online ou o PIX na remessa.
#   - docs/api/pix.md: o Inter (077) não estava na tabela, e o Safra (422)
#     aparecia "sem remessa" — a engine gera CNAB 400 para ele. É o mesmo
#     erro do Safra corrigido na spec offline no PR #44; esta página ficou de
#     fora daquela vez. Inventário parcial, de novo.
#   - docs/fields/all-banks.md: o Sicoob com remessa só CNAB240; a engine faz
#     400 e 240.
#
# A fonte de cada coluna é a engine, nunca outra página:
#   remessa → GET /api/bancos (`cnab`); retorno → os mapas LAYOUTS_400 e
#   LAYOUTS_240 da engine (sem mapa = layout genérico); PIX na remessa →
#   as combinações com pix do `_REMESSAS` do gateway; online → GET /bancos.
from __future__ import annotations

import re
from pathlib import Path

import pytest
from pycobranca.cnab.retorno.cnab240 import LAYOUTS_240
from pycobranca.cnab.retorno.cnab400 import LAYOUTS_400

RAIZ = Path(__file__).resolve().parents[2]


def _texto(arquivo: str) -> str:
    return (RAIZ / arquivo).read_text(encoding="utf-8")


def _tabela(texto: str, cabecalho: str) -> list[list[str]]:
    """Linhas da tabela markdown que começa pelo cabeçalho dado, já em
    células, sem negrito nem crase."""
    linhas = texto.splitlines()
    i = next(n for n, l in enumerate(linhas) if l.startswith(cabecalho))
    corpo = []
    for l in linhas[i + 2:]:
        if not l.startswith("|"):
            break
        corpo.append([re.sub(r"[*`]", "", c).strip() for c in l.strip().strip("|").split("|")])
    return corpo


@pytest.fixture(scope="module")
def engine():
    from fastapi.testclient import TestClient

    from app.main import app
    client = TestClient(app)
    bancos = client.get("/api/bancos").json()["bancos"]
    from app.core.pycob import _REMESSAS
    slug_para_cod = {b["slug"]: b["codigo"] for b in bancos}
    pix = {slug_para_cod[s]: t.replace("cnab", "") for s, t, p in _REMESSAS if p}
    online = {b["codigo_banco"] for b in client.get("/bancos").json()["bancos"]
              if "on" in b["caminhos"] and b.get("codigo_banco")}
    r400, r240 = set(LAYOUTS_400), {k for k in LAYOUTS_240 if k != "default"}
    return {
        b["codigo"]: {
            "remessa": sorted((c.replace("cnab", "") for c in b["cnab"]), reverse=True),
            "retorno": sorted([l for l, s in (("400", r400), ("240", r240)) if b["codigo"] in s], reverse=True),
            "pix": pix.get(b["codigo"]),
            "online": b["codigo"] in online,
        }
        for b in bancos
    }


def _numeros(celula: str) -> list[str]:
    # sem `\b`: em "cnab240" não há fronteira de palavra entre o "b" e o "2"
    return sorted(re.findall(r"(?<!\d)(240|400)(?!\d)", celula), reverse=True)


# --- README -------------------------------------------------------------------

def test_o_readme_lista_os_19_bancos_um_por_linha(engine):
    linhas = _tabela(_texto("README.md"), "| Banco | Cód |")
    codigos = [l[1] for l in linhas]
    assert not [l for l in linhas if l[0].startswith("+")], "linha-resumo '+ N bancos' voltou à tabela"
    assert sorted(codigos) == sorted(engine), (
        f"tabela do README: faltam {sorted(set(engine) - set(codigos))}, sobram {sorted(set(codigos) - set(engine))}")
    assert codigos == sorted(codigos), "a tabela do README saiu da ordem de código"


def test_cada_celula_do_readme_e_a_da_engine(engine):
    for banco, cod, boleto, remessa, retorno, pix, online in _tabela(_texto("README.md"), "| Banco | Cód |"):
        e = engine[cod]
        assert boleto == "✅", (cod, "boleto")
        assert _numeros(remessa) == e["remessa"], (cod, "remessa", remessa, e["remessa"])
        if e["remessa"] and not e["retorno"]:
            assert "genérico" in retorno, (cod, "retorno sem mapa próprio tem de dizer 'genérico'", retorno)
        else:
            assert _numeros(retorno) == e["retorno"], (cod, "retorno", retorno, e["retorno"])
        assert (_numeros(pix) or [None])[0] == e["pix"], (cod, "PIX na remessa", pix, e["pix"])
        assert online.startswith("✅") == e["online"], (cod, "online", online)


def test_o_readme_diz_o_que_a_coluna_pix_mede():
    cab = next(l for l in _texto("README.md").splitlines() if l.startswith("| Banco | Cód |"))
    assert "PIX na remessa" in cab and "Online" in cab, cab


# --- docs/api/pix.md ------------------------------------------------------------

def test_a_tabela_do_pix_cobre_os_19_e_bate_com_a_engine(engine):
    vistos = set()
    for banco, codigos, remessas, pix in _tabela(_texto("docs/api/pix.md"), "| Banco | Código | Remessas |"):
        for cod in re.findall(r"\d{3}", codigos):
            vistos.add(cod)
            e = engine[cod]
            assert _numeros(remessas) == e["remessa"], (cod, "remessas", remessas, e["remessa"])
            assert (_numeros(pix) or [None])[0] == e["pix"], (cod, "PIX na remessa", pix, e["pix"])
            if not e["remessa"]:
                assert "sem remessa" in remessas, (cod, remessas)
    assert vistos == set(engine), f"pix.md: faltam {sorted(set(engine) - vistos)}"


# --- docs/fields/all-banks.md ---------------------------------------------------

def test_a_remessa_dos_bancos_validados_e_a_da_engine(engine):
    linhas = _tabela(_texto("docs/fields/all-banks.md"), "| Banco | Código | Status | PDF | Remessa |")
    assert len(linhas) >= 8, "a tabela de bancos validados mudou de forma — reveja o guarda"
    for banco, cod, status, pdf, remessa, *_ in linhas:
        assert _numeros(remessa) == engine[cod]["remessa"], (cod, "remessa", remessa, engine[cod]["remessa"])

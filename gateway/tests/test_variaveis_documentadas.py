# Toda variável de ambiente que o código lê pelo nome está documentada.
#
# Em 12/2026, cinco eram lidas e não apareciam em lugar nenhum
# (BOLETO_ACEITA_CAMPO_DESCONHECIDO, COBRANCA_ERRO_HTTP, DB_SCHEMA,
# ITAU_SCOPES, JOB_DB_PATH): quem operava o serviço não tinha como saber que
# existiam. A lista sai do código, para não envelhecer.
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
APP = RAIZ / "gateway" / "app"
#: O README do gateway e o guia de deploy, mais o guia de cada banco — onde
#: mora a variável que só aquele banco usa (C6_PARTNER_NAME, ITAU_PATH_BOLETOS).
DOCS = [RAIZ / "gateway" / "README.md", RAIZ / "docs" / "deploy.md",
        *sorted((RAIZ / "docs" / "development").glob("*-rest.md"))]

_LEITURA = re.compile(r"""os\.(?:environ\.get|getenv)\(\s*["']([A-Z][A-Z0-9_]+)["']""")
_CONSTANTE = re.compile(r"""^\s*[A-Z_]*FLAG[A-Z_]*\s*=\s*["']([A-Z][A-Z0-9_]+)["']""", re.M)
_AUXILIAR = re.compile(r"""\b_(?:flag|dias)\(\s*["']([A-Z][A-Z0-9_]+)["']""")


def _lidas() -> dict[str, str]:
    nomes: dict[str, str] = {}
    for arquivo in APP.rglob("*.py"):
        texto = arquivo.read_text(encoding="utf-8")
        for padrao in (_LEITURA, _CONSTANTE, _AUXILIAR):
            for m in padrao.finditer(texto):
                nomes.setdefault(m.group(1), str(arquivo.relative_to(RAIZ)))
    return nomes


def test_a_busca_acha_as_variaveis():
    lidas = _lidas()
    assert {"COBRANCA_ERRO_HTTP", "WEBHOOK_URL_PERMITE_LOCAL"} <= set(lidas)
    # O caminho e o ambiente são do chamador: o serviço não lê variável deles.
    saidas = {"AMBIENTE", "C6_BILLING_SCHEME"} | {f"{b}_{s}" for b in ("C6", "SICOOB", "INTER", "ITAU")
                                                for s in ("REGISTERED_READY", "BASE_URL", "AUTH_URL")}
    assert not saidas & set(lidas), sorted(saidas & set(lidas))


def test_toda_variavel_lida_esta_documentada():
    docs = "\n".join(p.read_text(encoding="utf-8") for p in DOCS)
    faltam = {n: f for n, f in _lidas().items() if f"`{n}`" not in docs}
    assert not faltam, f"lidas no código e sem documentação: {faltam}"

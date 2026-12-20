# A documentação do Pix Automático diz o que a API e a evidência sustentam.
#
# Revisão de 20/12/2026:
# - o 422 de banco sem Pix Automático dizia "confirmado nestes bancos: c6,
#   inter, sicoob". Confirmado contra o banco só está o C6: o Sicoob devolveu a
#   página do WAF e o Inter tem as rotas na spec publicada, mas o BACEN barra a
#   execução (CNPJ com menos de 6 meses). Em espanhol, a mesma mensagem saía
#   pela metade ("no oferece ... confirmado nestes bancos");
# - a numeração das jornadas não era a do BACEN: a cobrança do ciclo (cobr)
#   aparecia como "J3" e a gestão da recorrência como "Jornada 4". No BACEN,
#   J1 é a notificação no app, J2 o QR só de recorrência, J3 o QR com o primeiro
#   pagamento (cob) e J4 o QR de cobrança com vencimento (cobv). cobr e gestão
#   não são jornada;
# - a página de estado ainda dava o Inter como "não perguntado", e não dizia
#   que a cobrança do ciclo nunca foi exercitada contra banco nenhum.
from __future__ import annotations

import json
import re
from pathlib import Path

from tests.test_erros_em_espanhol import ES, _sem_portugues

RAIZ = Path(__file__).resolve().parents[2]
GUIA = RAIZ / "docs" / "api" / "pix-automatico.md"
REFERENCIA = RAIZ / "docs" / "api" / "gateway-python.md"
ESTADO = RAIZ / "docs" / "development" / "pix-automatico.md"
EVIDENCIA_C6 = RAIZ / "docs" / "homologacao" / "evidencia-sandbox-c6.json"
ROTEIRO = RAIZ / "scripts" / "validar_pix_automatico.py"

_REC_ITAU = {"tenant_id": "t", "provider": "on", "banco": "itau", "recorrencia": {
    "contrato": "CT1", "devedor": {"nome": "A", "documento": "12345678909"},
    "periodicidade": "MENSAL", "data_inicial": "2099-01-10", "valor_fixo": "10.00"}}


def test_o_422_nao_chama_de_confirmado_o_que_so_esta_implementado(client):
    r = client.post("/pix-automatico/recorrencias", json=_REC_ITAU)
    assert r.status_code == 422
    detalhe = r.json()["detail"]
    assert "confirmado" not in detalhe, detalhe
    assert "implementado nestes bancos: c6, inter, sicoob" in detalhe, detalhe


def test_o_422_do_pix_automatico_sai_inteiro_em_espanhol(client):
    """O detector genérico de português (`_sem_portugues`) não conhece
    "oferece", "dialeto" nem "nestes" — por isso a meia-tradução passava por
    ele. Aqui se cobra a frase inteira."""
    detalhe = client.post("/pix-automatico/recorrencias", json=_REC_ITAU, headers=ES).json()["detail"]
    assert not _sem_portugues(detalhe), f"português sobrando: {detalhe!r}"
    assert detalhe == ("el banco 'itau' no ofrece Pix Automático; Pix Automático requiere el "
                       "dialecto BACEN de recurrencia, implementado en estos bancos: c6, inter, sicoob"), detalhe


def _rotas_da_api(client) -> set[str]:
    caminhos = client.get("/openapi.json").json()["paths"]
    return {f"{m.upper()} {p}" for p, ops in caminhos.items() if p.startswith("/pix-automatico")
            for m in ops if m in ("get", "post", "put", "patch", "delete")}


def test_o_guia_lista_exatamente_as_rotas_da_api(client):
    citadas = set()
    for metodos, rota in re.findall(r"^\| ((?:`[A-Z]+`(?: · )?)+) \| `(/pix-automatico[^`]*)` \|",
                                    GUIA.read_text(encoding="utf-8"), re.M):
        citadas |= {f"{m} {rota}" for m in re.findall(r"`([A-Z]+)`", metodos)}
    reais = _rotas_da_api(client)
    assert citadas == reais, f"faltam {sorted(reais - citadas)}; sobram {sorted(citadas - reais)}"


#: cobr (cobrança do ciclo) e gestão da recorrência não são jornada do BACEN.
_NAO_E_JORNADA = re.compile(r"\bcobr\b|cobrança do ciclo|gest[ãa]o", re.I)
_JORNADA = re.compile(r"\(J\d\)|Jornada \d")


def _linhas_com_jornada_errada(texto: str) -> list[str]:
    return [l.strip() for l in texto.splitlines()
            if _NAO_E_JORNADA.search(l) and _JORNADA.search(l)]


def test_cobr_e_gestao_nao_sao_rotuladas_como_jornada(client):
    fontes = {p.relative_to(RAIZ): p.read_text(encoding="utf-8")
              for p in (GUIA, REFERENCIA, ESTADO, ROTEIRO)}
    spec = client.get("/openapi.json").json()["paths"]
    fontes["/openapi.json (pix-automatico)"] = "\n".join(
        f"{op.get('summary', '')} {op.get('description', '')}"
        for p, ops in spec.items() if p.startswith("/pix-automatico") for op in ops.values())
    erradas = {str(f): _linhas_com_jornada_errada(t) for f, t in fontes.items()}
    erradas = {f: l for f, l in erradas.items() if l}
    assert not erradas, f"cobr/gestão rotuladas como jornada do BACEN: {erradas}"


def test_a_pagina_de_estado_diz_o_que_a_evidencia_nao_cobre():
    """Nenhum caso da evidência do C6 chama a cobrança do ciclo: a página tem de
    dizer que ela não foi exercitada contra o banco."""
    casos = json.loads(EVIDENCIA_C6.read_text(encoding="utf-8"))["resultados"]
    pa = [c for c in casos if c["caso"].startswith("PA_")]
    assert pa, "a evidência do C6 perdeu os casos de Pix Automático"
    exercita_cobr = any(re.search(r"\bcobr\b|cobrança do ciclo", c["nome"], re.I) for c in pa)
    texto = ESTADO.read_text(encoding="utf-8")
    if not exercita_cobr:
        falta = texto.split("## O que falta", 1)[1]
        assert "cobrança do ciclo" in falta.lower(), "a página não diz que a cobr não foi exercitada"


def test_a_pagina_de_estado_concorda_com_a_homologacao_sobre_o_inter():
    linha_inter = next(l for l in ESTADO.read_text(encoding="utf-8").splitlines()
                       if l.startswith("| **Inter (077)**"))
    assert "não perguntado" not in linha_inter, linha_inter
    assert "6 meses" in linha_inter, "o motivo do Inter não executado é o CNPJ com menos de 6 meses"


def test_o_guia_esta_ligado_nas_paginas_da_api():
    assert "api/pix-automatico.md" in (RAIZ / "docs" / "README.md").read_text(encoding="utf-8")
    assert "(./pix-automatico.md)" in REFERENCIA.read_text(encoding="utf-8")

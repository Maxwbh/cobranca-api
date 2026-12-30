# O callback de cobrança do Inter é uma LISTA de `CallbackCobranca` — é o que a
# spec da API Cobrança (Boleto com Pix) declara (inventário em
# docs/homologacao/evidencia-cobranca-hibrida-inter.json). A rota recusava todo
# array com 422: nenhuma liquidação do Inter chegava, e o banco desiste depois
# de quatro reentregas. E o `valor` do evento saía nulo, porque o normalizador
# lia `valorNominal`, que o callback não tem.
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
INVENTARIO = RAIZ / "docs" / "homologacao" / "evidencia-cobranca-hibrida-inter.json"


def _item(codigo: str = "413761c3-fe91-4059-9388-def3773b945f", **extra) -> dict:
    """Um `CallbackCobranca` com os campos que a spec define."""
    return {"codigoSolicitacao": codigo, "seuNumero": "C891A9C414",
            "situacao": "RECEBIDO", "dataHoraSituacao": "2026-08-26T14:00:00Z",
            "valorTotalRecebido": "150.00", "origemRecebimento": "PIX",
            "nossoNumero": "2143876889", "txid": "214371851787740646000pp3oIB1Vy6RTZv",
            **extra}


def test_o_item_de_teste_so_usa_campos_da_spec():
    campos = set(json.loads(INVENTARIO.read_text(encoding="utf-8"))["callback"]["item_campos"])
    assert set(_item()) <= campos


def test_a_lista_do_inter_e_aceita_e_cada_item_vira_um_evento(client, webhook_aberto):
    r = client.post("/webhooks/inter", json=[_item("A"), _item("B", situacao="CANCELADO")])
    assert r.status_code == 200, r.text
    eventos = r.json()
    assert [e["id"] for e in eventos] == ["A", "B"]
    assert [e["status"] for e in eventos] == ["liquidado", "baixado"]


def test_o_valor_do_evento_e_o_valor_recebido(client, webhook_aberto):
    r = client.post("/webhooks/inter", json=[_item()])
    assert r.status_code == 200, r.text
    assert r.json()[0]["valor"] == "150.00"


def test_cada_item_e_entregue_ao_consumidor(client, webhook_aberto, monkeypatch):
    empurrados = []
    monkeypatch.setattr("app.routers.webhooks.forward_event",
                        lambda e, **kw: empurrados.append(e) or True)
    client.post("/webhooks/inter/sistemaA", json=[_item("A"), _item("B")])
    assert [e["id"] for e in empurrados] == ["A", "B"]


def test_a_reentrega_da_lista_nao_chega_duas_vezes(client, webhook_aberto, monkeypatch):
    """O Inter reentrega até 4 vezes. O dedup é por item: o consumidor não pode
    dar baixa duas vezes na mesma cobrança."""
    empurrados = []
    monkeypatch.setattr("app.routers.webhooks.forward_event",
                        lambda e, **kw: empurrados.append(e) or True)
    corpo = [_item("A"), _item("B")]
    client.post("/webhooks/inter/sistemaA", json=corpo)
    segunda = client.post("/webhooks/inter/sistemaA", json=corpo)
    assert [e["event"] for e in segunda.json()] == ["duplicado", "duplicado"]
    assert len(empurrados) == 2


def test_item_que_falha_libera_so_a_propria_marca(client, webhook_aberto, monkeypatch):
    """Se a entrega do segundo item quebra, a notificação responde erro e o
    banco reentrega. Na reentrega, o primeiro volta como duplicado e o segundo
    é processado — nem perdido, nem dobrado."""
    empurrados = []

    def entrega(e, **kw):
        if e["id"] == "B" and not empurrados.count("falhou"):
            empurrados.append("falhou")
            raise RuntimeError("consumidor fora do ar")
        empurrados.append(e["id"])
        return True

    monkeypatch.setattr("app.routers.webhooks.forward_event", entrega)
    from fastapi.testclient import TestClient

    from app.main import app
    sem_raise = TestClient(app, raise_server_exceptions=False)
    corpo = [_item("A"), _item("B")]
    assert sem_raise.post("/webhooks/inter/sistemaA", json=corpo).status_code == 500
    segunda = sem_raise.post("/webhooks/inter/sistemaA", json=corpo)
    assert segunda.status_code == 200, segunda.text
    assert [e["event"] for e in segunda.json()] == ["duplicado", "cobranca.atualizada"]
    assert empurrados == ["A", "falhou", "B"]


def test_a_lista_vazia_ou_com_item_que_nao_e_objeto_e_recusada(client, webhook_aberto):
    for corpo in ([], [_item(), "texto"], [{}]):
        r = client.post("/webhooks/inter", json=corpo)
        assert r.status_code == 422, (corpo, r.text)


def test_lista_continua_recusada_para_banco_que_manda_objeto(client, webhook_aberto):
    """C6 e Sicoob mandam objeto. Lista para eles é payload errado, e 422 diz
    ao banco que reentregar não adianta."""
    for banco in ("c6", "sicoob"):
        r = client.post(f"/webhooks/{banco}", json=[{"id": "X", "status": "PAID"}])
        assert r.status_code == 422, (banco, r.text)


def test_o_objeto_avulso_do_inter_continua_aceito(client, webhook_aberto):
    r = client.post("/webhooks/inter", json=_item())
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "liquidado" and r.json()["valor"] == "150.00"

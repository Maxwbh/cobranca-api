# Roteamento: o caminho é o que o chamador pede. `provider` ausente ou vazio
# segue o contrato antigo (offline, engine pyCobrança in-process).

CONTA_OFFLINE = {
    "agencia": "3073", "conta_corrente": "12345678", "convenio": "1234567",
    "carteira": "18", "cedente": "Empresa Teste LTDA",
    "documento_cedente": "11222333000181",
}
PAGADOR = {"nome": "Joao da Silva", "documento": "52998224725"}


# O caminho é do CHAMADOR. Até 12/2026 `<BANCO>_REGISTERED_READY` desligada
# trocava `on` por `off` calada: sem credencial, a chamada abaixo respondia 201
# com um boleto da engine, sem ter passado pelo banco.
import pytest


@pytest.mark.parametrize("flag", [None, "true", "false"])
@pytest.mark.parametrize("pedido", [{"provider": "on", "banco": "c6"},
                                    {"provider": "on", "banco": "sicoob"},
                                    {"provider": "c6"}])
def test_on_vai_ao_banco_e_nenhuma_variavel_rebaixa(client, cobranca_payload, monkeypatch,
                                                    flag, pedido):
    banco = pedido.get("banco", pedido["provider"])
    if flag is None:
        monkeypatch.delenv(f"{banco.upper()}_REGISTERED_READY", raising=False)
    else:
        monkeypatch.setenv(f"{banco.upper()}_REGISTERED_READY", flag)
    body = {"tenant_id": "tenant_sem_credencial", **pedido,
            "account_config": CONTA_OFFLINE,
            "cobranca": {**cobranca_payload, "pagador": PAGADOR}}
    r = client.post("/cobranca", json=body)
    # Sem credencial do banco: 424 dizendo o que falta — nunca 201 pela engine.
    assert r.status_code == 424, r.text


def test_off_vai_a_engine(client, cobranca_payload):
    body = {"tenant_id": "x", "provider": "off", "banco": "c6",
            "account_config": CONTA_OFFLINE,
            "cobranca": {**cobranca_payload, "pagador": PAGADOR}}
    r = client.post("/cobranca", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["status"] in ("registrado", "erro")


def test_provider_omitido_ou_vazio_vai_para_offline(client, cobranca_payload):
    # Contrato: provider ausente/"" roteia para o método antigo (offline/CNAB).
    body = {"tenant_id": "x", "account_config": {"bank": "banco_brasil", **CONTA_OFFLINE},
            "cobranca": {**cobranca_payload, "pagador": PAGADOR}}
    r = client.post("/cobranca", json=body)
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "registrado"

    body_vazio = {**body, "provider": ""}
    r2 = client.post("/cobranca", json=body_vazio)
    assert r2.status_code == 201
    assert r2.json()["status"] == "registrado"

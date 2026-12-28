# Os exemplos do Swagger de caminho (on/off) × ambiente (homologação/produção)
# são executados aqui, tal como publicados: o "Try it out" de quem testa a API
# tem de fazer o que a descrição do exemplo promete.
#
# A rede está bloqueada (conftest): no `on`, o `504` traz em `upstream.url` o
# endereço que a chamada tentou — é ele que prova o ambiente.
import pytest

from app.main import app

SANDBOX_C6 = "https://baas-api-sandbox.c6bank.info"
PRODUCAO_C6 = "https://baas-api.c6bank.info"


def _exemplos(caminho):
    spec = app.openapi()
    return spec["paths"][caminho]["post"]["requestBody"]["content"]["application/json"]["examples"]


@pytest.mark.parametrize("caminho", ["/cobranca", "/pix"])
def test_ha_exemplo_de_cada_combinacao(caminho):
    nomes = set(_exemplos(caminho))
    assert {"on_homologacao", "on_producao"} <= nomes
    assert any(n.startswith("off") for n in nomes), "falta o exemplo do caminho off"


@pytest.mark.parametrize("nome", sorted(_exemplos("/cobranca")))
def test_exemplo_de_cobranca_faz_o_que_promete(client, nome):
    r = client.post("/cobranca", json=_exemplos("/cobranca")[nome]["value"])
    corpo = r.json()
    if nome.startswith("off"):
        assert r.status_code == 201 and corpo["status"] == "registrado", corpo
        assert len(corpo["codigo_barras"]) == 44
    elif nome == "on_homologacao":
        assert corpo["upstream"]["url"].startswith(SANDBOX_C6), corpo
    elif nome == "on_producao":
        assert corpo["upstream"]["url"].startswith(PRODUCAO_C6), corpo
    elif nome == "on_token":
        assert r.status_code == 424, corpo  # sem token: diz o que falta
    else:
        pytest.fail(f"exemplo novo sem guarda: {nome}")


@pytest.mark.parametrize("nome", sorted(_exemplos("/pix")))
def test_exemplo_de_pix_faz_o_que_promete(client, nome):
    r = client.post("/pix", json=_exemplos("/pix")[nome]["value"])
    corpo = r.json()
    if nome == "on_homologacao":
        assert corpo["upstream"]["url"].startswith(SANDBOX_C6), corpo
    elif nome == "on_producao":
        assert corpo["upstream"]["url"].startswith(PRODUCAO_C6), corpo
    elif nome == "off_recusado":
        assert r.status_code == 422 and "só existe no caminho ON" in corpo["detail"]
    else:
        pytest.fail(f"exemplo novo sem guarda: {nome}")


def test_off_e_igual_nos_dois_ambientes(client):
    """O exemplo `off` com `"ambiente": "producao"` gera o MESMO boleto: a
    engine não chama banco."""
    corpo = _exemplos("/cobranca")["off_engine"]["value"]
    um = client.post("/cobranca", json=corpo).json()
    outro = client.post("/cobranca", json={**corpo, "credentials": {"ambiente": "producao"}}).json()
    assert um["codigo_barras"] == outro["codigo_barras"]

# Produção ou homologação é do CHAMADOR, na credencial; a API valida.
#
# Medido antes desta regra: sem variável nenhuma, Sicoob, Inter e Itaú chamavam
# a PRODUÇÃO; depois, uma variável do serviço (`AMBIENTE`) decidia por todos os
# consumidores de uma vez. Aqui se cobra que:
# - sem `ambiente` na credencial, é homologação (sandbox), em todo banco;
# - `ambiente=producao` na credencial vai à produção;
# - variável do serviço nenhuma muda o destino (`AMBIENTE`, `<BANCO>_BASE_URL`);
# - o Itaú, sem sandbox conhecido, é recusado em homologação com 422;
# - valor desconhecido é recusado, e não adivinhado;
# - offline não depende de ambiente: a engine não chama banco.
import base64
import json

import pytest

from app.core import ambiente
from app.core.vault import Vault
from app.registry import Banco, Provider, build_provider

SANDBOX = {"c6": "https://baas-api-sandbox.c6bank.info",
           "sicoob": "https://sandbox.sicoob.com.br/sicoob/sandbox",
           "inter": "https://cdpj-sandbox.partners.uatinter.co"}
PRODUCAO = {"c6": "https://baas-api.c6bank.info",
            "sicoob": "https://api.sicoob.com.br",
            "inter": "https://cdpj.partners.bancointer.com.br",
            "itau": "https://api.itau.com.br"}


class _Cofre(Vault):
    def __init__(self, creds):
        self.creds = creds

    def get_credentials(self, *a, **k):
        return dict(self.creds)


def _base(banco, creds):
    p = build_provider(provider=Provider.on, banco=Banco(banco), tenant_id="t",
                       account_config={}, vault=_Cofre(creds))
    return ambiente.endereco(banco, p.ambiente)[0]


@pytest.mark.parametrize("banco", sorted(SANDBOX))
def test_sem_ambiente_na_credencial_e_homologacao(banco):
    assert _base(banco, {"client_id": "x"}) == SANDBOX[banco]


@pytest.mark.parametrize("banco", sorted(PRODUCAO))
def test_credencial_de_producao_vai_a_producao(banco):
    assert _base(banco, {"client_id": "x", "ambiente": "producao"}) == PRODUCAO[banco]


@pytest.mark.parametrize("variavel,valor", [
    ("AMBIENTE", "producao"), ("C6_BASE_URL", "https://outro.exemplo"),
    ("C6_AUTH_URL", "https://outro.exemplo/auth")])
def test_variavel_do_servico_nao_muda_o_destino(monkeypatch, variavel, valor):
    monkeypatch.setenv(variavel, valor)
    assert ambiente.endereco("c6") == (SANDBOX["c6"], SANDBOX["c6"] + "/v1/auth")


@pytest.mark.parametrize("valor", ["producao", "produção", "PRD", "prod", "production"])
def test_grafias_de_producao(valor):
    assert ambiente.normalizar(valor) == "producao"


@pytest.mark.parametrize("valor", [None, "", "homologacao", "hml", "sandbox", "Homologação"])
def test_grafias_de_homologacao(valor):
    assert ambiente.normalizar(valor) == "homologacao"


def test_valor_desconhecido_e_recusado_e_nao_adivinhado():
    with pytest.raises(ambiente.AmbienteInvalido, match="homologacao' ou 'producao"):
        ambiente.normalizar("staging")


def test_itau_em_homologacao_e_recusado_antes_de_sair():
    with pytest.raises(ambiente.AmbienteSemSandbox, match="ambiente=producao"):
        _base("itau", {"client_id": "x"})


def test_itau_em_homologacao_responde_422_na_rota(client, monkeypatch):
    monkeypatch.setenv("VAULT__t__itau__client_id", "x")
    r = client.get("/cobranca/1", params={"tenant_id": "t", "provider": "on", "banco": "itau"})
    assert r.status_code == 422, r.text
    assert "sandbox" in r.json()["detail"]


def test_ambiente_invalido_na_credencial_do_header_responde_422(client):
    cab = base64.b64encode(json.dumps({"client_id": "x", "ambiente": "staging"}).encode()).decode()
    r = client.get("/cobranca/1", params={"tenant_id": "t", "provider": "on", "banco": "c6"},
                   headers={"X-Bank-Credentials": cab})
    assert r.status_code == 422, r.text


def test_carteira_do_c6_segue_o_ambiente_e_nao_variavel(monkeypatch):
    monkeypatch.setenv("C6_BILLING_SCHEME", "99")
    assert ambiente.carteira_c6() == "21"
    assert ambiente.carteira_c6("producao") == "15"


def test_cadastro_grava_e_devolve_o_ambiente(client):
    corpo = {"tenant_id": "e", "provider": "on", "banco": "sicoob",
             "credentials": {"client_id": "x"}}
    r = client.post("/credenciais", json=corpo)
    assert r.status_code == 201 and r.json()["ambiente"] == "homologacao"
    r = client.post("/credenciais", json={**corpo, "ambiente": "PRD"})
    assert r.json()["ambiente"] == "producao"
    token = r.json()["token"]
    assert client.get("/credenciais", headers={"Authorization": f"Bearer {token}"}
                      ).json()["ambiente"] == "producao"


def test_cadastro_recusa_ambiente_desconhecido_ou_divergente(client):
    base = {"tenant_id": "e", "provider": "on", "banco": "sicoob"}
    r = client.post("/credenciais", json={**base, "ambiente": "staging",
                                          "credentials": {"client_id": "x"}})
    assert r.status_code == 422
    r = client.post("/credenciais", json={**base, "ambiente": "producao",
                                          "credentials": {"client_id": "x",
                                                          "ambiente": "homologacao"}})
    assert r.status_code == 422 and "informe um só" in r.text


def test_catalogo_diz_onde_o_ambiente_e_decidido(client):
    b = client.get("/bancos").json()
    assert b["ambiente"]["campo"] == "credentials.ambiente"
    assert b["ambiente"]["padrao"] == "homologacao"
    itau = next(x for x in b["bancos"] if x["id"] == "itau")
    assert itau["enderecos"] == {"homologacao": None, "producao": PRODUCAO["itau"]}


def test_offline_nao_depende_de_ambiente(client):
    """A engine roda dentro do serviço e não chama banco: o mesmo pedido dá o
    mesmo boleto em qualquer ambiente declarado."""
    conta = {"agencia": "3073", "conta_corrente": "12345678", "convenio": "1234567",
             "carteira": "18", "cedente": "Empresa Teste LTDA",
             "documento_cedente": "11222333000181"}
    corpo = {"tenant_id": "x", "provider": "off", "banco": "banco_brasil",
             "account_config": conta,
             "cobranca": {"valor": 150.0, "vencimento": "2027-12-30", "nosso_numero": "1",
                          "pagador": {"nome": "J", "documento": "52998224725"}}}
    um = client.post("/cobranca", json=corpo).json()
    outro = client.post("/cobranca", json={**corpo, "credentials": {"ambiente": "producao"}}).json()
    assert um["status"] == "registrado", um
    assert um["codigo_barras"] == outro["codigo_barras"]


def test_itau_de_homologacao_e_recusado_no_cadastro(client):
    """Antes, o cadastro respondia 201 e TODA chamada com o token era 422 depois."""
    corpo = {"tenant_id": "e", "provider": "on", "banco": "itau",
             "credentials": {"client_id": "x"}}
    r = client.post("/credenciais", json=corpo)
    assert r.status_code == 422 and "ambiente=producao" in r.text, r.text
    r = client.post("/credenciais", json={**corpo, "ambiente": "producao"})
    assert r.status_code == 201 and r.json()["ambiente"] == "producao"


@pytest.mark.parametrize("pedido,parametros", [
    ({"credentials": {"client_id": "x", "ambiente": "staging"}}, "c6"),
    ({"credentials": {"client_id": "x"}}, "itau"),
])
def test_erro_de_ambiente_sai_inteiro_em_espanhol(client, pedido, parametros):
    cab = base64.b64encode(json.dumps(pedido["credentials"]).encode()).decode()
    r = client.get("/cobranca/1", params={"tenant_id": "t", "provider": "on", "banco": parametros},
                   headers={"X-Bank-Credentials": cab, "Accept-Language": "es"})
    assert r.status_code == 422
    detalhe = r.json()["detail"]
    for palavra in ("não", "credencial é", "homologação", "chamada", "produção"):
        assert palavra not in detalhe, detalhe


def test_os_exemplos_do_swagger_do_cadastro_sao_o_que_a_api_responde(client):
    """Os 422 publicados no Swagger do `POST /credenciais` são texto real: um
    exemplo que diverge da resposta ensina a tratar um erro que não vem."""
    from app.routers.credenciais import _EXEMPLOS_CADASTRO, _RECUSAS_DE_AMBIENTE
    from tests.test_certificado import CN_PRODUCAO, _par

    for exemplo in _EXEMPLOS_CADASTRO.values():
        assert client.post("/credenciais", json=exemplo["value"]).status_code == 201
    cert, chave = _par(CN_PRODUCAO)
    base = {"tenant_id": "t", "provider": "on", "banco": "c6"}
    pedidos = {
        "itau_sem_producao": {**base, "banco": "itau", "credentials": {"client_id": "a"}},
        "ambiente_invalido": {**base, "ambiente": "staging", "credentials": {"client_id": "a"}},
        "ambiente_divergente": {**base, "ambiente": "producao",
                                "credentials": {"client_id": "a", "ambiente": "homologacao"}},
        "certificado_do_outro_ambiente": {**base, "credentials": {
            "client_id": "a", "client_secret": "b", "cert_pem": cert, "key_pem": chave}},
    }
    assert set(pedidos) == set(_RECUSAS_DE_AMBIENTE)
    for nome, corpo in pedidos.items():
        r = client.post("/credenciais", json=corpo)
        assert r.status_code == 422, (nome, r.text)
        esperado = _RECUSAS_DE_AMBIENTE[nome]["value"]["detail"]
        obtido = r.json()["detail"]
        if isinstance(esperado, str):
            assert obtido == esperado, nome
        else:
            assert obtido[0]["msg"] == esperado[0]["msg"], nome

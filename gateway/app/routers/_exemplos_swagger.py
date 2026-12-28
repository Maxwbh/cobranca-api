# Exemplos do Swagger para testar caminho (on/off) × ambiente (homologação/produção).
#
# Cada exemplo é EXECUTÁVEL e um guarda o executa (tests/test_exemplos_swagger_ambiente.py):
# - `off`: a engine registra o boleto sem credencial nem rede — o "Try it out"
#   responde 201 com linha digitável na hora;
# - `on`: o destino é o que o `ambiente` da credencial diz. Com as credenciais
#   de exemplo, o banco recusa a autenticação; troque pelas suas.
from __future__ import annotations

_CREDENCIAIS = {"client_id": "seu-client-id", "client_secret": "seu-client-secret",
                "cert_pem": "<certificado do ambiente>", "key_pem": "<chave privada>"}

_COBRANCA = {"valor": "150.00", "vencimento": "2027-01-10", "nosso_numero": "123",
             "seu_numero": "PED-1",
             "pagador": {"nome": "Joao da Silva", "documento": "52998224725"}}

_CONTA = {"agencia": "3073", "conta_corrente": "12345678", "convenio": "1234567",
          "carteira": "18", "cedente": "Empresa Exemplo LTDA",
          "documento_cedente": "11222333000181"}

_AVISO_ON = (" As credenciais são de exemplo: o banco recusa a autenticação (`424`). "
             "Troque pelas suas, ou apague `credentials` e mande o token no "
             "`Authorization`.")

COBRANCA = {
    "off_engine": {
        "summary": "OFF — engine, sem banco (responde na hora)",
        "description": "A engine registra o boleto no próprio serviço: sem credencial, sem "
                       "rede e sem ambiente — produção e homologação geram o mesmo boleto.",
        "value": {"tenant_id": "empresa_123", "provider": "off", "banco": "banco_brasil",
                  "account_config": _CONTA, "cobranca": _COBRANCA},
    },
    "off_c6": {
        "summary": "OFF — o mesmo banco do ON (C6), pela engine",
        "description": "Trocar de caminho é trocar o `provider`: o `banco` fica.",
        "value": {"tenant_id": "empresa_123", "provider": "off", "banco": "c6",
                  "account_config": {**_CONTA, "carteira": "10"}, "cobranca": _COBRANCA},
    },
    "on_homologacao": {
        "summary": "ON — homologação (sandbox do banco)",
        "description": "`\"ambiente\": \"homologacao\"` dentro de `credentials` (é também o "
                       "padrão, sem ele): a chamada vai ao sandbox do C6." + _AVISO_ON,
        "value": {"tenant_id": "empresa_123", "provider": "on", "banco": "c6",
                  "credentials": {**_CREDENCIAIS, "ambiente": "homologacao"},
                  "cobranca": _COBRANCA},
    },
    "on_producao": {
        "summary": "ON — produção do banco",
        "description": "`\"ambiente\": \"producao\"` dentro de `credentials`: a chamada vai à "
                       "produção do C6 e, com credencial real, registra um boleto de verdade."
                       + _AVISO_ON,
        "value": {"tenant_id": "empresa_123", "provider": "on", "banco": "c6",
                  "credentials": {**_CREDENCIAIS, "ambiente": "producao"},
                  "cobranca": _COBRANCA},
    },
    "on_token": {
        "summary": "ON — com o token do POST /credenciais",
        "description": "Sem `credentials`: o token `bapi_` no `Authorization` traz a credencial "
                       "E o ambiente gravados no cadastro. Sem token, `424`.",
        "value": {"tenant_id": "empresa_123", "provider": "on", "banco": "c6",
                  "cobranca": _COBRANCA},
    },
}

_PIX = {"valor": "10.00", "chave": "chave-pix-do-recebedor"}

PIX = {
    "on_homologacao": {
        "summary": "ON — homologação (sandbox do banco)",
        "description": "Pix só existe no caminho `on`. `\"ambiente\": \"homologacao\"` (ou "
                       "nenhum): a chamada vai ao sandbox do C6." + _AVISO_ON,
        "value": {"tenant_id": "empresa_123", "provider": "on", "banco": "c6",
                  "credentials": {**_CREDENCIAIS, "ambiente": "homologacao"}, "pix": _PIX},
    },
    "on_producao": {
        "summary": "ON — produção do banco",
        "description": "`\"ambiente\": \"producao\"`: a chamada vai à produção do C6."
                       + _AVISO_ON,
        "value": {"tenant_id": "empresa_123", "provider": "on", "banco": "c6",
                  "credentials": {**_CREDENCIAIS, "ambiente": "producao"}, "pix": _PIX},
    },
    "off_recusado": {
        "summary": "OFF — recusado (Pix só existe no ON)",
        "description": "A engine não cria Pix: `provider=off` responde `422` dizendo isso.",
        "value": {"tenant_id": "empresa_123", "provider": "off", "banco": "c6", "pix": _PIX},
    },
}

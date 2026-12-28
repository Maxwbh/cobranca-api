---
title: "Produção e homologação: como montar cada ambiente na Cobranca-API"
description: "Como chamar a API em homologação (sandbox) e em produção: o ambiente vai na credencial, o caminho no provider, e a instalação não decide nenhum dos dois."
---

# Produção e homologação — como montar cada ambiente

**Quem chama decide tudo.** A mesma instalação atende um consumidor em produção
e outro em homologação ao mesmo tempo, porque nada disso fica na configuração
do serviço:

| Eixo | Onde vai | Sem informar |
|---|---|---|
| **Caminho** | `provider`: `on` (API do banco) ou `off` (engine pyCobrança) | `provider` ausente: `off` |
| **Ambiente** | `ambiente` da credencial: `homologacao` ou `producao` | homologação (sandbox) |

O **ambiente só existe no caminho `on`**. No `off` a engine roda dentro do
serviço e não chama banco nenhum: produção e homologação geram o mesmo boleto.
O que torna um boleto offline "de verdade" são os dados do convênio no
`account_config` — pago, o dinheiro entra na conta indicada.

## Homologação

### 1. Cadastre a credencial do sandbox

Sem `ambiente`, é homologação; informá-lo deixa a intenção escrita.

```bash
curl -X POST http://localhost:8000/credenciais \
  -H 'Content-Type: application/json' \
  -d '{
    "tenant_id": "empresa_123",
    "provider": "on", "banco": "c6",
    "ambiente": "homologacao",
    "credentials": {
      "client_id": "...", "client_secret": "...",
      "cert_pem": "...", "key_pem": "..."
    }
  }'
# 201 → {"token": "bapi_...", "tenant_id": "empresa_123", "provider": "on",
#        "banco": "c6", "ambiente": "homologacao", "certificado": {...}}
```

O token aparece **uma vez só**. Guarde-o.

### 2. Confira para onde ele aponta

```bash
curl http://localhost:8000/credenciais -H 'Authorization: Bearer bapi_...'
# → {"token": "bapi_********", ..., "ambiente": "homologacao",
#    "certificado": {"host": "baas-api-sandbox.c6bank.info",
#                    "base_em_uso": "https://baas-api-sandbox.c6bank.info",
#                    "ambiente_confere": true, ...}}
```

`GET /bancos` → `enderecos` diz o endereço de cada banco nos dois ambientes.

### 3. Chame com o token

```bash
curl -X POST http://localhost:8000/cobranca \
  -H 'Authorization: Bearer bapi_...' -H 'Content-Type: application/json' \
  -d '{"tenant_id": "empresa_123", "provider": "on", "banco": "c6",
       "cobranca": {"valor": "150.00", "vencimento": "2027-01-10", "seu_numero": "P1",
                    "pagador": {"nome": "Joao", "documento": "52998224725"}}}'
```

## Produção

Credencial de produção é **outra credencial**: outro `client_id`, outro
certificado. Cadastre-a com `"ambiente": "producao"` e use o token novo:

```bash
curl -X POST http://localhost:8000/credenciais \
  -H 'Content-Type: application/json' \
  -d '{
    "tenant_id": "empresa_123",
    "provider": "on", "banco": "c6",
    "ambiente": "producao",
    "credentials": {"client_id": "...", "client_secret": "...",
                    "cert_pem": "...", "key_pem": "..."}
  }'
# 201 → {..., "ambiente": "producao", "certificado": {"ambiente_confere": true, ...}}
```

Para usar homologação e produção ao mesmo tempo, guarde **um token por
ambiente** e escolha o token na chamada. O `tenant_id` pode ser o mesmo nos dois.

### Para onde cada credencial chama (medido)

Medido com a rede bloqueada: o `upstream.url` do `504` é o primeiro endereço
que a chamada tentou.

| Banco | Credencial sem `ambiente` (homologação) | `"ambiente": "producao"` |
|---|---|---|
| C6 | `https://baas-api-sandbox.c6bank.info/v1/auth` | `https://baas-api.c6bank.info/v1/auth` |
| Sicoob | `https://sandbox.sicoob.com.br/sicoob/sandbox/…` | `https://api.sicoob.com.br/…` |
| Inter | `https://cdpj-sandbox.partners.uatinter.co/oauth/v2/token` | `https://cdpj.partners.bancointer.com.br/oauth/v2/token` |
| Itaú | **recusado** com `422`: não há sandbox conhecido | `https://sts.itau.com.br/api/oauth/token` |

## O que muda por banco

| Banco | Homologação | Produção |
|---|---|---|
| **C6** | `client_id`, `client_secret` e o certificado do sandbox (CN com `baas-api-sandbox`). Sandbox de seg. a sex., 7h–23h. Carteira padrão **21** | Certificado de produção (CN com `baas-api`). Carteira padrão **15**; outra vai em `account_config.billing_scheme` |
| **Sicoob** | `client_id` e o `access_token` estático do portal, sem mTLS. É mock de schema: responde dado válido sem relação com o enviado | `client_id`, `client_secret` e o certificado (`pfx_base64`), com OAuth. Sem `access_token`: quando ele vem, a API usa o token estático em qualquer ambiente |
| **Inter** | `client_id`, `client_secret` e o certificado do sandbox, que vale **30 dias** | `client_id`, `client_secret` e o certificado de produção (um ano) |
| **Itaú** | Não há: o cadastro e a chamada são recusados com `422` | `client_id`, `client_secret` e o certificado dinâmico. O `on` ainda é esqueleto (contrato não confirmado); para emitir o 341 hoje, use `provider=off` |

O esquema exato de credencial de cada banco sai em `GET /bancos` → `credentials`.

## Sem token: credencial no pedido

Quem não quer guardar nada no servidor manda a credencial em cada chamada, e o
ambiente vai junto, dentro dela:

```jsonc
// corpo dos POSTs
{"tenant_id": "empresa_123", "provider": "on", "banco": "c6",
 "credentials": {"client_id": "...", "client_secret": "...", "ambiente": "producao"},
 "cobranca": {...}}
```

Em `GET` e `DELETE`, o mesmo JSON em base64 no header `X-Bank-Credentials`.
No cofre do servidor, `VAULT__<tenant>__<banco>__ambiente=producao`.

## O que a API recusa

| Situação | Resposta |
|---|---|
| `ambiente` com valor desconhecido (`"staging"`) | `422` — aceitos: `homologacao`/`hml`/`sandbox` e `producao`/`prd`/`prod`/`production` |
| `ambiente` no campo diferente do que está dentro de `credentials` | `422` — informe um só |
| Certificado cujo host no CN é do outro ambiente | `422` no `POST /credenciais`, antes de qualquer ida ao banco |
| Itaú sem `"ambiente": "producao"` | `422` no cadastro e na chamada |
| `provider=on` sem credencial | `424` dizendo o que falta — nunca um boleto da engine no lugar |

## Migrando de antes de 12/2026

Até 12/2026, quem decidia era a instalação: a variável `AMBIENTE` escolhia
produção ou sandbox para todos, e `<BANCO>_REGISTERED_READY` desligada trocava
`on` por `off` calada. Nenhuma das duas é lida mais.

- **Tokens cadastrados antes não têm `ambiente`, então valem homologação.**
  Recadastre as credenciais de produção com `"ambiente": "producao"` e troque o
  token no sistema consumidor. `GET /credenciais` mostra o ambiente de cada token.
- Quem chamava `on` contando com a queda para a engine passa a ir ao banco. Para
  o boleto da engine, peça `provider=off`.

Problemas comuns: [troubleshooting — produção ou homologação](troubleshooting.md).

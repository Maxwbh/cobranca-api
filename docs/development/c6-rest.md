# C6 Bank — Integração REST (boleto, Pix, conciliação)

> Implementada no gateway Python (`gateway`).
> **Chamada:** `provider=on&banco=c6` — `provider` é o **caminho** (`on`/`off`) e
> `banco` a instituição. O `provider=c6` segue valendo como apelido legado até a
> 4.0.0, e é a forma que aparece nos exemplos antigos deste documento.
> Integração irmã: [sicoob-rest.md](./sicoob-rest.md) — o Pix compartilha o
> mesmo código BACEN (`app/providers/bacen_pix.py`).
> Specs oficiais: seção [Onde baixar a documentação oficial](#onde-baixar-a-documentação-oficial).

## Onde baixar a documentação oficial

> As specs e documentos do C6 **não são versionados aqui** (são material oficial,
> baixável no portal e sujeito a atualização pelo banco). Baixe direto na fonte.

**Portal:** https://developers.c6bank.com.br/ · **Erros:** https://developers.c6bank.com.br/apis/errors

### APIs (OpenAPI / referência)

| Documento | Baixar em |
|---|---|
| Autenticação (mTLS + OAuth) | https://developers.c6bank.com.br/apis/auth |
| Boleto bancário (`/v1/bank_slips`) | https://developers.c6bank.com.br/apis/bankslip |
| Pix (BACEN — `/v2/pix`) | https://developers.c6bank.com.br/apis/pix |
| Bolepix (boleto híbrido — `/v2/bank_slips`) | https://developers.c6bank.com.br/apis/bolepix |
| Pix Automático (`/rec`, `/solicrec`, `/cobr`) | https://developers.c6bank.com.br/apis/pix-automatico |
| Notificações / Webhooks (`/v1/webhooks`) | https://developers.c6bank.com.br/apis/notifications |
| Transações e Recebíveis — C6 Pay (`/v1/c6pay/statement`) | https://developers.c6bank.com.br/apis/c6pay-statements |
| Extrato (`/v1/statement`) | https://developers.c6bank.com.br/apis/statement |
| Checkout — cartão/Pix (`/v1/checkouts`) | https://developers.c6bank.com.br/apis/checkout |
| Agendamento de Pagamentos / DDA | https://developers.c6bank.com.br/apis/schedule-payments |

### Homologação e outros

| Documento | Baixar em |
|---|---|
| **Roteiro de Testes — C6 Developers v3.0** (`.docx`) | https://developers.c6bank.com.br/get-started (etapa 4) · [link direto](https://developers.c6bank.com.br/test-scripts/Roteiro%20de%20Testes%20-%20C6%20Developers%20v3.0.docx) |
| Release Notes | https://developers.c6bank.com.br/ (seção *Release Notes*) |
| Layout CNAB 400 (cobrança) | Portal C6 / gerente da conta (documento de cobrança registrada) |

### Como a integração usa essas specs

O mapeamento contrato-a-contrato (extraído destas specs e **validado no sandbox**)
está documentado em [`../c6-rest.md`](./c6-rest.md). Sequência de integração:
`autenticação → boleto/pix → bolepix → conciliação (C6 Pay) → notificações`.

## Serviços do banco × Cobranca-API (catálogo completo)

> Legenda: ✅ disponível na Cobranca-API · 🔜 planejado (roadmap) · ⛔ sem previsão / fora de escopo do produto (cobrança).

| ID | Serviço no portal C6 | O que faz | Status | Uso na Cobranca-API |
|---|---|---|:---:|---|
| C6-S01 | Autenticação (mTLS + OAuth) | Token de acesso às APIs | ✅ | Interno (`OAuthMtlsClient`) — transparente p/ o consumidor |
| C6-S02 | Boleto Bancário (`/v1/bank_slips`) | Emitir/consultar/alterar/baixar boleto registrado + PDF | ✅ | `POST/GET/PUT/DELETE /cobranca`, `GET /cobranca/{id}/pdf` |
| C6-S03 | Pix (BACEN `/v2/pix`) | Cob imediata, cobv, lote, revisão, Pix recebidos, devoluções, webhook por chave | ✅ | `/pix/*`, `/config/webhook-pix` |
| C6-S04 | Bolepix (`/v2/bank_slips`) | Boleto híbrido com QR Pix EVP | ✅ | `/bolepix/*` |
| C6-S05 | Pix Automático (`/rec`, `/solicrec`, `/cobr`) | Débito recorrente via Pix | ✅ | `/pix-automatico/*` (agendamento no produto consumidor) |
| C6-S06 | Notificações / Webhooks (`/v1/webhooks`) | Avisos de pagamento/baixa de boleto | ✅ | `/config/webhook-banco` (config) + `POST /webhooks/c6[/{tenant}]` (entrada) |
| C6-S07 | Extrato (`/v1/statement`) | Movimentações da conta PJ | ✅ | `GET /extrato` |
| C6-S08 | Transações e Recebíveis — C6 Pay | Extrato da adquirência (cartão) | ✅ | `GET /conciliacao/recebiveis\|transacoes` |
| C6-S09 | Checkout (cartão/Pix) | Página de pagamento hospedada | ✅ | `POST/GET/DELETE /checkout` — **modo link apenas**; transparente e `save_card` recusados no schema |
| C6-S10 | Agendamento de Pagamentos / DDA | Pagar contas/boletos (saída de dinheiro) | ⛔ | Fora de escopo — o produto é **cobrança** (entrada), não pagamento |

## Roteamento de provider

| `provider` no request | Caminho |
|---|---|
| `c6` | API REST do C6 (mTLS + OAuth) |
| vazio / omitido / `pycobranca` | engine pyCobrança (CNAB offline, in-process) |

- **Boleto** tem os dois modos, e quem escolhe é o `provider`: `on` (ou `c6`)
  vai sempre à API do C6 — sem credencial, `424` —, `off` vai à engine. Até
  12/2026 `C6_REGISTERED_READY` desligada fazia `provider=c6` cair no CNAB
  calado; a variável não é lida mais.
- **Pix dinâmico** e **conciliação** só existem no REST → `provider=pycobranca`
  nessas rotas responde **422**.

## ⏰ Janela de disponibilidade do sandbox (trava de horário)

> O **sandbox do C6 opera em janela de horário**. Fora dela, o `POST /v1/auth`
> responde **403 Forbidden** — não é credencial inválida nem erro da API.

Como isso aparece na Cobranca-API:

| Camada | Comportamento fora da janela |
|---|---|
| Gateway | `424` com `upstream.status: 403` e a URL do banco (nunca 500) |
| Regressão Postman | Pastas do C6 (cobrança REST, Pix, Bolepix, Pix Automático, extrato, conciliação) tolerando `424` — ver `postman/README.md` |
| Caminho offline (`/api/*`, jobs, CNAB) | **Não afetado** — não depende do banco |

**Ao validar**: rode a regressão dentro da janela de atendimento do sandbox;
fora dela, o resultado esperado é `424` nas rotas online. Confirme o horário
vigente com o time do C6 (varia por ambiente e pode mudar sem aviso).

## Autenticação no banco (mTLS + OAuth)

- **mTLS obrigatório** (certificado do portal, PKCS12) + OAuth
  `client_credentials` em `POST /v1/auth`.
- Sandbox: `https://baas-api-sandbox.c6bank.info` — **seg–sex, 7h–23h**.
- Produção: `https://baas-api.c6bank.info` (exige conta PJ homologada; MEI não).

## Superfície (C6 → gateway)

| Operação | C6 | Endpoint do gateway |
|---|---|---|
| Emitir boleto | `POST /v1/bank_slips/` | `POST /cobranca` |
| Consultar boleto | `GET /v1/bank_slips/{id}` | `GET /cobranca/{id}` |
| PDF do boleto | `GET /{id}` (`base64_pdf_file`) | `GET /cobranca/{id}/pdf` |
| Cancelar boleto | `PUT /v1/bank_slips/{id}/cancel` (204) | `DELETE /cobranca/{id}` |
| Pix cob imediata | `POST /v2/pix/cob` · `PUT /cob/{txid}` | `POST /pix` (txid opcional) |
| Pix cobv (vencimento) | `PUT /v2/pix/cobv/{txid}` | `POST /pix` (com `data_vencimento`) |
| Consultar Pix | `GET /v2/pix/cob{v}/{txid}` | `GET /pix/{txid}[?vencimento=true]` |
| Revisar Pix | `PATCH /v2/pix/cob{v}/{txid}` | `PATCH /pix/{txid}` |
| Listar Pix | `GET /v2/pix/cob{v}?inicio&fim` | `GET /pix` |
| Lote de cobv | `PUT/PATCH/GET /v2/pix/lotecobv/{id}` | `/pix/lote/{id}`, `/pix/lotes` |
| Bolepix (híbrido) | `/v2/bank_slips` (ext_ref 26 chars, Pix EVP) | `POST/GET/DELETE /bolepix` |
| Extrato PJ | `GET /v1/statement/` | `GET /extrato` |
| Alterar boleto | `PUT /v1/bank_slips/{id}` | `PUT /cobranca/{id}` |
| Webhook no banco | `POST/GET/DELETE /v1/webhooks/` | `/config/webhook-banco` |
| Recebíveis | `GET /v1/c6pay/statement/receivables` | `GET /conciliacao/recebiveis` |
| Transações | `GET /v1/c6pay/statement/transactions` | `GET /conciliacao/transacoes` |
| Criar link de pagamento | `POST /v1/checkouts/` | `POST /checkout` |
| Consultar link | `GET /v1/checkouts/{id}` | `GET /checkout/{id}` |
| Cancelar link | `PUT /v1/checkouts/{id}/cancel` | `DELETE /checkout/{id}` |
| Notificações (status) | webhook do banco | `POST /webhooks/c6[/{tenant}]` |

## Pix Automático, recebidos e webhook por chave (BACEN, compartilhado)

Implementados no dialeto BACEN compartilhado (`bacen_pix.py`) — valem para C6 e
Sicoob: **Pix Automático** (`/pix-automatico/*`: rec, solicrec, locrec, cobr,
retentativa, webhookrec/cobr — o agendamento de cada cobrança fica no produto
consumidor), **Pix recebidos** (`/pix/recebidos`, devoluções) e **webhook por
chave** (`/config/webhook-pix`).

## Particularidades do banco — mapeamentos

**Boleto** (`bank_slip_create_request`): `seu_numero → external_reference_id`
(`^[a-zA-Z0-9]{1,10}$`, único), `valor → amount`, `vencimento → due_date`,
`nosso_numero → our_number` (`^\d{1,10}$`), `pagador → payer{name, tax_id,
address{street, number, city, state, zip_code}}` (endereço obrigatório),
`multa/juros/desconto → fine/interest/discount`. Carteira via `billing_scheme`:
**21 = homologação, 15 = produção**, pelo `ambiente` da credencial (`account_config.billing_scheme` escolhe outra).

**Status boleto**: `CREATED→registrado`, `PAID→liquidado`, `CANCELLED→baixado`.
**Status Pix (BACEN)**: `ATIVA→registrado`, `CONCLUIDA→liquidado`,
`REMOVIDA_*→baixado`.

**Checkout** (`/v1/checkouts/`): `valor → amount`, `parcelas → installments`,
`juros_por → interest_type` (`loja→BY_SELLER`, `emissor→BY_ISSUER`),
`parcelas_fixas → fixed_installments`, `autenticacao → authenticate`,
`pix: true → payment.pix{key: AUTO}` (o QR sai do banco).

`BY_SELLER` — o default — significa que **o pagador vê `valor / parcelas` sem
acréscimo e o juro sai do repasse ao lojista**. Isto é o que faz o `amount` do
checkout **não bater** com o crédito no extrato: a diferença é o juro absorvido
mais o MDR, e nenhum dos dois vem pela API (são contratuais com o banco).

`installments` é repassado **como veio**: não há teto nosso, e **valor mínimo de
parcela não existe nesta API** — é política comercial da loja, resolvida por
quem chama antes do POST. Recusa do banco volta como `422` com o corpo dele em
`upstream`, e o ajuste é reenviar com outra configuração.

> **Não medido, e não bloqueia:** o teto de parcelas do C6 e se ele impõe
> parcela mínima própria não constam do portal que consultamos. Não são
> pendência de homologação — o desenho já os cobre: repassamos o número e o
> banco recusa o que não aceitar, com o motivo dele em `upstream`. Saber os
> valores só pouparia uma ida ao banco; não muda o contrato nem o código.

## Autenticação da API (token `bapi_`)

Cada banco tem seu **próprio esquema** de credenciais, mas o mecanismo da API é
o mesmo: `POST /credenciais` recebe os parâmetros deste banco, armazena cifrado
(zero-knowledge) e devolve o token `bapi_`; as demais chamadas validam pelo
`Authorization: Bearer bapi_...`. Esquema vigente por banco: `GET /bancos`.

## Credenciais — token (recomendado), no request, ou cofre (fallback)

**1. Tokenização (recomendado)** — cadastre uma vez, use o token:

```
POST /credenciais  {tenant_id, provider, credentials}
  → 201 {"token": "bapi_..."}        # exibido UMA única vez

# demais rotas:
Authorization: Bearer bapi_...

DELETE /credenciais  (com o Bearer)  # revogação imediata
```

Zero-knowledge: as credenciais ficam cifradas (AES-256-GCM) com chave
**derivada do próprio token** (HKDF-SHA256) — o servidor guarda só o SHA-256
do token para lookup e **não consegue decifrar sozinho**; um vazamento do
banco entrega blobs inúteis. Backend: **Postgres/Supabase** se
`SUPABASE_DB_URL` (ou `DATABASE_URL`) estiver no ambiente; senão **SQLite**
local (`CREDENTIAL_DB_PATH`, default `credentials.db`). No Render Free o disco
é efêmero — após um deploy o token retorna 401 e o consumidor recadastra
(1 chamada). Token de outro tenant/provider → 403.

**Supabase — schema próprio, fora do `public`:** a tabela vive em
`boleto_api.credential_tokens` (schema criado automaticamente; nome via
`CREDENTIAL_DB_SCHEMA`). O `public` do Supabase é exposto pela API
auto-gerada (PostgREST) — o schema dedicado mantém as credenciais **fora
dessa superfície**. Não adicione `boleto_api` aos "Exposed schemas" do
PostgREST (Settings → API) e ele fica acessível apenas pela connection
string do banco.

**2. Credenciais no request** (stateless, nada armazenado):

- **POSTs** (`/cobranca`, `/pix`, `/carne`): campo `credentials` no corpo —
  `{"client_id", "client_secret", "pfx_base64", "pfx_password"}`.
- **GET/DELETE** (`/cobranca/{id}`, `/pix/{txid}`, `/conciliacao/*`): header
  `X-Bank-Credentials` com o mesmo JSON codificado em base64.

**3. Cofre no ambiente (fallback)** — usado só quando o request não traz nem
Bearer nem `credentials`:

```
VAULT__<tenant>__c6__client_id
VAULT__<tenant>__c6__client_secret
VAULT__<tenant>__c6__pfx_base64      # certificado mTLS (PKCS12 em base64)
VAULT__<tenant>__c6__pfx_password
```

Chave Pix por conta em `account_config.chave_pix` (ou por cobrança em
`pix.chave`).

## Webhook

O C6 chama a URL cadastrada a cada mudança de status. Cadastre com token:
`https://…/webhooks/c6/<tenant>?token=<segredo>` e configure
`WEBHOOK_TOKEN__C6=<segredo>` (validação em tempo constante). **Sem a env a rota
recusa com `401`** — o C6 não documenta assinatura no payload, então o token de
rota é a única prova de origem que existe, e aceitar sem ela deixava qualquer um
forjar um `liquidado`.

O evento normalizado é encaminhado ao consumidor dono do tenant com HMAC
(`X-Signature`), como nos demais bancos. Antes de propagar `liquidado`, o
gateway reconsulta `/v1/bank_slips/{id}` (ou `/v1/checkouts/{id}`) e a resposta
do banco prevalece — ver `confirmado` no `WebhookEvent`.

## Ambiente / envs

O ambiente é da **credencial**, não do serviço: `"ambiente": "producao"` no
`POST /credenciais` (ou dentro de `credentials`) chama `baas-api.c6bank.info`
com carteira 15; sem ele, homologação — `baas-api-sandbox.c6bank.info`,
carteira 21. Um certificado com CN do outro ambiente é recusado no cadastro
(`422`). Até 12/2026 eram variáveis do serviço (`AMBIENTE`, `C6_BASE_URL`,
`C6_AUTH_URL`, `C6_BILLING_SCHEME`, `C6_REGISTERED_READY`), uma decisão para
todos os consumidores; nenhuma é lida mais.

| Env | Default | Uso |
|---|---|---|
| `C6_PARTNER_NAME` / `C6_PARTNER_VERSION` | `boleto-api` / — | headers `partner-software-*` |
| `WEBHOOK_TOKEN__C6` | — | token do webhook de entrada — **obrigatório**, sem ele a rota responde `401` |

## Testes

Mock — interceptam `OAuthMtlsClient.request` e rodam no `pytest` de sempre, sem
credencial:

| Arquivo | O que cobre |
|---|---|
| `tests/test_c6_hml.py` (14) | As operações do **roteiro de homologação v3.0**: alterar boleto, Pix (txid via PUT, PATCH de revisão, cobv, listas, lote), extrato, webhook, Bolepix (criar/consultar/PDF/cancelar + as duas recusas por endereço) e o `409` de CIP com re-tentativa |
| `tests/test_c6_checkout.py` (30) | **Checkout**: payload, os 10 status do spec, capacidade por provider, e a recusa de `save_card`/transparente/captura |
| `tests/test_pix_c6.py` (8) | Dialeto BACEN pelo provider C6 |
| `tests/test_webhooks.py` (9) · `test_webhook_banco.py` | Recepção, autenticidade e cadastro do webhook no banco |
| `tests/test_errors.py` (10) | Tradução do erro do banco em `4xx`/`5xx` |
| `tests/test_cobranca_c6.py` (3) · `test_conciliacao_c6.py` (3) | Boleto e recebíveis/transações |

### E2E contra o sandbox real

`tests/test_sandbox_c6.py` — roda só com `C6_SANDBOX_CLIENT_ID` /
`C6_SANDBOX_CLIENT_SECRET` (+ `C6_SANDBOX_PFX_*`, `C6_SANDBOX_CHAVE_PIX`) no
ambiente e dentro da janela do sandbox. São **dois fluxos**, não mais:

```
test_sandbox_emitir_consultar_cancelar_boleto
test_sandbox_pix_cob_imediata
```

## Homologação — o que foi validado, e como

São duas coisas diferentes, e convém não lê-las como uma.

### Roteiro v3.0 — manual, snapshot registrado na 2.1.0 (2026-07-31)

Executado **uma vez** contra o sandbox real. **Nada re-verifica esta lista
automaticamente**: o e2e acima cobre dois destes fluxos; o restante vale como
registro do que passou naquela data, não como garantia de hoje.

- Boleto: emitir (simples/juros+multa/desconto), alterar, consultar, PDF e
  cancelar — o **registro é assíncrono (CIP)**: cancelamentos no intervalo
  respondem 400/422; o provider re-tenta (`C6_CIP_RETRIES`/`C6_CIP_WAIT_SECONDS`)
  e devolve **409** se seguir pendente.
- Pix: cob (com/sem txid), cobv, PATCH de revisão, consultas e listas —
  ✔ confirmado: `pixCopiaECola` **vem no corpo** da resposta.
- Bolepix: criar (idempotente por `external_reference_id`), consultar, PDF.
- Extrato, recebíveis/transações e cadastro de webhook no banco.
- Indisponível no sandbox à época: `lotecobv` (502 do lado do banco).

### Mudou depois do snapshot (2.1.1)

O roteiro acima é anterior a estes dois, e ambos são visíveis para quem integra:

- **Bolepix sem endereço do pagador recusa com `422` antes de chamar o banco.**
  Antes, o endereço vazio virava `400` do C6 traduzido em `502`. Cobertura em
  `test_c6_hml.py`.
- **Erro do banco deixou de virar `502` quase sempre:** `400`/`422`/`405` → `422`,
  `404` → `404`, `409` → `409`, `429` → `429` repassando `Retry-After`. Cobertura
  em `test_errors.py`.

Quando o roteiro for reexecutado, os dois entram na lista acima.

## Pendências

1. **Assinatura do webhook pelo próprio banco.** O C6 não oferece, e por isso a
   autenticidade se apoia em duas camadas nossas: token de rota (`?token=` ou
   `x-webhook-token`, em tempo constante, **obrigatório**) e **reconsulta ao
   banco antes de propagar `liquidado`** — ver `confirmado` no `WebhookEvent`.
   A segunda é a que não depende do banco documentar nada; se um dia ele
   assinar, ela vira redundância barata, não trabalho perdido.
2. **Se o `GET /v1/checkouts/{id}` devolve o líquido do lojista** no
   `BY_SELLER`. Se devolver, mapear no `CheckoutOut`: é a informação que fecha a
   conciliação de cartão, hoje impossível porque `amount` é o que o pagador
   paga, não o que a loja recebe.
3. Shape fino de `receivables/transactions` (tipagem passthrough).
4. Enviar o roteiro preenchido a homologacaoapi@c6bank.com e, aprovado,
   cadastrar a credencial de produção com `"ambiente": "producao"` (que já
   leva a base de produção e a carteira 15) e emitir com `provider=on`.
   O formulário **preenchido com o retorno real do sandbox**, a evidência crua
   e o passo a passo para reexecutar estão em
   [docs/homologacao/](../homologacao/README.md).

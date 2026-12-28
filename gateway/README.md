# Cobranca-API — Gateway (Python/FastAPI)

Gateway de cobrança multi-banco e **porta única da plataforma**, **100% Python**:
serve as rotas REST online (C6, Sicoob, Inter) na raiz e a superfície offline em `/api/*`,
gerada **nativamente** pela engine [pyCobrança](https://github.com/Maxwbh/pyCobranca)
dentro do próprio processo (sem sidecar, sem proxy HTTP).

> **v2.0.0 — serviço único, 100% Python.** A engine offline roda embutida
> ([pyCobrança](https://github.com/Maxwbh/pyCobranca)): um processo, uma imagem,
> nenhum sidecar.

**Serviço único — como rodar igual produção:**
```bash
docker compose up --build   # (na raiz do repo)
# http://localhost:8000/docs      (gateway)  ·  /health
# http://localhost:8000/api/docs  (Core)     ·  /api/health
```

## ⚠️ Dois "API" — não confundir (colisão de nome)

| | Produto | Repo / dir | Papel | Versão |
|---|---|---|---|---|
| **Este** | **Cobranca-API** (serviço) | `gateway/` | providers C6/Sicoob/Inter/Itaú, cofre, webhook, conciliação | FastAPI `version` em `app/main.py` |
| Outro | **pyCobrança** (engine) | biblioteca Python (pip) | boleto/CNAB/OFX/PIX-QR — chamada in-process por `app/core/pycob.py` | `pycobranca.__version__` |

- A engine offline é a biblioteca [pyCobrança](https://github.com/Maxwbh/pyCobranca)
  (Python puro), consumida **in-process**; não há processo/serviço separado.
  Ver [separação em 3 produtos](../docs/development/separacao-3-produtos.md).
- **Versionamento independente:** a engine pyCobrança versiona no repositório
  dela; este projeto versiona o serviço na própria app FastAPI
  (`app.version`). Nenhum release acopla os dois — a versão da engine em uso
  aparece em `GET /api/metadata`.

## Por que a engine é uma biblioteca (e não um serviço)
- No caminho **registrado** (C6, Sicoob, Inter) o **banco devolve** linha digitável/PDF/QR →
  o serviço só orquestra OAuth+mTLS+JSON. **Não usa a engine.**
- No caminho **offline/CNAB/carnê** (19 bancos) → `core/pycob.py` chama a engine
  **pyCobrança** no próprio processo (sem HTTP, sem sidecar).

Um processo, uma imagem, um deploy. À medida que a adoção da API registrada
cresce, o caminho offline passa a ser usado só onde não há API do banco.

## Estrutura
```
app/
  schemas.py              # contrato canônico (pydantic) — estável p/ os consumidores
  registry.py             # roteia provider + resolve credencial no cofre
  core/
    vault.py              # cofre de credenciais por tenant (stateful) — INTERFACE
    subscriptions.py      # inscrição de eventos por tenant (/config/webhook-eventos)
    forwarder.py          # push assinado (HMAC) do evento ao consumidor
    credential_store.py   # store dos tokens bapi_ (Postgres/Supabase ou SQLite; zero-knowledge)
  clients/
    oauth_mtls.py         # OAuth2 client_credentials sobre mTLS (PKCS12), scopes, headers
    engine.py             # acesso à engine pyCobrança (render boleto/carnê, in-process)
  providers/
    base.py               # interface BankProvider
    bacen_pix.py          # mixin Pix BACEN (cob/cobv/lote) — compartilhado C6+Sicoob
    offline_engine.py     # PyCobrancaProvider (offline/CNAB, in-process)
    c6.py                 # C6 (336): boleto, Pix (mixin), Bolepix, extrato, webhooks
    sicoob.py             # Sicoob (756): Cobrança v3, Pix (mixin), boleto híbrido
  routers/
    bancos.py             # GET /bancos (catálogo com capacidades por introspecção)
    _credentials.py       # resolução de credenciais do request (Bearer > corpo/header > cofre)
    credenciais.py        # POST/DELETE /credenciais (tokenização — chave derivada do token)
    cobranca.py           # POST /cobranca, GET/DELETE /cobranca/{id}, GET /cobranca/{id}/pdf
    carne.py              # POST /carne (registra N parcelas + carnê 3-vias)
    pix.py                # /pix: cob/cobv, PATCH revisao, listas e lote (BACEN) — só REST
    bolepix.py            # /bolepix: boleto híbrido online com Pix EVP (C6 v2)
    pix_automatico.py     # /pix-automatico: rec, solicrec, locrec, cobr (BACEN)
    conciliacao.py        # GET /conciliacao/recebiveis|transacoes (C6 Pay)
    extrato.py            # GET /extrato (movimentações da conta PJ)
    webhook_banco.py      # /config/webhook-banco: registra a URL de notificação NO banco
    webhooks.py           # POST /webhooks/{banco} e /webhooks/{banco}/{tenant_id}
```

## Endpoints
| Método | Rota | O que faz |
|---|---|---|
| GET | `/bancos` | Catálogo de bancos, **capacidades reais** (introspecção) e contrato de autenticação |
| POST | `/credenciais` | Cadastra credenciais do banco → devolve **token** (`bapi_...`, única vez) |
| DELETE | `/credenciais` | Revoga o token imediatamente |
| POST | `/cobranca` | Registra cobrança no provider (por tenant) → resposta normalizada |
| GET | `/cobranca/{id}` | Consulta status (`?tenant_id=&provider=`) |
| GET | `/cobranca/{id}/pdf` | PDF do boleto registrado (quando o banco fornece) |
| PUT | `/cobranca/{id}` | Altera boleto emitido (valor, vencimento, juros/multa/desconto) |
| DELETE | `/cobranca/{id}` | Baixa/cancela (409 enquanto a CIP processa o registro) |
| POST | `/carne` | Registra N parcelas + monta carnê 3-vias (PDF) |
| POST | `/pix` | Cobrança Pix: cob imediata (com/sem txid) ou cobv (`data_vencimento`) |
| GET | `/pix/{txid}` | Consulta cob (ou cobv com `?vencimento=true`) |
| PATCH | `/pix/{txid}` | Revisa a cobrança (valor, solicitação...) |
| GET | `/pix` | Lista cobranças do período (`inicio`/`fim` RFC3339) |
| PUT | `/pix/lote/{id}` | Cria/atualiza lote de cobv · GET consulta · `/pix/lotes` lista |
| GET | `/pix/recebidos` | **Pix recebidos** (money-in) do período; `/{e2eid}` consulta; `PUT .../devolucao/{id}` devolve |
| POST | `/pix-automatico/recorrencias` | **Pix Automático**: cria a recorrência (autorização única do pagador) |
| GET/PATCH | `/pix-automatico/recorrencias/{idRec}` | Consulta · revisão/cancelamento (Jornada 4) |
| POST | `/pix-automatico/solicitacoes` | solicrec — pedido de autorização no app do pagador (Jornada 1) |
| POST | `/pix-automatico/locations` | QR de adesão (Jornada 2) |
| PUT | `/pix-automatico/cobrancas/{txid}` | Agenda a cobrança do ciclo (≥ 2 dias antes; **agendamento no consumidor**) |
| POST | `/pix-automatico/cobrancas/{txid}/retentativa/{data}` | Retentativa pós-vencimento |
| PUT | `/pix-automatico/config/webhooks` | webhookrec / webhookcobr |
| PUT/GET/DELETE | `/config/webhook-pix` | Webhook BACEN **por chave** (Pix recebido em tempo real) |
| POST | `/bolepix` | Boleto híbrido online (boleto + QR Pix EVP) — C6 v2 |
| GET/DELETE | `/bolepix/{ext_ref}` | Consulta (`/pdf` p/ PDF) e cancela o Bolepix |
| GET | `/extrato` | Extrato de movimentações da conta PJ |
| POST/GET/DELETE | `/config/webhook-banco` | Registra/consulta/remove a URL de notificação no banco |
| GET | `/conciliacao/recebiveis` | Recebíveis por período (C6 Pay) |
| GET | `/conciliacao/transacoes` | Transações por período (C6 Pay) |
| POST | `/webhooks/{banco}` | Recebe webhook do banco → push ao destino **global** |
| POST | `/webhooks/{banco}/{tenant_id}` | Idem, roteando ao consumidor **dono do tenant** |
| GET | `/health` | Health check |

**Roteamento — dois eixos:** `provider` é o **caminho** (`on` = API do banco,
`off` = engine pyCobrança in-process) e `banco` é a **instituição**
(`c6`, `sicoob`, `inter`, `itau`, `banco_brasil`…). Pix e conciliação só
existem no caminho `on` (422 caso contrário).

Aceitos como apelido legado, e saindo na 4.0.0: o nome do banco no `provider`
(`provider=c6` ≡ `provider=on&banco=c6`), só para os quatro com API REST; e
`pycobranca` ≡ `off`. No caminho `off` o banco é obrigatório dos dois jeitos —
em `banco` ou em `account_config.bank`; sem nenhum dos dois, `422` listando os
disponíveis.
 Detalhes do C6 em
[`docs/development/c6-rest.md`](../docs/development/c6-rest.md).

**Autenticação:** o MECANISMO da API é único — `POST /credenciais` recebe os
parâmetros do banco (cada banco tem seu próprio esquema, documentado em
`GET /bancos`), armazena cifrado e devolve o token `bapi_`; as demais chamadas
validam pelo `Authorization: Bearer bapi_...`.

**Credenciais (ordem de precedência):** `Authorization: Bearer bapi_...`
(token do `/credenciais` — zero-knowledge: cifradas com chave derivada do
próprio token; Postgres/Supabase via `SUPABASE_DB_URL`/`DATABASE_URL` em
**schema próprio `boleto_api`**, fora do `public`; senão SQLite local) → `credentials` no corpo / header `X-Bank-Credentials` (só
memória) → cofre `VAULT__*` (env, fallback).

## Referência da API
- **Referência navegável (com exemplos curl):**
  [`docs/api/gateway-python.md`](../docs/api/gateway-python.md).
- **Spec viva:** `GET /openapi.json` da própria API (sempre atual — não versionamos cópia).
- **Swagger ao vivo:** `GET /docs` (e `/openapi.json`) quando a app está rodando.
- **Regenerar** após mudar schemas/rotas:
  ```bash
  PYTHONPATH=. python -c "import json; from app.main import app; \
    open('openapi.json','w').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2)+'\n')"
  ```
- **Push de eventos (saída):** não é um path desta API — o gateway envia o
  `WebhookEvent` por `POST` assinado (`X-Signature`) ao consumidor (ver
  [Multi-sistema](#produto-standalone--acopla-a-qualquer-projeto)).

## Produto standalone — acopla a QUALQUER projeto
A Cobranca-API **não pertence a nenhum consumidor**. Qualquer projeto integra pelo
mesmo contrato (`/cobranca`, `/carne`) e recebe os eventos de pagamento por **push
assinado** (HMAC). Nenhum consumidor é especial — nada no código é específico
de um sistema.

**Multi-sistema (implementado):** cada tenant pertence a um consumidor, que se
inscreve pela própria API em `PUT /config/webhook-eventos`, com o token `bapi_`
daquele tenant. O banco aponta o webhook de cada conta para
`/webhooks/{banco}/{tenant_id}` e o evento é empurrado **só ao sistema dono**
daquele tenant. Não há destino global: tenant sem inscrição, ou webhook sem
tenant na rota, não entrega evento a ninguém.

```
sistemaA → inscrição de eventos do sistemaA (Sistema 1)
sistemaB → inscrição de eventos do sistemaB (Sistema 2)   # cada consumidor se inscreve
                                                          # em PUT /config/webhook-eventos
```

## Fallback — o caminho `on` só vale com a flag do banco ligada
Sem `<BANCO>_REGISTERED_READY`, o caminho `on` é **rebaixado para a engine**
(pyCobrança): gera o documento localmente, sem credencial de banco. Com a flag,
vai para a API do banco. O roteamento fica em `registry.build_provider`, e a
decisão em `registry.registered_ready`.

**São duas coisas diferentes, e confundi-las já rendeu uma frase errada aqui.**
A *homologação* é do banco — acontece fora deste repositório e nada no código
sabe dela. A *flag* é do ambiente: define quando aquele deploy passa a usar a
via registrada. A flag nasce desligada em todo lugar, inclusive em produção
depois de homologado, até alguém ligá-la; ela não é, e nunca foi, um registro
de homologação.

Estado da homologação em 26/10/2026 — informado pela operação, não medido
daqui:

| Banco | Homologado | Flag do ambiente |
|---|---|---|
| C6 | ✅ | `C6_REGISTERED_READY=true` |
| Sicoob | ✅ | `SICOOB_REGISTERED_READY=true` |
| Inter | ainda não | `INTER_REGISTERED_READY` — ligue quando homologar |
| Itaú | ainda não | `ITAU_REGISTERED_READY` — ligue quando homologar |

Nenhum arquivo de deploy do repositório (`docker-compose.yml`, `render.yaml`)
define essas variáveis — é configuração do ambiente, por deploy.

> **Ressalva sobre o Sicoob, que está no [registro de homologação](../docs/homologacao/README.md).**
> O sandbox dele é **mock de schema**: a evidência atesta roteamento, contrato
> e normalização, não comportamento do banco — nenhum boleto foi registrado e
> nenhum Pix criado. Ligar `SICOOB_REGISTERED_READY=true` manda cobrança real
> por um caminho cuja única prova automatizada é contra um mock. Vale uma
> emissão de verdade, conferida no extrato, antes de abrir para volume.

Medido com `provider=on` e a flag ausente, para os quatro bancos:

| `banco` | flag ausente | flag `=true` |
|---|---|---|
| `c6` | `PyCobrancaProvider` | `C6Provider` |
| `sicoob` | `PyCobrancaProvider` | `SicoobProvider` |
| `inter` | `PyCobrancaProvider` | `InterProvider` |
| `itau` | `PyCobrancaProvider` | `ItauProvider` |

> **Esta seção dizia o contrário sobre o Inter, e era o aviso mais caro do
> arquivo.** O texto afirmava que o 077 estava *fora* do mecanismo de propósito,
> porque "a engine offline não tem o layout do 077" e cair nela emitiria boleto
> **registrado no banco errado**. A premissa deixou de valer quando o Inter
> entrou como 19º banco da engine: `GET /bancos` publica `caminhos: ["on",
> "off"]` e `fallback_offline: "inter"`, e `build_provider` devolve
> `PyCobrancaProvider` — o rebaixamento que o texto garantia não acontecer.
> Quem lesse o README decidiria sem flag confiando num `424` que não vem.

## Configuração (env)
| Var | Para quê |
|---|---|
| `C6_REGISTERED_READY` | `true` usa a cobrança registrada do C6; default cai no offline |
| `SICOOB_REGISTERED_READY` | `true` usa a cobrança registrada do Sicoob; default cai no offline |
| `INTER_REGISTERED_READY` | `true` usa a cobrança registrada do Inter; default cai no offline |
| `ITAU_REGISTERED_READY` | `true` usa a cobrança registrada do Itaú; default cai no offline |
| `VAULT__<tenant>__<provider>__*` | **fallback** de credenciais por tenant — o padrão é o consumidor enviar `credentials` no request (corpo nos POSTs; header `X-Bank-Credentials` em GET/DELETE), sem gravar nada no servidor |
| `AMBIENTE` | **`producao` é a única forma de falar com a produção dos bancos.** Sem a variável, ou com qualquer outro valor, é homologação: C6, Sicoob e Inter no sandbox, e o Itaú (sem sandbox conhecido) recusado com `422`. O consumidor não escolhe o ambiente. `GET /bancos` mostra o ambiente e a `base_url` de cada banco |
| `C6_BASE_URL` / `C6_AUTH_URL`, `SICOOB_BASE_URL` / `SICOOB_AUTH_URL`, `INTER_BASE_URL` / `INTER_AUTH_URL`, `ITAU_BASE_URL` / `ITAU_AUTH_URL` | **só para apontar a um mock ou túnel**: sobrepõem o endereço do banco, mas não mudam o `AMBIENTE`. Sem elas, o endereço sai do ambiente (`core/ambiente.py`) |
| `C6_BILLING_SCHEME` | carteira C6; sem ela, `21` em homologação e `15` em produção |
| `WEBHOOK_TOKEN__<BANCO>` | token do webhook de **entrada** (ex.: `WEBHOOK_TOKEN__C6`) — 401 se divergir. **Obrigatório**: sem ele a rota recusa |
| `WEBHOOK_ALLOW_UNAUTHENTICATED` | `1` aceita webhook sem token (comportamento anterior a 2.2.0) — **inseguro**, ver abaixo |
| `WEBHOOK_CONFIRM` | `0` desliga a reconsulta ao banco antes de propagar `liquidado` (default: ligada) |
| `WEBHOOK_URL_PERMITE_LOCAL` | `1` aceita `http://` e destino não roteável em `/config/webhook-*` — só para homologação com túnel local |
| `UPLOAD_MAX_BYTES` | Teto por arquivo nas rotas `/api/*` de upload (default 10 MB) — acima disso, `413` |
| `HEADER_JSON_MAX_BYTES` | Teto do JSON de resultado nos cabeçalhos das rotas em lote (default `8192`); acima disso sai truncado e sinalizado, e o detalhe vem por `include_data=true`. Atrás de proxy com limite menor de cabeçalho (nginx, ALB), use ex.: `6144` |
| `WEBHOOK_DEDUP` | `0` desliga o dedup de reentrega do banco (default: ligado) |
| `OUTBOX_DRAIN_INTERVAL` | segundos entre drenagens da fila de push (default `30`; `0` desliga a thread **e a limpeza**) |
| `WEBHOOK_INBOX_RETENCAO_DIAS` | idade máxima das marcas de dedup (default `7`) |
| `OUTBOX_RETENCAO_DIAS` | idade máxima das linhas já `entregue`/`desistiu` (default `30`) |
| `IDEMPOTENCY_RETENCAO_DIAS` | idade máxima das chaves de idempotência (default `30`) |
| `OUTBOX_DB_PATH` | SQLite do outbox/dedup (default: o mesmo `CREDENTIAL_DB_PATH`) |
| `IDEMPOTENCY_DB_PATH` | SQLite das chaves de idempotência (default: o mesmo `CREDENTIAL_DB_PATH`) |
| `SUPABASE_DB_URL` / `DATABASE_URL` | Postgres/Supabase p/ o store de tokens de credencial (senão SQLite) |
| `CREDENTIAL_DB_SCHEMA` | schema Postgres do store — **próprio, fora do `public`** (default `boleto_api`; no Supabase, não expor no PostgREST) |
| `CREDENTIAL_DB_PATH` | caminho do SQLite do store de tokens (default `credentials.db`) |
| `JOB_DB_PATH` | SQLite dos jobs em lote (default: o mesmo `CREDENTIAL_DB_PATH`) |
| `DB_SCHEMA` | schema Postgres de idempotência, outbox e inscrições de eventos (default `boleto_api`). **Não é o mesmo** que `CREDENTIAL_DB_SCHEMA`, que vale para credenciais e jobs: com Postgres em schema próprio, defina as duas com o mesmo valor |
| `COBRANCA_ERRO_HTTP` | `1` faz `POST /cobranca` com `status: "erro"` responder `422` em vez de `201` (o corpo não muda). Default desligado; vira o padrão na 4.0.0 |
| `BOLETO_ACEITA_CAMPO_DESCONHECIDO` | `1` volta a descartar calado o campo que a engine não conhece, em vez de recusar com sugestão. Válvula temporária para uma integração antiga; sai na 4.0.0 |
| `ITAU_SCOPES` / `ITAU_PATH_BOLETOS` | escopos OAuth (separados por espaço) e caminho da API de boletos do Itaú — o contrato ainda não foi confirmado com o banco, por isso sai por variável |

### Webhook de entrada — por que ele agora recusa por padrão

A rota `/webhooks/{banco}` aceitava qualquer POST quando `WEBHOOK_TOKEN__<BANCO>`
não estava configurado. Quem descobrisse a URL postava `{"status":"PAID"}`, o
evento saía normalizado como `liquidado` e o push ia adiante **assinado com a
nossa chave** — e a assinatura autentica *este serviço*, não o banco, então o
consumidor não tinha como recusar. Daí três camadas, nesta ordem:

1. **Token de rota, obrigatório.** Cadastre a URL no banco com `?token=<segredo>`
   e exporte `WEBHOOK_TOKEN__<BANCO>`. Sem isso, `401`.
2. **Dedup de reentrega.** O banco re-posta até receber 2xx; a mesma notificação
   entra uma vez só. As repetidas respondem 200 com `event: "duplicado"` —
   reentrega é comportamento correto do banco, não erro.
3. **Confirmação na fonte.** Antes de propagar `liquidado`, o gateway
   **reconsulta o banco**. O campo `confirmado` do evento diz o que aconteceu:
   `true` o banco confere, `false` ele discordou (e o `status` entregue é o
   **dele**), `null` não deu para perguntar. Só a rota **com tenant**
   (`/webhooks/{banco}/{tenant_id}`) confirma — o cofre é por tenant.

`WEBHOOK_ALLOW_UNAUTHENTICATED=1` volta ao comportamento antigo. Existe para
migração, e é longo de digitar de propósito.

### Push ao consumidor — o evento não se perde mais

A primeira tentativa é inline. Se ela falhar, o evento vai para o **outbox** e
uma thread re-tenta com backoff (5s → 15s → 1min → 5min → 15min, depois
`desistiu`). Antes, consumidor fora do ar por 30s custava o evento inteiro.
Quando o push não sai de primeira, a resposta do webhook traz
`pendente_de_entrega: true`.

### Retenção

As tabelas de estado de entrega não crescem sem fim: a mesma thread do drenador
varre por idade de hora em hora. Padrões e por quê:

| Tabela | Default | Critério |
|---|---|---|
| `webhook_inbox` | 7 dias | só precisa cobrir a **janela de reentrega do banco**, que é de horas |
| `webhook_outbox` | 30 dias | as linhas `entregue`/`desistiu` são forenses; **`pendente` nunca é apagado por idade** |
| `idempotencia` | 30 dias | uma chave só vale enquanto o link que ela criou vale — o do C6 expira em 7 dias |

Passada a retenção, uma `Idempotency-Key` volta a criar um checkout novo, que é
o certo: o link antigo já não existe para ser devolvido.

`OUTBOX_DRAIN_INTERVAL=0` desliga a thread — e com ela a limpeza. Nesse modo,
agende `app.core.outbox.limpar()` por fora:

```bash
python -c "from app.core.outbox import limpar; print(limpar())"
# {'inbox': 812, 'outbox': 40, 'idempotencia': 7}
```

## Rodar (dev)
```bash
cd gateway
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# http://localhost:8000/docs
```

## Pendências (TODO no código)
- **Sicoob**: fechar paths/payloads/auth-urls reais na homologação (o C6 está
  **validado no sandbox real** — roteiro de homologação v3.0 executado).
- Implementar **Vault** real (KMS/Vault/DB cifrado) — `EnvVault` é só dev.
- Trocar `subscriptions` por **store real** (DB) — `EnvSubscriptions` é só dev.
- **Worker de conciliação** (polling Sicoob) — não incluído neste esqueleto.

> ✅ Já feito: `/api/render/*` in-process; carnê 3-vias; push assinado por
> tenant (multi-sistema); **C6 REST** (boleto registrado, Pix cob/cobv,
> conciliação C6 Pay) com contrato real; token de rota no webhook de entrada
> (`WEBHOOK_TOKEN__<BANCO>`), agora **obrigatório**; **outbox com retry** no
> push de eventos; dedup de reentrega; confirmação do `liquidado` na fonte;
> `Idempotency-Key` no `POST /checkout`; **retenção por idade** das tabelas de
> entrega.

> Recomendação: extrair este diretório para um **repo próprio** (`cobranca-api`) quando sair
> do esqueleto. Vive aqui temporariamente para versionar junto da decisão.

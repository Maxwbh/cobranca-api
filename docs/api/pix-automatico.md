---
title: "Pix Automático via API REST: jornadas, agendamento e validação"
description: "Como usar o Pix Automático (BACEN) pela Cobranca-API: recorrência, as quatro jornadas de autorização, cobrança do ciclo, webhooks e como validar."
---

# Pix Automático — guia de uso

> 🕒 Revisado em 2026-12-20 contra o código e a evidência do sandbox. As
> respostas de exemplo são do C6, recortadas da
> [evidência de homologação](../homologacao/evidencia-sandbox-c6.json); os
> erros foram provocados contra a API.

O Pix Automático é o débito recorrente que o pagador autoriza **uma vez**. Depois
disso, a cada ciclo, você agenda a cobrança e o banco debita na data.

> ⚠️ **O que está provado.** O dialeto do BACEN está implementado para **C6,
> Sicoob e Inter**. Contra o banco, só o C6 foi exercitado, e só em parte:
> criação da recorrência, pedido de autorização, location do QR, webhooks,
> consulta e cancelamento. **Não foram provados** a autorização concluída pelo
> pagador, a recorrência vinculada a um QR e a cobrança do ciclo. O estado por
> banco está em [Pix Automático — estado por banco](../development/pix-automatico.md).

## Antes de começar

- **Só no caminho online.** Use `"provider": "on"` e `"banco": "c6"` (ou
  `"sicoob"`, `"inter"`). O caminho offline não fala com PSP e não tem Pix.
- **Autenticação**: o token do `POST /credenciais`, no cabeçalho
  `Authorization: Bearer <token>`. Ver a
  [referência da API](./gateway-python.md#-autenticação--mecanismo-único-da-api-esquema-próprio-por-banco).
- **Você agenda os ciclos.** A API não roda tarefa agendada. Quem cria a
  cobrança de cada mês é o seu sistema.
- **A resposta é a do banco.** O gateway repassa o corpo como o banco devolveu.
  No C6, ele vem dentro de `data`.

Nos exemplos, `$GW` é o endereço da API e `$TOKEN` o token.

## As rotas

| Método | Rota | O que faz |
|---|---|---|
| `POST` | `/pix-automatico/recorrencias` | cria a recorrência (`rec`) |
| `GET` | `/pix-automatico/recorrencias` | lista as recorrências do período |
| `GET` · `PATCH` | `/pix-automatico/recorrencias/{id_rec}` | consulta · altera ou cancela |
| `POST` | `/pix-automatico/solicitacoes` | pede a autorização no app do pagador (`solicrec`) |
| `GET` · `PATCH` | `/pix-automatico/solicitacoes/{id_solic}` | consulta · revisa ou cancela o pedido |
| `POST` | `/pix-automatico/locations` | cria a location do QR (`locrec`) |
| `GET` | `/pix-automatico/locations/{loc_id}` | consulta a location |
| `DELETE` | `/pix-automatico/locations/{loc_id}/recorrencia` | desvincula a recorrência do QR |
| `PUT` | `/pix-automatico/cobrancas/{txid}` | agenda a cobrança do ciclo (`cobr`) |
| `GET` | `/pix-automatico/cobrancas` | lista as cobranças do período |
| `GET` · `PATCH` | `/pix-automatico/cobrancas/{txid}` | consulta · revisa ou cancela |
| `POST` | `/pix-automatico/cobrancas/{txid}/retentativa/{data}` | nova tentativa após o vencimento |
| `PUT` | `/pix-automatico/config/webhooks` | cadastra `webhookrec` e `webhookcobr` |

## As quatro jornadas de autorização

A **jornada** é como o pagador autoriza a recorrência. São quatro, definidas
pelo BACEN:

| Jornada | Como o pagador autoriza | O que você cria aqui |
|---|---|---|
| **1** | Notificação no app do banco dele, sem QR | recorrência, depois `POST /solicitacoes` |
| **2** | QR que só tem os dados da recorrência | `POST /locations`, depois a recorrência com `loc` |
| **3** | QR com o primeiro pagamento, imediato | cobrança imediata (`POST /pix`), depois a recorrência com `txid_ativacao` |
| **4** | QR de uma cobrança com vencimento, com a oferta de recorrência | cobrança com vencimento (`POST /pix` com `data_vencimento`), depois a recorrência com `txid_ativacao` |

Fora das jornadas ficam a **cobrança de cada ciclo** e a **gestão** da
recorrência (alterar, cancelar), que valem para todas.

### Criar a recorrência

Comum às quatro. Informe **um** dos dois valores: `valor_fixo` (valor igual em
todo ciclo) ou `valor_minimo` (valor variável, com piso).

```bash
curl -s -X POST $GW/pix-automatico/recorrencias \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{
  "tenant_id": "empresa_123", "provider": "on", "banco": "c6",
  "recorrencia": {
    "contrato": "CT-2027-001",
    "objeto": "Aluguel Apto 101",
    "devedor": {"nome": "José da Silva", "documento": "12345678909"},
    "periodicidade": "MENSAL",
    "data_inicial": "2027-01-10",
    "valor_fixo": "150.00",
    "politica_retentativa": "PERMITE_3R_7D"
  }
}'
```

`201`, resposta do C6:

```json
{"data": {
  "idRec": "RR3187249520260826zTo9GZj5GZa",
  "vinculo": {"contrato": "CT-HML-001", "devedor": {"cpf": "12345678909", "nome": "Teste Homologacao"}},
  "calendario": {"dataInicial": "2026-09-02", "periodicidade": "MENSAL"},
  "valor": {"valorRec": "10.00"},
  "status": "CRIADA",
  "politicaRetentativa": "PERMITE_3R_7D",
  "ativacao": {"tipoJornada": "AGUARDANDO_DEFINICAO", "dadosJornada": {}}
}}
```

Guarde o `idRec`: ele identifica a recorrência em todas as chamadas seguintes.

- **`periodicidade`**: `SEMANAL`, `MENSAL`, `TRIMESTRAL`, `SEMESTRAL` ou `ANUAL`.
- **`politica_retentativa`**: `PERMITE_3R_7D` (até 3 novas tentativas em 7
  dias) ou `NAO_PERMITE`.
- **`extras`**: campos BACEN que o schema não nomeia, mesclados no payload.

### Jornada 1: notificação no app

Depois da recorrência, peça a autorização. `dados` é o payload `solicrec` do
BACEN, que é estrito em dois pontos:

- **`dataExpiracaoSolicitacao`** é data e hora RFC 3339, e não só a data.
- **`destinatario`** é a conta bancária do pagador (agência, conta, CPF ou CNPJ
  e ISPB), sem `nome`.

```bash
curl -s -X POST $GW/pix-automatico/solicitacoes \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{
  "tenant_id": "empresa_123", "provider": "on", "banco": "c6",
  "dados": {
    "idRec": "RR3187249520260826zTo9GZj5GZa",
    "calendario": {"dataExpiracaoSolicitacao": "2027-01-05T23:59:59Z"},
    "destinatario": {"agencia": "2569", "conta": "550689",
                     "cpf": "12345678909", "ispbParticipante": "91193552"}
  }
}'
```

`201`, resposta do C6 (recortada):

```json
{"data": {"idSolicRec": "SC3187249520260826mM7YLtRxyYg",
          "idRec": "RR3187249520260826zTo9GZj5GZa",
          "calendario": {"dataExpiracaoSolicitacao": "2026-09-25T23:59:59.000Z"},
          "status": "CRIADA"}}
```

Acompanhe com `GET /pix-automatico/solicitacoes/{idSolicRec}` ou pelo
`webhookrec`. No sandbox do C6, a solicitação não passou de `CRIADA`.

### Jornada 2: QR só com a recorrência

Crie a location e passe o `id` dela em `loc` ao criar a recorrência:

```bash
curl -s -X POST "$GW/pix-automatico/locations?tenant_id=empresa_123&provider=on&banco=c6" \
  -H "Authorization: Bearer $TOKEN"
```

```json
{"data": {"id": 4723,
          "location": "qrcode-h.c6pix.com/public/v1/rec/H0RMGUxAw9nuWQN5Lt0QPBTsqP8GwvyojoCPaQC4lnn",
          "criacao": "2026-08-26T14:02:56.401Z"}}
```

Na recorrência, acrescente `"loc": 4723`. Para invalidar o QR, use
`DELETE /pix-automatico/locations/{loc_id}/recorrencia`.

### Jornadas 3 e 4: QR com pagamento

Crie primeiro a cobrança Pix, pelo `POST /pix`:

- **Jornada 3:** cobrança imediata.
- **Jornada 4:** cobrança com vencimento, informando `txid`, `data_vencimento`
  e o `devedor` com endereço.

O formato está na [referência](./gateway-python.md#-pix-dinâmico-bacen--só-providers-rest).
Depois crie a recorrência com o `txid` dessa cobrança:

```json
"recorrencia": {
  "contrato": "CT-2027-001", "devedor": {"nome": "José da Silva", "documento": "12345678909"},
  "periodicidade": "MENSAL", "data_inicial": "2027-01-10", "valor_fixo": "150.00",
  "txid_ativacao": "PEDIDO2027000000000000004242"
}
```

O gateway envia o campo como `ativacao.dadosJornada.txid`. Este vínculo **não
foi provado contra banco nenhum**.

## Webhooks

O banco avisa pelo webhook quando a recorrência ou uma cobrança muda de estado.
Cadastre um dos dois ou ambos:

```bash
curl -s -X PUT "$GW/pix-automatico/config/webhooks?tenant_id=empresa_123&provider=on&banco=c6" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{
  "url_recorrencia": "https://api.empresa.com.br/webhooks/pixaut/rec",
  "url_cobranca": "https://api.empresa.com.br/webhooks/pixaut/cobr"
}'
```

```json
{"webhookrec": {"webhookUrl": "https://api.empresa.com.br/webhooks/pixaut/rec", "criacao": "…"},
 "webhookcobr": {"webhookUrl": "https://api.empresa.com.br/webhooks/pixaut/cobr", "criacao": "…"}}
```

A URL precisa ser `https` e alcançável de fora, porque quem a chama é o banco.
`localhost` e IP interno são recusados.

## A cobrança de cada ciclo

Com a recorrência autorizada, agende a cobrança de cada ciclo. O `txid` é seu:
26 a 35 letras e dígitos, único por cobrança.

```bash
curl -s -X PUT $GW/pix-automatico/cobrancas/COBR2027010000000000000001 \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{
  "tenant_id": "empresa_123", "provider": "on", "banco": "c6",
  "cobranca": {"id_rec": "RR3187249520260826zTo9GZj5GZa", "valor": "150.00",
               "data_vencimento": "2027-02-10", "info_adicional": "Parcela 2/12"}
}'
```

- **Antecedência:** o BACEN pede a cobrança **pelo menos 2 dias antes** do
  vencimento. A API recusa vencimento no passado, mas não trava os 2 dias,
  porque não está claro se o BACEN conta dias corridos ou úteis.
- **Retentativa:** se a recorrência permite (`PERMITE_3R_7D`), uma cobrança
  vencida e não paga pode ser tentada de novo com
  `POST /pix-automatico/cobrancas/{txid}/retentativa/{AAAA-MM-DD}`.
- **Não validado:** nenhum banco exercitou a cobrança do ciclo até aqui. Rode o
  roteiro abaixo no sandbox antes de depender dela.

## Alterar e cancelar

O `PATCH` leva só os campos que mudam, no formato do BACEN:

```bash
curl -s -X PATCH "$GW/pix-automatico/recorrencias/RR3187249520260826y6wdZjI1NK6?tenant_id=empresa_123&provider=on&banco=c6" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"status": "CANCELADA"}'
```

`200`, e a recorrência volta com `"status": "CANCELADA"` e as duas mudanças em
`atualizacao`. O mesmo vale para a solicitação e para a cobrança do ciclo: por
exemplo, `{"valor": {"original": "150.00"}}` altera o valor de uma cobrança.

## Como validar

### O que a API confere antes de chamar o banco

Estes erros saem da própria API, sem chamada ao banco (medidos):

| Situação | Resposta |
|---|---|
| `valor_fixo` e `valor_minimo` juntos, ou nenhum | `422` "informe exatamente um: valor_fixo (valorRec) ou valor_minimo" |
| `data_vencimento` da cobrança no passado | `422` "data_vencimento … está no passado; a cobrança do ciclo é agendada para o futuro (o BACEN pede >= 2 dias de antecedência)" |
| `valor` da cobrança zero ou negativo | `422` em `cobranca.valor`, "maior que 0" |
| `txid` fora do padrão | `422` no caminho: `^[a-zA-Z0-9]{26,35}$` |
| `inicio` ou `fim` que não são RFC 3339 | `422` "inicio deve ser RFC3339 (ex.: 2026-01-01T00:00:00Z)" |
| `fim` antes de `inicio` | `422` "fim … é anterior a inicio …; período invertido volta vazio" |
| data da retentativa inválida | `422` em `data` |
| banco sem Pix Automático (ex.: Itaú) | `422` "banco 'itau' não oferece Pix Automático; … implementado nestes bancos: c6, inter, sicoob" |
| sem credencial do banco no cofre | `424` "credenciais do tenant/banco ausentes no cofre" |

Três checagens só rodam depois da credencial: `PATCH` sem campo, URL de webhook
inválida e webhook sem nenhuma URL. Sem credencial, elas respondem o `424`
acima, e não o `422` delas.

### Contra o sandbox do banco

O roteiro de validação roda as chamadas do dialeto e classifica cada resposta:

```bash
export C6_SANDBOX_CLIENT_ID=... C6_SANDBOX_CLIENT_SECRET=...
export C6_SANDBOX_PFX_BASE64=... C6_SANDBOX_PFX_PASSWORD=...

PYTHONPATH=gateway python scripts/validar_pix_automatico.py c6
```

- **Não leia pelo status HTTP.** O sandbox do Sicoob já devolveu `201` com a
  página HTML de um firewall no corpo. Um `2xx` cujo corpo não é JSON sai como
  `nao_provado`, nunca como `suportado`.
- **Confira o estado, não só a criação.** Uma recorrência `CRIADA` com
  `ativacao.tipoJornada: AGUARDANDO_DEFINICAO` ainda não foi autorizada por
  ninguém.
- **Teste a cobrança do ciclo.** Os casos `PA_07` a `PA_09` do roteiro agendam,
  consultam e listam a `cobr`. É a parte que falta provar.

---

**Mantido por:** Maxwell da Silva Oliveira ([@maxwbh](https://github.com/maxwbh)) — [M&S do Brasil](https://msbrasil.inf.br)

<p align="center">
  <picture>
    <source media="(max-width: 600px)" srcset="./docs/assets/banner-mobile.svg" />
    <img src="./docs/assets/banner.svg" alt="Cobranca-API — Plataforma Open Source de Cobrança Bancária: online nas APIs de 4 bancos (C6, Sicoob, Inter e Itaú — boleto registrado, Pix, Pix Automático, cartão, Bolepix, conciliação) e offline na engine embutida (boleto PDF, CNAB 240/400, carnê, OFX) para 19 bancos" width="100%" />
  </picture>
</p>

<h1 align="center">Plataforma Open Source de Cobrança Bancária para o Brasil</h1>

<h3 align="center">
  🇵🇾 🇦🇷 🇺🇾 <a href="https://maxwbh.github.io/cobranca-api/es/">Para o Mercosul → guía en español</a>
</h3>

<p align="center">
  <a href="https://maxwbh.github.io/cobranca-api/swagger/"><strong>Swagger (gateway) →</strong></a> &nbsp;·&nbsp;
  <a href="https://maxwbh.github.io/cobranca-api/swagger/offline.html"><strong>Swagger (offline) →</strong></a> &nbsp;·&nbsp;
  <a href="https://github.com/Maxwbh/pyCobranca"><strong>Engine PyCobrança →</strong></a>
</p>

<!-- Badges VIVOS, não decorativos: CI, versão, licença e stars saem da API do
     GitHub e mudam sozinhos. Badge estático `shields.io/badge/...` afirma o que
     ninguém verifica — um CI quebrado atrás de um selo verde fixo é pior do que
     nenhum selo. Os dois últimos continuam informativos (19 bancos — 4 online
     + 19 offline; C6, Sicoob, Inter e Itaú existem nos dois caminhos, então o
     TOTAL segue 19 —, OpenAPI) porque são contrato, não métrica. -->
<p align="center">
  <a href="https://github.com/Maxwbh/cobranca-api/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Maxwbh/cobranca-api/ci.yml?branch=main&style=for-the-badge&label=build&labelColor=0F172A" alt="Status do build" /></a>
  <a href="https://github.com/Maxwbh/cobranca-api/releases/latest"><img src="https://img.shields.io/github/v/release/Maxwbh/cobranca-api?style=for-the-badge&label=vers%C3%A3o&color=1E40AF&labelColor=0F172A" alt="Última versão" /></a>
  <a href="./LICENSE"><img src="https://img.shields.io/github/license/Maxwbh/cobranca-api?style=for-the-badge&color=10B981&labelColor=0F172A" alt="Licença MIT" /></a>
  <a href="https://github.com/Maxwbh/cobranca-api/stargazers"><img src="https://img.shields.io/github/stars/Maxwbh/cobranca-api?style=for-the-badge&color=F59E0B&labelColor=0F172A" alt="Stars" /></a>
  <img src="https://img.shields.io/badge/19-bancos-06B6D4?style=for-the-badge&labelColor=0F172A" alt="19 bancos — 4 online (C6, Sicoob, Inter, Itaú) e 19 offline" />
  <img src="https://img.shields.io/badge/OpenAPI-3.0_·_3.1-6BA539?style=for-the-badge&labelColor=0F172A" alt="OpenAPI 3.0 e 3.1" />
</p>

<p align="center">
  Consuma de <strong>qualquer linguagem</strong> via HTTP — Python, Java, Node, PHP, C#, Go,
  Delphi, Oracle APEX e PL/SQL.
  <br />
  <a href="#quick-start">Quick Start</a>
  ·
  <a href="#arquitetura">Arquitetura</a>
  ·
  <a href="#casos-de-uso">Casos de uso</a>
  ·
  <a href="https://maxwbh.github.io/cobranca-api/">Documentação</a>
  ·
  <a href="https://github.com/Maxwbh/cobranca-api/discussions/new?category=q-a">Tirar dúvida</a>
  ·
  <a href="https://github.com/Maxwbh/cobranca-api/issues">Reportar Bug</a>
  <br /><br />
  <sub>
    O Swagger acima é <strong>publicado do código</strong> a cada versão, para ler a
    referência antes de subir nada. Para executar as chamadas, suba o seu container:
    <code>docker run -p 8000:8000 ghcr.io/maxwbh/cobranca-api:latest</code>.
    Não há instância pública — o produto é self-hosted.
  </sub>
</p>

<p align="center">
  <img src="./docs/assets/demo-terminal.svg" width="780"
       alt="Terminal: POST /cobranca com um payload de boleto devolve id, status registrado, linha digitável, código de barras e o PDF em base64 — pelo caminho offline, sem credencial de banco." />
</p>

<p align="center"><sub>
  Resposta <strong>real</strong>, capturada da API — caminho offline (Sicoob),
  sem credencial e sem convênio. O mesmo <code>POST /cobranca</code> com
  <code>provider=on&amp;banco=c6</code> registra no banco.
</sub></p>

### Dois mundos, um contrato

|  | 🌐 **ONLINE** — nas APIs dos bancos | 📦 **OFFLINE** — na engine embutida |
|---|---|---|
| **O que faz** | Boleto **registrado**, Pix e Pix Automático (BACEN), **link de pagamento com cartão**, Bolepix, extrato e conciliação | Boleto em **PDF**, CNAB **240/400** (remessa e retorno), **carnê 3-vias**, parsing de **OFX** |
| **Como** | OAuth2 + mTLS contra o banco | pyCobrança **no mesmo processo** — sem rede, sem sidecar |
| **Precisa de** | Convênio e credenciais do banco | **Nada** — roda sem internet |
| **Bancos** | C6 (336) · Sicoob (756) · Inter (077) · Itaú (341)¹ | **19 bancos** |
| **Serve para** | Cobrar e conciliar de verdade, com o banco | Gerar, validar e processar arquivo — inclusive sem convênio |

**Não são dois produtos.** É o mesmo `POST /cobranca`: `provider=on&banco=c6`
vai ao banco, `provider=off&banco=c6` cai na engine. Trocar de mundo é trocar um
campo — e é o que permite começar offline hoje e ligar o banco quando o convênio
sair. (O nome do banco no `provider` — `provider=c6` — segue valendo como
apelido até a 4.0.0.)

<sub>¹ O Itaú tem provider escrito, mas o payload de emissão ainda depende do
catálogo do banco, que exige login. Para emitir o 341 hoje, `provider=off`: a
engine tem o layout.</sub>

Tudo por **REST**, em **um único container 100% Python**, com **lote assíncrono**
e artefatos assinados.

---

<a name="quick-start"></a>

## Quick Start

Imagem pronta no GHCR — sem clonar, sem buildar, sem Python instalado:

```bash
docker run -p 8000:8000 ghcr.io/maxwbh/cobranca-api:latest

# Swagger UI
open http://localhost:8000/docs       # gateway REST (C6, Sicoob, Inter, Itaú, Pix)
open http://localhost:8000/api/docs   # offline (boleto/CNAB/OFX)
# acrescente ?lang=es a qualquer dos dois para a referência em espanhol
```

Cada release publica `ghcr.io/maxwbh/cobranca-api:<versão>` (amd64 + arm64);
para produção, fixe a versão em vez de `latest`. Quem quer mexer no código
clona e builda:

```bash
git clone https://github.com/Maxwbh/cobranca-api.git && cd cobranca-api
docker compose up --build
```

### Gerar boleto (1 chamada = PDF + dados)

```bash
curl "http://localhost:8000/api/boleto?bank=banco_brasil&type=pdf&include_data=true&data=$(python3 -c "
import json; print(json.dumps({
    'agencia': '3073', 'conta_corrente': '12345678', 'convenio': '1234567',
    'carteira': '18', 'nosso_numero': '123', 'cedente': 'Empresa LTDA',
    'documento_cedente': '11222333000181', 'sacado': 'Joao da Silva',
    'sacado_documento': '52998224725', 'valor': 1500.0,
    'data_vencimento': '2027-12-30'
}))"
)" | python3 -c "
import sys, json, base64
data = json.load(sys.stdin)
print(f'Nosso Numero: {data[\"nosso_numero\"]}')
print(f'Formatado:    {data[\"nosso_numero_formatado\"]}')
print(f'Cod. Barras:  {data[\"codigo_barras\"]}')
with open('boleto.pdf', 'wb') as f:
    f.write(base64.b64decode(data['content_base64']))
print('PDF salvo: boleto.pdf')
"
```

---

---

## ⚡ Powered by PyCobrança

A Cobranca-API usa a **[PyCobrança](https://github.com/Maxwbh/pyCobranca)** — biblioteca
open source **100% Python** — como **engine oficial de cobrança**, responsável por:

<table>
<tr>
<td>

- Geração de **boletos** (PDF)
- **CNAB 240** (remessa e retorno)
- **CNAB 400** (remessa e retorno)

</td>
<td>

- **Carnês** 3 vias A4
- Cálculo de **nosso número** e DV
- **Linha digitável** e **código de barras**

</td>
<td>

- **QR Pix no boleto** (EMV): Bolepix com o `pix_copia_cola` do banco; QR avulso a partir de `chave_pix`
- Segmento PIX no CNAB
- Sem dependências de sistema

</td>
</tr>
</table>

> A PyCobrança também pode ser usada **diretamente em aplicações Python**, sem esta API.
> ➡ **[github.com/Maxwbh/pyCobranca](https://github.com/Maxwbh/pyCobranca)**

### Cobranca-API × PyCobrança — qual usar?

| Recurso | Cobranca-API | PyCobrança |
|---|:---:|:---:|
| **REST API** (qualquer linguagem) | ✅ | — |
| **Docker** / deploy pronto | ✅ | — |
| **Gateway bancário** (C6, Sicoob, Inter, Itaú: boleto registrado, Pix, conciliação) | ✅ | — |
| **Lote assíncrono** (jobs, artefatos, webhook) | ✅ | — |
| **Cofre de credenciais** multi-tenant | ✅ | — |
| Uso **direto em Python** (import) | ✅ | ✅ |
| Boletos · CNAB 240/400 · PIX · OFX | ✅ | ✅ |

**Regra simples:** app Python que roda tudo local → **PyCobrança**. Qualquer outra
linguagem, ou precisa falar com a **API do banco** → **Cobranca-API**.

---

## Arquitetura

<p align="center">
  <img src="./docs/assets/arquitetura.svg" width="100%"
       alt="Arquitetura: aplicações em qualquer linguagem chamam a Cobranca-API via REST; a API usa a engine PyCobrança (offline, in-process) e as APIs dos bancos (online), produzindo boleto PDF, CNAB 240/400, carnê, OFX, cobrança registrada, Pix e link de pagamento com cartão." />
</p>

**Dois caminhos, um contrato:** o **offline** roda a engine PyCobrança dentro do
próprio processo (sem rede, sem sidecar); o **online** fala com a API do banco
(OAuth + mTLS) para cobrança registrada, Pix e conciliação.

---

<a name="casos-de-uso"></a>

## Casos de uso

| Cenário | Como resolve |
|---|---|
| **ERP** (TOTVS, Senior, Sankhya, SAP, Oracle EBS) precisa emitir boleto | `POST /cobranca` — registrado no banco ou offline, mesmo contrato |
| **Oracle APEX / PL/SQL** sem biblioteca de boleto | Chamada REST via `APEX_WEB_SERVICE`/`UTL_HTTP` — **[exemplos prontos](./examples/oracle/)** (pacote PL/SQL + páginas APEX), sem instalar nada no banco |
| **Delphi / C# / Java legado** | HTTP puro; PDF em binário ou base64 |
| Cobrança **recorrente** (aluguel, mensalidade) | Pix Automático + carnê 3 vias |
| **Fechamento em lote** (100–200 boletos) | `POST /jobs/boletos` → 202 + zip com PDFs e manifesto |
| **Conciliação** do extrato | `POST /api/ofx/parse` extrai `nosso_numero` do memo |
| Enviar **remessa** e ler **retorno** do banco | `POST /api/remessa` · `POST /api/retorno` (ou `/jobs/cnab/remessas` em lote) |

---

<a name="por-que-existe"></a>

## Por que este projeto existe

Emitir cobrança no Brasil exige juntar peças que quase nunca vêm juntas: layout
de boleto por banco, CNAB 240/400 com particularidades de cada convênio, QR Pix
no padrão BACEN, conciliação por OFX e, ainda por cima, a API REST de cada
instituição — cada uma com seu OAuth, seu mTLS e seu vocabulário.

A **Cobranca-API** entrega tudo isso atrás de **um contrato REST único**, num
**único container**, em **100% Python**. Quem chama não precisa saber se o
boleto foi gerado localmente pela engine **[PyCobrança](https://github.com/Maxwbh/pyCobranca)**
ou registrado na API do banco — o payload é o mesmo.

A proposta é ser a **plataforma open source brasileira que unifica APIs
bancárias, emissão de boletos, Pix, CNAB e OFX**, utilizável a partir de
qualquer linguagem: Oracle APEX, Java, C#, Node, PHP, Delphi, Go ou Python.

---

## 🖼️ Boletos gerados pela API

Exemplos **reais gerados pela API** (engine pyCobrança, Python puro), um por banco:

<p align="center">
  <img src="./docs/assets/boletos/banco_brasil.png" width="24%" alt="Boleto Banco do Brasil" />
  <img src="./docs/assets/boletos/itau.png" width="24%" alt="Boleto Itaú" />
  <img src="./docs/assets/boletos/santander.png" width="24%" alt="Boleto Santander" />
  <img src="./docs/assets/boletos/caixa.png" width="24%" alt="Boleto Caixa" />
</p>
<p align="center">
  <img src="./docs/assets/boletos/banco_c6.png" width="24%" alt="Boleto C6 Bank" />
  <img src="./docs/assets/boletos/sicoob.png" width="24%" alt="Boleto Sicoob" />
  <img src="./docs/assets/boletos/inter.png" width="24%" alt="Boleto Banco Inter" />
  <img src="./docs/assets/boletos/bolepix.png" width="24%" alt="Boleto híbrido com Pix (Bolepix)" />
</p>
<p align="center">
  <img src="./docs/assets/boletos/carne.png" width="24%" alt="Carnê 3-vias" />
</p>

<p align="center">
  <sub>
    <strong>Banco do Brasil</strong> · <strong>Itaú</strong> · <strong>Santander</strong> · <strong>Caixa</strong> ·
    <strong>C6 Bank</strong> · <strong>Sicoob</strong> · <strong>Inter</strong> ·
    <strong>Bolepix</strong> (QR <em>do banco</em>, que dá baixa no título) ·
    <strong>Carnê</strong> (3 vias A4)
    &nbsp;— e mais 12 bancos.
  </sub>
</p>

### Dois modelos e a faixa de marca

O `template` escolhe o desenho, e **os dois saem da mesma chamada** — só muda o
parâmetro. A faixa de marca é opcional e existe só no `moderno`: pedi-la no
`classico` responde `400` em vez de devolver um boleto sem marca nenhuma.

<p align="center">
  <img src="./docs/assets/boletos/modelo-moderno.png" width="32%" alt="Boleto no modelo moderno: chips de vencimento, valor e nosso número, QR do Bolepix e faixa FEBRABAN em branco, para o caixa preencher" />
  <img src="./docs/assets/boletos/modelo-classico.png" width="32%" alt="Boleto no modelo clássico, layout tradicional da ficha de compensação" />
  <img src="./docs/assets/boletos/faixa-de-marca.png" width="32%" alt="Boleto moderno com faixa de marca: selo, nome do beneficiário, marca d'água e rodapé de contato" />
</p>

<p align="center">
  <sub>
    <code>template=moderno</code> (padrão) · <code>template=classico</code> ·
    <strong>faixa de marca</strong> (<code>logo_empresa</code>, <code>cor_marca</code>,
    <code>marca_dagua</code>, <code>rodape_contato</code>)
  </sub>
</p>

A **faixa de totalizadores** (FEBRABAN) sai sempre em branco, e é assim que
tem de ser: desconto, multa e juros dependem da **data do pagamento**, então
quem preenche ali é o caixa, no ato. A regra vai impressa nas `instrucoes`
("após o vencimento, multa de 2% e juros de 1% ao mês") e os valores vão na
**remessa CNAB** — é o arquivo que o banco processa para calcular na data em
que o título for pago.

> As imagens acima são geradas por
> [`scripts/gerar-boletos-exemplo.py`](./scripts/gerar-boletos-exemplo.py), que
> passa pelo mesmo caminho da API. Refazer é um comando —
> `PYTHONPATH=gateway python scripts/gerar-boletos-exemplo.py`.

> 💡 Todos acima saíram de uma chamada `GET /api/boleto?bank=<banco>&type=pdf&data=<json>`
> contra o container local — `docker run -p 8000:8000 ghcr.io/maxwbh/cobranca-api:latest`
> e o Swagger abre em `http://localhost:8000/api/docs`. Para hospedar, o
> [guia de deploy](https://maxwbh.github.io/cobranca-api/deploy) cobre as opções.

## Cobranca-API × gateway de pagamento SaaS

A alternativa usual — Asaas, Efí, Iugu, Pagar.me — resolve outro problema, com
outro custo. A diferença de fundo é **de quem é o contrato com o banco**:

| | **Cobranca-API** (self-hosted) | **Gateway SaaS** |
|---|---|---|
| Custo por boleto/transação | **Nenhum do software.** Você paga só a tarifa do **seu** convênio com o banco | Tarifa do serviço por transação ou mensalidade, além da bancária |
| Contrato bancário | O **seu convênio direto** — o dinheiro liquida na sua conta | Intermediado pelo fornecedor, nas condições dele |
| Onde os dados moram | Na **sua** infra — CPF, valores e extratos não saem dela | Na infra do fornecedor |
| Lock-in | Código MIT; trocar de banco é trocar **um campo** no payload | Migrar de API proprietária reescrevendo a integração |
| CNAB 240/400, carnê, OFX | **Nativos** — é o chão de fábrica do produto | Raramente — abstrair o CNAB é justamente a proposta deles |
| Antifraude, split, marketplace | **Fora de escopo** — o produto é cobrança | Costuma ter, e é onde eles brilham |
| Homologação com o banco | **Sua** — com [roteiros prontos](./docs/homologacao/) neste repositório | Já feita pelo fornecedor |
| Operação | Seu container, seu deploy, seu monitoramento | Zero ops |

**Regra honesta:** se você quer split de pagamento, antifraude e ninguém
operando infraestrutura, um SaaS serve melhor. Se você **já tem** (ou quer ter)
convênio com o banco, emite volume, e não quer pagar por boleto nem colocar os
dados dos seus clientes na infra de terceiro — este projeto existe para isso.

## Por que usar?

Se você precisa **gerar boletos**, **processar arquivos CNAB** ou **conciliar pagamentos via OFX** no Brasil, esta API faz as três por HTTP — sem instalar nada além de um container.

| Problema | Solução |
|----------|---------|
| "Preciso gerar boletos em Python/Node/PHP" | API REST — chame de qualquer linguagem |
| "Preciso de CNAB 240/400 para enviar ao banco" | `POST /api/remessa` gera o arquivo pronto |
| "Preciso processar o retorno do banco" | `POST /api/retorno` parseia e retorna JSON |
| "Preciso conciliar pagamentos com extrato" | `POST /api/ofx/parse` extrai nosso_numero do OFX |
| "Preciso de boleto com QR Code PIX" | Campo `chave_pix` no payload + `pix=true` na remessa |
| "Não quero dependências de sistema" | Engine **100% Python** (pyCobrança) — PDF sem GhostScript |
| "Preciso saber quais bancos/formatos são suportados" | `GET /api/bancos` retorna tudo dinamicamente |
| "Preciso receber por cartão, sem guardar dados de cartão" | `POST /checkout` devolve um link; o PAN é digitado na página do banco |

### Diferenciais

- **100% Python** — Engine [pyCobrança](https://github.com/Maxwbh/pyCobranca) **in-process**: um runtime, um container, sem sidecar
- **19 bancos offline** — boleto + CNAB (17 bancos com remessa, 21 combinações banco×layout, 7 com segmento PIX)
- **Boleto registrado via API** — C6, Sicoob, Inter e Itaú (341, esqueleto: contrato ainda não confirmado): Pix, Bolepix, Pix Automático, extrato e conciliação. Nem todo banco faz tudo, e `GET /bancos` responde a matriz exata por introspecção do código
- **Link de pagamento com cartão** — `POST /checkout` no C6: crédito ou débito, à vista ou parcelado, com Pix no mesmo link. O cartão é digitado na página do banco; PAN nunca passa por aqui
- **Lote assíncrono** — `POST /jobs/boletos` e `/jobs/cnab/remessas`: 202 + `job_id`, falha por item isolada, artefatos com `sha256` e webhook de conclusão
- **Credenciais zero-knowledge** — token `bapi_`; o servidor não decifra sem ele
- **Carnê 3-vias** — N parcelas em PDF A4
- **Dois modelos de boleto** — `moderno` (padrão) e `classico`, mesma chamada; faixa de marca opcional (logo, cor, marca d'água, rodapé). A faixa de totalizadores FEBRABAN sai **em branco**, de propósito — quem a preenche é o caixa, na data do pagamento
- **Swagger UI** — interativo em `/docs` (gateway) e `/api/docs` (offline); em **espanhol** com `?lang=es` ou `Accept-Language: es`, e os **erros** também voltam traduzidos com o mesmo cabeçalho
- **Docker ready** — imagem única (amd64 + arm64) no GHCR; roda em qualquer host Docker

---


## Endpoints

| Endpoint | Método | O que faz |
|----------|:------:|-----------|
| **`/api/docs`** | GET | Swagger UI interativa |
| **`/api/bancos`** | GET | 19 bancos com capacidades (boleto, CNAB, PIX, carteiras) |
| `/api/boleto/data` | GET | Dados calculados: nosso_numero, código barras, linha digitável |
| `/api/boleto` | GET | Gerar PDF. `include_data=true` → JSON + base64 |
| `/api/boleto/multi` | POST | Múltiplos boletos em 1 arquivo |
| `/api/remessa` | POST | Remessa CNAB 240/400. `pix=true` → com segmento PIX |
| `/api/retorno` | POST | Processar retorno CNAB → JSON, ou CSV para a contabilidade (`formato=csv`) |
| `/api/ofx/parse` | POST | Extrato OFX → JSON com nosso_numero extraído |
| `/api/render/boleto` | POST | Corpo JSON → dados + PDF base64 (uso interno) |

### Gateway REST (cobrança online e lote)

| Endpoint | Método | O que faz |
|----------|:------:|-----------|
| **`/docs`** | GET | Swagger do gateway |
| `/bancos` | GET | Catálogo com capacidades reais e esquema de credenciais por banco |
| `/credenciais` | POST | Credenciais do banco → token `bapi_` (zero-knowledge) |
| `/cobranca` | POST/GET/PUT/DELETE | Boleto registrado (C6, Sicoob, Inter, Itaú) ou offline, conforme `provider` |
| `/carne` | POST | Carnê 3-vias (registra N parcelas e monta o PDF) |
| `/pix` · `/bolepix` · `/pix-automatico` | — | Pix BACEN, boleto híbrido e débito recorrente |
| `/checkout` | POST/GET/DELETE | **Link de pagamento com cartão** (crédito/débito, parcelado, Pix no mesmo link) — C6 |
| `/extrato` · `/conciliacao/*` | GET | Extrato PJ e recebíveis/transações (Pix recebido, recebíveis de cartão) |
| `/config/webhook-banco` · `/config/webhook-pix` | POST/GET/PUT/DELETE | Cadastro da URL de notificação no banco |
| **`/config/webhook-eventos`** | PUT/GET/DELETE · POST `/segredo` · POST `/teste` | **Para onde vão os eventos do tenant:** o seu sistema inscreve a URL dele, com o token `bapi_` do tenant, e recebe o segredo do HMAC (`whsec_`). Sem inscrição, nenhum evento sai |
| **`/jobs/boletos`** | POST/GET | Lote assíncrono: 202 + `job_id`, itens, artefatos (`sha256`, zip) |
| **`/jobs/cnab/remessas`** | POST/GET | Remessa em lote com **sublotes determinísticos** (1 arquivo por banco/carteira) |
| `/webhooks/{banco}/{tenant_id}` | POST | Entrada de notificações do banco → push assinado (HMAC) à URL que o tenant inscreveu. Sem tenant na rota (`/webhooks/{banco}`), o evento é normalizado e não vai para ninguém |
| `/api/render/carne` | POST | Corpo JSON → carnê 3-vias A4 em PDF base64 |
| `/api/render/fatura` | POST | Corpo JSON → fatura (itens/blocos) + boleto em PDF base64 |
| `/api/render/remessa` | POST | Corpo JSON → conteúdo CNAB |

<details>
<summary>Ver todos os 19 endpoints offline</summary>

| Endpoint | Método | Descrição |
|----------|:------:|-----------|
| `/api/health` | GET | Health check |
| `/api/info` | GET | Versão e configuração |
| `/api/metadata` | GET | Metadados da API e da engine pyCobrança |
| `/api/bancos` | GET | Capacidades por banco |
| `/api/boleto/validate` | GET | Validar dados do boleto |
| `/api/boleto/data` | GET | Dados calculados |
| `/api/boleto/nosso_numero` | GET | Apenas nosso_numero |
| `/api/boleto` | GET | Gerar boleto em **PDF** (`jpg`/`png`/`tif` foram descontinuados) |
| `/api/boleto/multi` | POST | Múltiplos boletos |
| `/api/remessa` | POST | Remessa CNAB |
| `/api/retorno` | POST | Retorno CNAB |
| `/api/ofx/parse` | POST | Parsing OFX |
| `/api/render/boleto` | POST | Renderizar boleto (JSON → dados + PDF base64) |
| `/api/render/carne` | POST | Renderizar carnê 3-vias A4 (JSON → PDF base64) |
| `/api/render/fatura` | POST | Renderizar fatura + boleto (JSON → PDF base64) |
| `/api/render/remessa` | POST | Renderizar remessa CNAB (JSON → texto) |
| `/api/docs` | GET | Swagger UI |
| `/api/openapi.json` | GET | Spec OpenAPI (JSON) |
| `/api/openapi.yaml` | GET | Spec OpenAPI (YAML) |

</details>

---

## Bancos Suportados

Os 19 da engine, um por linha, em ordem de código. Em negrito, os que também
têm o caminho online.

| Banco | Cód | Boleto | Remessa CNAB | Retorno CNAB | PIX na remessa | Online (API) |
|-------|:---:|:------:|:------------:|:------------:|:--------------:|:------------:|
| Banco do Brasil | 001 | ✅ | 400 + 240 | 400 | 240 | — |
| Banco do Nordeste | 004 | ✅ | 400 | 400 | — | — |
| Banestes | 021 | ✅ | — | — | — | — |
| Santander | 033 | ✅ | 400 + 240 | 400 + 240 | 400 | — |
| Banrisul | 041 | ✅ | 400 | 400 | — | — |
| BRB | 070 | ✅ | 400 | 400 | — | — |
| **Inter** | **077** | ✅ | 400 | 400 | — | ✅ |
| Ailos | 085 | ✅ | 240 | 240 | — | — |
| CrediSIS | 097 | ✅ | 400 | 400 | — | — |
| Caixa | 104 | ✅ | 240 | 240 | 240 | — |
| Unicred | 136 | ✅ | 400 + 240 | 400 | — | — |
| Bradesco | 237 | ✅ | 400 | 400 | 400 | — |
| **Banco C6** | **336** | ✅ | 400 | 400 | 400 | ✅ |
| **Itaú** | **341** | ✅ | 400 | 400 | 400 | ✅¹ |
| HSBC | 399 | ✅ | — | — | — | — |
| Safra | 422 | ✅ | 400 | 400 | — | — |
| Citibank | 745 | ✅ | 400 | genérico² | — | — |
| Sicredi | 748 | ✅ | 240 | 400 + 240 | — | — |
| **Sicoob** | **756** | ✅ | 400 + 240 | 400 + 240 | 240 | ✅ |

- **PIX na remessa** é o layout em que a remessa leva o QR do boleto híbrido
  (`pix=true`); o Pix cobrança e o Pix Automático são do caminho online.
- **Retorno CNAB** lista os layouts com mapa próprio do banco na engine.
- ² Sem mapa próprio, o retorno é lido pelo layout genérico, e cada item da
  resposta traz `layout_generico: true`: confira as posições antes de baixar
  título. Vale para o retorno do Citibank e para o 240 do Banco do Brasil e da
  Unicred.
- Banestes e HSBC emitem boleto, mas não têm remessa nem retorno na engine.
- ¹ O Itaú online é esqueleto, com contrato ainda não confirmado; o 341 sai pela
  engine com `provider=off` (nota em "Dois mundos, um contrato").

> Use `GET /api/bancos` para capacidades completas em tempo real, incluindo carteiras aceitas e formatos PIX.

---

## Exemplo: Python

```python
import requests, json, base64

API = "http://localhost:8000"

# 1. Gerar boleto com dados + PDF
response = requests.get(f"{API}/api/boleto", params={
    "bank": "sicoob", "type": "pdf", "include_data": "true",
    "data": json.dumps({
        "agencia": "4327", "conta_corrente": "417270",
        "convenio": "229385", "carteira": "1",
        "nosso_numero": "7890", "cedente": "Empresa LTDA",
        "documento_cedente": "11222333000181",
        "sacado": "Joao da Silva", "sacado_documento": "52998224725",
        "valor": 2500.00, "data_vencimento": "2027-12-30"
    })
})
data = response.json()
with open("boleto.pdf", "wb") as f:
    f.write(base64.b64decode(data["content_base64"]))

# 2. Parsear extrato OFX
with open("extrato.ofx", "rb") as f:
    ofx = requests.post(f"{API}/api/ofx/parse", files={"file": f}).json()
for tx in ofx["transacoes"]:
    if tx["nosso_numero"]:
        print(f"{tx['data']} R$ {tx['valor']} nn={tx['nosso_numero']}")
```

### Lote assíncrono (100–200 boletos)

```bash
# 1. Cria o job -> 202 com job_id (processa em background)
curl -X POST http://localhost:8000/jobs/boletos \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: lote-2026-07-25' \
  -d '{"tenant_id":"empresa1","boletos":[{"bank":"banco_brasil","external_id":"F-001", ...}]}'

# 2. Acompanha o estado (completed | partially_completed | failed)
curl "http://localhost:8000/jobs/boletos/$JOB_ID?tenant_id=empresa1"

# 3. Baixa o consolidado (.zip com PDFs + manifesto + erros)
curl "http://localhost:8000/jobs/boletos/$JOB_ID/artifacts?tenant_id=empresa1"
```

Remessa CNAB em lote (`POST /jobs/cnab/remessas`) separa automaticamente em
**sublotes compatíveis** — 1 arquivo por banco/layout/convênio/carteira/conta.

---

## Carnê (3 vias por A4)

```bash
# Carnê em lote: N parcelas, 3 vias por folha A4 (cada item com seu "bank")
curl -X POST "http://localhost:8000/api/boleto/multi?type=pdf&template=carne" \
  -F 'data=@parcelas.json;type=application/json' -o carne-lote.pdf

# Ou pelo caminho canônico (registra as parcelas e monta o carnê)
curl -X POST http://localhost:8000/carne -H 'Content-Type: application/json' -d @carne.json
```

---

## Deploy

> 🐍 **Imagem única 100% Python** (`Dockerfile`): FastAPI + engine pyCobrança
> in-process. Sem Ruby, sem GhostScript, sem sidecar — um processo só.

| Opção | Comando |
|-------|---------|
| **Imagem pronta (GHCR)** | `docker run -p 8000:8000 ghcr.io/maxwbh/cobranca-api:latest` |
| **Build local** | `docker build -t cobranca-api . && docker run -p 8000:8000 cobranca-api` |
| **Docker Compose** | `docker compose up --build` |

> ⚠️ **Quem chama decide tudo, e nada fica na configuração do serviço.** O
> caminho vai no `provider` (`on` = API do banco, `off` = engine) e o ambiente na
> credencial (`"ambiente": "producao"` ou `"homologacao"`). Sem ambiente, é
> homologação: os bancos são chamados no **sandbox** e o Itaú, sem sandbox
> conhecido, é recusado — nunca há cobrança de verdade por esquecimento. Os
> endereços de cada banco estão em `GET /bancos` → `enderecos`; o passo a passo,
> em [Produção e homologação](./docs/api/producao-e-homologacao.md).

Detalhes, variáveis de ambiente e o que o serviço pede do host no
[guia de deploy](https://maxwbh.github.io/cobranca-api/deploy) — o `render.yaml`
do repositório é um apêndice ali, para subir uma instância de teste; não é o
deploy de referência.

---

## Stack

| Componente | Tecnologia |
|-----------|-----------|
| API | Python 3.12 · FastAPI · Uvicorn |
| Engine offline | [pyCobrança](https://github.com/Maxwbh/pyCobranca) (Python puro) — boleto, CNAB, OFX e Pix EMV |
| PDF | ReportLab (via pyCobrança) — sem GhostScript |
| Providers online | C6 Bank · Sicoob · Banco Inter · Itaú (OAuth2 + mTLS) |
| OFX | pyCobrança (v1 SGML e v2 XML) — sem dependência externa |
| Testes | pytest + regressão Postman — cobertura de endpoint derivada do router e verificada no build |
| Docs | OpenAPI 3.0/3.1 · Swagger UI |
| Container | Docker · python:3.12-slim |

---

## Documentação

| O que | Onde |
|-------|------|
| **Ler a referência agora** | [Swagger (gateway)](https://maxwbh.github.io/cobranca-api/swagger/) · [Swagger (offline)](https://maxwbh.github.io/cobranca-api/swagger/offline.html) · [en español](https://maxwbh.github.io/cobranca-api/swagger/es/) |
| **Executar as chamadas** | `docker run -p 8000:8000 ghcr.io/maxwbh/cobranca-api:latest` → `http://localhost:8000/api/docs` |
| Importar no Postman | [`openapi.json` publicado](https://maxwbh.github.io/cobranca-api/swagger/openapi.json) ou `http://localhost:8000/api/openapi.json` |
| Campos por banco | [docs/fields/all-banks.md](./docs/fields/all-banks.md) |
| Nosso número (entrada/saída/conciliação) | [docs/fields/nosso-numero.md](./docs/fields/nosso-numero.md) |
| PIX híbrido + Remessa PIX | [docs/api/pix.md](./docs/api/pix.md) |
| Parsing OFX | [docs/api/ofx-parsing.md](./docs/api/ofx-parsing.md) |
| Troubleshooting | [docs/api/troubleshooting.md](./docs/api/troubleshooting.md) |
| Produção e homologação | [docs/api/producao-e-homologacao.md](./docs/api/producao-e-homologacao.md) |
| Boleto online × offline (comparativo) | [docs/api/online-vs-offline.md](./docs/api/online-vs-offline.md) |
| Arquitetura | [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) |
| Roadmap | [roadmap de providers](./docs/development/roadmap-providers.md) |
| Deploy | [guia de deploy](https://maxwbh.github.io/cobranca-api/deploy) |

---

## Contribuindo

Contribuições são bem-vindas! Veja o [guia de contribuição](./CONTRIBUTING.md) e o
[Código de Conduta](./CODE_OF_CONDUCT.md).

```bash
# Setup (Python >= 3.12, exigência da engine pyCobrança)
git clone https://github.com/Maxwbh/cobranca-api.git && cd cobranca-api
pip install -r gateway/requirements.txt -r gateway/requirements-dev.txt

# Testes
cd gateway && PYTHONPATH=. pytest -v

# Servidor local
uvicorn app.main:app --reload --port 8000
```

| | |
|---|---|
| Guia de contribuição | [CONTRIBUTING.md](./CONTRIBUTING.md) |
| Código de Conduta | [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md) |
| Política de segurança | [SECURITY.md](./SECURITY.md) |
| Histórico de mudanças | [CHANGELOG.md](./CHANGELOG.md) |

> Encontrou uma vulnerabilidade? **Não abra issue pública** — siga o processo
> privado descrito em [SECURITY.md](./SECURITY.md).

## Projetos relacionados

| Projeto | O que é |
|---|---|
| **[PyCobrança](https://github.com/Maxwbh/pyCobranca)** | A **engine** desta plataforma — boletos, CNAB, PIX e PDF em Python puro. Use direto se sua app é Python. |
| **[coleção Postman](./postman/README.md)** | 151 requests com IDs de rastreabilidade — smoke (<5 min) e regressão completa. |
| **[exemplos Oracle](./examples/oracle/)** | Pacote PL/SQL `COBRANCA_API` + ACL/wallet — boleto, CNAB, lote e **link de cartão** de dentro do banco. |
| **[exemplos APEX](./examples/apex/)** | Páginas de emissão, de lote com progresso e de **checkout com cartão** — download de PDF, zip e webhook em ORDS. |
| **[exemplos Python](./examples/python/)** | Scripts executáveis que chamam a API por HTTP (boleto, remessa, lote). |
| **[exemplos PHP](./examples/php/)** | Os mesmos três scripts em PHP puro (sem Composer) — boleto, 12 PDFs de teste e remessa CNAB. |
| **[guía en español](https://maxwbh.github.io/cobranca-api/es/)** | Para empresas del Mercosur que cobran en Brasil: qué necesita antes, los dos caminos y el glosario de los campos del boleto. |

---

## Licença

[MIT](./LICENSE) — use livremente em projetos comerciais e open-source.

A MIT cobre o código e a documentação; **não cobre o nome nem a marca da M&S do
Brasil**, em [`docs/assets/ms`](./docs/assets/ms/README.md), que identificam a
empresa e não se usam fora do endosso abaixo sem autorização.

Projeto independente e **100% Python**: gateway multi-banco, Pix, jobs em lote e
engine offline [PyCobrança](https://github.com/Maxwbh/pyCobranca) próprios.
Créditos históricos completos no arquivo [LICENSE](./LICENSE).

---

<!-- Endosso pela arquitetura de marcas da M&S do Brasil (kit v0.7): em
     repositório o produto vem primeiro e a empresa assina no rodapé, "um
     projeto M&S do Brasil". "um projeto" fica em parágrafo próprio para não
     entrar na área de proteção da assinatura (1/3 da altura). 32 px de
     altura: o mínimo em tela é 28. As duas variantes, porque a imagem não
     acompanha o tema do GitHub sozinha. Os SVG não se editam à mão. -->
<p align="center">um projeto</p>
<p align="center">
  <a href="https://msbrasil.inf.br">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/ms/ms-assinatura-horizontal-fundo-escuro.svg" />
      <img src="./docs/assets/ms/ms-assinatura-horizontal-fundo-claro.svg" alt="M&S do Brasil" height="32" />
    </picture>
  </a>
</p>
<p align="center">
  Engenharia de software para sistemas que não podem parar.
  <br /><br />
  Desenvolvido por <strong><a href="https://github.com/Maxwbh">Maxwell da Silva Oliveira</a></strong> ·
  <a href="https://www.linkedin.com/in/maxwbh">LinkedIn</a> ·
  <a href="mailto:maxwbh@gmail.com">maxwbh@gmail.com</a>
  <br />
  Integração da Cobranca-API a ERP, Oracle APEX ou sistema legado:
  <a href="https://msbrasil.inf.br">msbrasil.inf.br</a>
  <br /><br />
  ⭐ Se este projeto foi útil, considere dar uma estrela!
</p>

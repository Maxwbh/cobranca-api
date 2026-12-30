# Changelog

Mudanças **do produto** — o que muda para quem consome a API ou roda a imagem.

Mudança de **processo** não entra aqui: CI, workflows, templates de issue e PR,
scripts de release, configuração de deploy e convenção de branches vivem no
histórico do git e nos próprios arquivos. O critério é uma pergunta só: *isso
muda alguma coisa para quem usa o serviço?* Se a resposta for não, fica fora.

Entradas **curtas**: o que mudou e qual é o comportamento novo, em uma a três
linhas. Diagnóstico, causa e medição pertencem ao commit e ao PR — quem lê o
changelog quer saber se precisa mexer na integração, não como o defeito surgiu.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),
e este projeto adere ao [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Não lançado]

> **Antes de atualizar, se você gera remessa 400 do Bradesco ou lê retorno 400 do Bradesco ou do Santander:** veja as duas entradas abaixo — vêm da engine pyCobrança 1.1.4.

### Alterado
- **⚠️ Remessa 400 do Bradesco fecha com `1A`.** O arquivo termina em `\r\n\x1a` depois do trailer, como o manual pede; sem o `1A`, o Net Empresa recusava a remessa. Grave o arquivo com os bytes como vieram, sem tirar o `1A`.
- **⚠️ Retorno 400 do Bradesco e do Santander: um título por título.** O registro complementar (QR Code, rateio, vínculo a ativo) deixa de virar mais um título e completa o anterior, com a chave ou URL do QR em `codigo_chave_dict` e o `txid`.

### Corrigido
- **Consulta de boleto do Sicoob devolve o QR do híbrido.** O Sicoob manda o EMV em `qrCode`, e `GET /cobranca/{id}` lia só `pixCopiaECola`: `pix_copia_cola` saía `null` justamente na consulta usada no polling de liquidação. A segunda via (`GET /cobranca/{id}/pdf`) também passa a devolver o QR. A emissão já lia os dois campos.
- **Webhook de cobrança do Inter.** O Inter manda o callback como uma lista de cobranças, e `/webhooks/inter` recusava toda lista com `422`: nenhuma liquidação do Inter chegava, e o banco desiste depois de quatro reentregas. Agora cada item vira um evento, com dedup, confirmação e entrega por item, e a resposta é a lista dos eventos. O `valor` do evento, que saía nulo, passa a ser o `valorTotalRecebido`.
- **Remessa 400 do Bradesco:** o logradouro longo perdia o número (saía cortado em 20 posições, e cidade e UF sem separador); e nosso número zerado com a empresa emitindo gerava arquivo que o banco recusa — agora é recusado antes de gerar o arquivo.

## [3.1.0] - 2026-12-28

> **Antes de atualizar:** cadastre as credenciais de produção com `"ambiente": "producao"` (sem ele, os bancos são chamados no sandbox), confira se quem pede `provider=on` quer mesmo o banco (nada mais rebaixa para a engine) e inscreva cada consumidor em `PUT /config/webhook-eventos` (sem inscrição, os eventos não saem). As mudanças estão marcadas com ⚠️ abaixo.

### Removido
- **⚠️ Destino de eventos por variável de ambiente.** `EVENT_WEBHOOK_URL`/`EVENT_WEBHOOK_SECRET` e `SUB__<tenant>__URL`/`SECRET` deixam de valer: a API não guarda mais o destino de consumidor nenhum na própria configuração. O destino global recebia os eventos de qualquer tenant sem destino próprio, inclusive os de outro consumidor. **Antes de atualizar**, cada consumidor se inscreve em `PUT /config/webhook-eventos` (abaixo) e passa a validar o HMAC com o `secret` devolvido; depois, as variáveis saem do serviço.

- **⚠️ Caminho e ambiente por variável do serviço.** `<BANCO>_REGISTERED_READY`, `<BANCO>_BASE_URL`/`_AUTH_URL` e `C6_BILLING_SCHEME` deixam de valer: quem chama decide tudo, e uma variável esquecida não decide mais por todos os consumidores. `provider=on` vai sempre ao banco (sem credencial, `424`); antes, sem a flag, caía na engine calado e respondia `201`. A carteira do C6 segue o ambiente (21/15), ou `account_config.billing_scheme`. `GET /bancos` perde `registrado_pronto`, `fallback_offline`, `caminho_efetivo` e `flag`.

### Adicionado
- **`/config/webhook-eventos`**: o consumidor inscreve a URL que recebe os eventos do tenant dele, com o token `bapi_` daquele tenant (`PUT`, `GET`, `DELETE`). O segredo do HMAC é gerado pela API e devolvido uma vez só; `POST …/segredo` gera outro, e `POST …/teste` manda um `ping` assinado. Sem inscrição, os eventos do tenant não vão para ninguém.
- **`motivos` no retorno CNAB**: o porquê da ocorrência (o que o banco recusou numa entrada rejeitada), em códigos como o banco gravou, sempre em lista. A chave só vem quando o arquivo traz motivo. No CSV, coluna *Motivos*. Posição e tabela por banco em [motivos do retorno](https://maxwbh.github.io/cobranca-api/api/motivos-do-retorno.html).
- **Swagger com exemplos de produção e homologação.** `POST /credenciais`, `POST /cobranca` e `POST /pix` trazem exemplos prontos de `on`/`off` × `homologacao`/`producao` no "Try it out", e o cadastro mostra as quatro recusas de ambiente (`422`) com o texto que a API devolve.

### Alterado
- **⚠️ Produção ou homologação decidido por quem chama, na credencial.** Campo `ambiente` (`homologacao` | `producao`) no `POST /credenciais`, ou dentro de `credentials` no corpo ou em `X-Bank-Credentials`; volta em `GET /credenciais`. Sem ele, toda chamada a banco vai para o **sandbox**. Antes, sem `SICOOB_BASE_URL`, `INTER_BASE_URL` ou `ITAU_BASE_URL`, Sicoob, Inter e Itaú iam para a **produção**, e uma emissão com credencial real virava cobrança de verdade. O Itaú, sem sandbox conhecido, é recusado com `422` em homologação, já no cadastro; valor desconhecido também. As mensagens saem inteiras em espanhol. Certificado de um ambiente cadastrado no outro é recusado no cadastro com `422`. `GET /bancos` mostra os `enderecos` de cada banco nos dois ambientes. O caminho `off` não muda: a engine não chama banco. **Credencial de produção: recadastre com `"ambiente": "producao"` antes de atualizar.** Passo a passo em [produção e homologação](https://maxwbh.github.io/cobranca-api/api/producao-e-homologacao.html).
- **`motivo_ocorrencia` documentado como o que é**: o rótulo do código de ocorrência, não o motivo. Quem vem do BRCobrança, onde o mesmo nome era a lista de códigos do motivo, passa a ler `motivos`.
- **Engine pyCobrança 1.1.3** (piso da imagem). O motivo de cada banco foi conferido contra o manual: o Santander 240 passa a trazer motivo, o Santander 400 devolve códigos de 3 dígitos inteiros, e o Banco do Nordeste devolve os erros marcados, só em registro rejeitado.
- **Banco do Nordeste 400: `data_credito` deixa de vir.** Trazia a data de vencimento; o manual não tem a data de crédito no registro de detalhe.

### Corrigido
- **Pix em banco sem Pix (Itaú) respondia `500`.** As rotas de `/pix` chamavam o banco sem checar a capacidade. Agora respondem `422` dizendo que o Pix existe no C6, no Inter e no Sicoob, antes de pedir credencial.
- **Pix Automático em banco que não o oferece**: o `422` dizia "confirmado nestes bancos: c6, inter, sicoob"; diz "implementado", porque contra o banco só o C6 foi validado. Em espanhol, a mensagem saía pela metade e agora sai inteira.
- **`422` de capacidade em espanhol** (Bolepix, checkout, coleção e sumário de cobranças, conciliação, extrato): a mensagem saía meio em português ("no oferece … existem en el banco que os publica — hoje o Inter"). Agora sai inteira em espanhol.

## [3.0.1] - 2026-11-03

### Adicionado
- **Swagger em espanhol.** `/openapi.json` e `/api/openapi.json` respondem em espanhol com `?lang=es` ou `Accept-Language: es`; `/docs?lang=es` e `/api/docs?lang=es` trocam a casca. É a mesma spec com os textos trocados por um dicionário (`docs/i18n/es/swagger.yaml`).
- **Erros no idioma do chamador.** Com `Accept-Language: es` (ou `lang=es`), as mensagens de erro de toda rota voltam em espanhol — `detail`, `error`, `validation_errors`, `hint` e o `422` do Pydantic. Nome de campo, status e chaves do JSON não mudam; sem o cabeçalho, nada muda.
- **`POST /api/retorno?formato=csv`**: o retorno CNAB como tabela — as dez colunas do `RetornoItem`, sempre todas, ponto e vírgula, vírgula decimal, cabeçalho em português ou espanhol conforme o `Accept-Language`.

### Corrigido
- **O erro de documento fala o nome da API.** Dizia `cedente_documento inválido (CPF/CNPJ)` — nome interno da engine, que a API não expõe. Agora: `documento_cedente: CPF/CNPJ brasileiro inválido`; idem para `sacado_documento`.

## [3.0.0] - 2026-10-25

### Adicionado
- **Inter (077) é o 19º banco offline** — boleto, remessa e retorno CNAB 400, carteira 110.
- **`GET /cobrancas` e `/cobrancas/sumario`**: a coleção do período, janela de 90 dias. Só Inter.
- **`GET /credenciais`**: validade do certificado mTLS, dias restantes e se ele é do ambiente da base.
- **`pix_copia_cola`, `pix_observacao`, `codigo_barras` e `linha_digitavel`** no `data` do boleto, e **`pix_vinculado`** na resposta dizendo se o QR **liquida o título** ou só credita a chave.
- **Vinte campos do boleto publicados no Swagger** — nove específicos de banco e onze que a API já aceitava calada.
- **`banco` em todas as rotas**: `provider` passa a ser o caminho (`on`/`off`). `GET /bancos` diz o que cada banco faz aqui.
- **`X-Remessa-Avisos`** diz o que o layout não gravou; **`layout_generico`** no retorno avisa leitura por layout de reserva.

### Alterado
- ⚠️ **Campo desconhecido em `data` responde `400`** — era descartado calado. `BOLETO_ACEITA_CAMPO_DESCONHECIDO=1` volta ao antigo; sai na 4.0.0.
- ⚠️ **`logo` em texto responde `400`**: era lido como caminho de arquivo no servidor. Use `logo_empresa`.
- ⚠️ **A mesma conta nas duas grafias (`conta`/`conta_corrente`) responde `400`.**
- ⚠️ **A faixa FEBRABAN é aceita e ignorada no boleto** — quem a preenche é o caixa. Os valores vão na remessa CNAB.
- ⚠️ **Pedido conferido antes de ir ao banco** em `/pix-automatico`, `/checkout`, `/carne`, `/extrato`, `/conciliacao` e nos `/config/webhook-*`: enums fechados, URLs, períodos e tetos de upload.
- ⚠️ **Engine `pyCobrança` 1.1.2 é o piso**: o boleto `moderno` tem desenho novo.
- **O apelido legado do `provider` (`c6`, `sicoob`, `inter`, `itau`) CONTINUA aceito** — era anunciado para sair aqui, e o horizonte passou para a 4.0.0. Vale também para `BOLETO_ACEITA_CAMPO_DESCONHECIDO` e `COBRANCA_ERRO_HTTP`.

### Corrigido
- ⚠️ **A faixa de marca e `instrucao1`..`instrucao6` passam a sair no papel** — eram documentadas e o PDF saía sem elas.
- ⚠️ **O endereço do pagador chega inteiro ao boleto** (bairro, cidade, UF e CEP eram descartados).
- ⚠️ **`POST /api/retorno` recusa arquivo de outro banco**, e a ocorrência sai no vocabulário do banco do arquivo.
- **Sicoob: carteira `09` gerava boleto diferente da `9`**; a `CSB` do HSBC, que nunca produziu boleto válido, saiu; a remessa do Inter sai com o nome que o banco exige.
- **Cerca de trinta respostas `500` viraram `4xx` com corpo JSON** — credencial incompleta, `txid` longo, banco sem a capacidade, JSON válido de forma errada.
- **Banco sem o recurso responde `422` mesmo sem credencial.** Era `424 credenciais ausentes`, que mandava buscar um segredo que não resolveria nada. Vale em `/extrato`, `/conciliacao/*`, `/cobrancas*`, `/pix-automatico/*`, `/bolepix` e `/checkout`.
- **Todo parâmetro obrigatório do Swagger traz exemplo.** Eram 55 sem nenhum — `tenant_id` em 49 rotas e o `inicio`/`fim` do `/pix`, que são datas RFC3339 e apareciam como texto livre.
- **A remessa do Inter passa no upload.** O sequencial no header saía alinhado à esquerda (`"42     "`) contra `CI400_001_0000042.REM` no nome, e o manual do banco exige o mesmo número nos dois. Corrigido na engine 1.1.2, que passa a ser o piso.

## [2.2.0] - 2026-08-08

### Adicionado
- **Banco Inter (077)**: boleto registrado, Pix, extrato e webhook
  (`provider=inter`). Sem fallback offline.
- **`POST/GET/DELETE /checkout`**: link de pagamento com cartão no C6, em modo
  link.
- `Idempotency-Key` no `POST /checkout`: mesma chave devolve o mesmo link;
  corpo diferente é `422`.
- Push ao consumidor com fila e re-tentativa (5s a 15min); pendência sinalizada
  em `pendente_de_entrega`.
- Limpeza por idade das tabelas de entrega: dedup 7 dias; fila e idempotência
  30.
- Imagem Docker publicada no GHCR a cada release:
  `docker run -p 8000:8000 ghcr.io/maxwbh/cobranca-api:latest`.
- OpenAPI declara os erros de banco (`404`, `409`, `424`, `429`, `502`, `504`).

### Alterado
- ⚠️ `POST /webhooks/{banco}` exige `WEBHOOK_TOKEN__<BANCO>` e responde `401`
  sem ele; cadastre a URL no banco com `?token=<segredo>`.
  `WEBHOOK_ALLOW_UNAUTHENTICATED=1` mantém o modo antigo na migração.
- `liquidado` só propaga após reconsulta ao banco; o evento ganha `confirmado`.
  Desliga com `WEBHOOK_CONFIRM=0`.
- Notificação repetida do banco responde `200` com `event: "duplicado"`.
  Desliga com `WEBHOOK_DEDUP=0`.
- ⚠️ `POST /cobranca`, `/carne` e `/pix` respondem `201` com `Location`;
  `PUT /pix/lote/{id}` responde `202`.
- Erro no endpoint de token do banco responde `424`, não `422`.
- `POST /credenciais` aceita certificado em PEM, além de PKCS12.

### Corrigido
- Consultar, imprimir e baixar boleto do Sicoob: as rotas de leitura aceitam
  `numero_cliente` e `codigo_modalidade` (antes iam sem conta e falhavam).
- Evento de criação de checkout do C6 chegava como `cobranca.atualizada`.
- Número de endereço com sufixo (`126A`) fazia o C6 recusar o registro.
- Boleto offline levava só o logradouro do pagador para o CNAB.
- Prazo absurdo devolvido pelo banco derrubava a rota Pix com `500`.
- Cancelar boleto no C6 podia transformar sucesso em erro.

## [2.1.1] - 2026-08-01

### Corrigido
- **`POST /bolepix` sem endereço do pagador respondia `502`.** O C6 `/v2` exige
  `city`, `state` e `zip_code`; a API mandava o endereço vazio e traduzia o `400`
  do banco em erro de servidor. Agora recusa com `422` dizendo qual campo falta,
  antes de chamar o banco.
- **Erro do banco virava `502` quase sempre.** Só `401`/`403` escapavam. Agora
  `400`/`422`/`405` do banco respondem `422` (payload do chamador), `404`
  responde `404`, `409` responde `409` e `429` responde `429` repassando
  `Retry-After`. `5xx` e status não mapeado seguem `502`; o corpo original do
  banco continua em `upstream`.

## [2.1.0] - 2026-07-31

### Adicionado
- **`POST /api/render/fatura`** — corpo livre (itens ou blocos) no topo e boleto
  abaixo, num só PDF. Passthrough: o `valor` cobrado vem no payload.

### Corrigido
- **Item duplicado no lote era impresso em silêncio** em `POST /api/render/carne`
  e `POST /api/boleto/multi` — o título sobrescrito sumia do PDF. Agora `422`
  com os identificadores repetidos.
- **`POST /jobs/boletos` respondia `500`** com identificador de item repetido.
  Agora `422`. Mesma proteção em `POST /jobs/cnab/remessas`.
- **`template` era aceito e ignorado** em `GET /api/boleto`,
  `POST /api/boleto/multi`, `POST /api/render/boleto` e `POST /jobs/boletos`:
  `classico` saía idêntico a `moderno`. Valor inválido agora responde `400`
  (`422` no job), e `carne` deixa de ser oferecido no job.
- **`instrucoes` em texto virava um caractere por linha no boleto.** Agora `\n`
  separa as linhas, no máximo 7 de 100 caracteres — acima disso, `400`.
- **`LOG_LEVEL` não tinha efeito.** Passa a definir o nível de log do uvicorn;
  valor inválido cai para `info` com aviso, sem derrubar o container.
- **Links 404 servidos no Swagger público** — `_DOC_REPO` e 5 em
  `docs/openapi.yaml` apontavam para `master`, branch que não existe.

### Alterado
- **Python mínimo 3.14 → 3.12** e engine **`pycobranca >= 1.0.2`**: wheels
  prontos, sem compilação a partir do código-fonte. Imagem em `python:3.12-slim`.

### Removido
- **Cliente pip (`python-client/`) saiu deste repositório.** Ele é um produto à
  parte, com versão própria, e o serviço nunca o importou. Quem usava
  `pip install "git+...#subdirectory=python-client"` passa a chamar a API por
  HTTP direto — a spec OpenAPI e a coleção Postman continuam aqui.

## [2.0.0] - 2026-07-28

### 🐍 Serviço único, 100% Python (engine PyCobrança)

**BREAKING:** a conexão com o **Banking Core BrCobrança (Ruby) foi
DESCONTINUADA**. A superfície offline (`/api/*`) passa a ser servida
**nativamente** pela engine [PyCobrança](https://github.com/Maxwbh/pyCobranca)
dentro do próprio processo FastAPI — um container, um processo, sem sidecar.

A v2 **não carrega o vocabulário da v1**: o que existia só por compatibilidade
foi removido (ver "Removido").

### Adicionado
- `app/core/pycob.py` — adaptador da engine (boleto, multi/carnê, remessa
  CNAB 240/400, retorno, leitura de OFX).
- `/api/*` nativo: health, info, metadata, bancos, boleto (validate/data/
  nosso_numero/PDF/multi), remessa, retorno, OFX, render/* e Swagger próprio.
- **Jobs em lote assíncrono** (`/jobs/boletos`, `/jobs/cnab/remessas`): 202 +
  `job_id`, isolamento por item, idempotência, artefatos com `sha256`, webhook
  de conclusão (HMAC) e métricas.
- **Encargos na remessa CNAB** validados e documentados: multa, juros/mora,
  desconto (1º/2º/3º), IOF, abatimento e protesto — modelo de trio
  código/tipo → valor → data, com a unidade recusada quando o layout não a
  expressa (guia `docs/api/encargos.md`, schema `Pagamento` no Swagger).
- `provider: "pycobranca"` — valor canônico do caminho offline/CNAB.
- **Validação de campos por banco** (engine PyCobrança ≥ 1.0.1): tipos,
  tamanhos, formatos, carteiras válidas, nosso número e campos especiais;
  os erros vêm em **lista** (`validation_errors`), um por campo. Inclui
  **CNPJ alfanumérico** (formato 2026). Guia: `docs/api/validacao-campos.md`.

### Alterado
- Imagem Docker `python:3.14-slim` (exigência da engine), processo único,
  usuário não-root; `git` sai da imagem (a engine vem do PyPI, não de git).
- Dependência da engine: `pycobranca>=1.0.1,<2` (PyPI) — build reprodutível.
- OFX passa a ser lido pela engine (regra de nosso número **por banco**).

### Removido
- Engine Ruby (`lib/`, `spec/`, `config/`, `config.ru`, `Gemfile*`), variantes
  de Dockerfile e o entrypoint de sidecar.
- Geração de **imagens** (JPG/PNG/TIF) — a engine emite **PDF** (`jpg/png/tif`
  respondem 400).
- `provider: "brcobranca"` — **removido**; enviar o valor antigo responde 422
  listando os válidos.
- Campo `nosso_numero_extraido` no OFX — ficou só `nosso_numero`.
- Dependência `ofxparse` (OFX agora é da engine).
- Pacote pip `boleto-cnab-client` → **`cobranca-api-client`** (import
  `boleto_cnab_client` → `cobranca_api`).

## [1.5.0] - 2026-06-17

### Adicionado

- 🧩 **Endpoints de renderização** `POST /api/render/boleto`, `/api/render/carne`
  e `/api/render/remessa`: corpo JSON e resposta normalizada (boleto → dados +
  PDF base64; carnê 3-vias A4 em PDF; remessa → conteúdo CNAB). São a superfície
  consumida pelo gateway **Boleto-API (Python)** via proxy — o `boleto_cnab_api`
  passa a atuar como **engine de renderização** (BrCobrança). Documentados no
  `openapi.yaml` (tag `Render`) e no Swagger (`/api/docs`).

### Modificado

- 📦 **brcobranca atualizado**: `12.10.2` → `12.10.3` (revision `2613452` →
  `e555745`). Corrige o template **PrawnCarne** (faltava o `autoload` de
  `PrawnCarne`/`PrawnTema` e o método `PrawnTema.texto_logo_banco`), restaurando
  o carnê 3-vias A4 sem GhostScript (`template=carne`).

### Corrigido

- 🛡️ **Robustez de campos (boleto e remessa)**:
  - Campos com default (`aceite`, `especie_documento`, `especie`, `moeda`,
    `local_pagamento`) enviados **em branco** agora caem no default do brcobrança
    (antes falhavam com "não pode estar em branco").
  - A remessa **ignora campos não suportados** pela classe do banco (ex.:
    `variacao` no CNAB 240 do Sicoob) e campos extras dentro de cada `pagamento`
    (ex.: `cedente`), em vez de gerar `500` (`NoMethodError`). Códigos de formato
    do pagamento em branco também caem no default.
  - **`bairro_sacado` ausente** não quebra mais a remessa. O brcobrança usa
    `bairro_sacado.format_size` no detalhe (ex.: BB CNAB 400) sem validar
    presença; sem o campo, dava `undefined method 'format_size' for nil` → `500`.
    Agora o campo é normalizado para `''` quando ausente.
  - **Swagger/OpenAPI em produção**: o `docs/openapi.yaml` era excluído da imagem
    pelo `.dockerignore`, então `/api/openapi.json` e `/api/docs` davam `500`.
    Agora o arquivo é incluído na imagem (`!docs/openapi.yaml`) e o endpoint tem
    fallback para uma spec mínima válida (nunca `500`).

## [1.4.1] - 2026-06-14

### Modificado

- 📦 **brcobranca atualizado**: `12.10.1` → `12.10.2` (revision `cca5f1a` → `2613452`).
  O módulo `Brcobranca::Bancos` passa a permitir **registro/remoção de bancos em
  runtime** (`Bancos.registrar`, `Bancos.classe_boleto/classe_remessa/classe_pix`),
  com bancos customizados aparecendo em `todos`/`find`/`as_json` sem afetar os 18
  bancos nativos. Inclui correção menor de metadados na gemspec. Sem mudanças no
  contrato público desta API (o `/api/bancos` continua funcionando como antes).

## [1.4.0] - 2026-06-12

### Adicionado

- 🧾 **Template de carnê** no `/api/boleto` e `/api/boleto/multi` via
  `template=carne`: gera carnê em PDF (1 via por página; no `/multi`, 3 vias por
  folha A4) usando `Brcobranca::Boleto::Template::PrawnCarne` (sem GhostScript).
- 🎨 **Tema visual** nos templates Prawn (`prawn` e `carne`) — novos campos
  **opcionais** aceitos em `data`, passados direto ao boleto (attr_accessor na
  Base do brcobranca v12.10):
  - `logo_empresa` — logo da empresa (path PNG/JPG)
  - `cor_marca` — cor da marca em hex `RRGGBB` (contraste automático)
  - `marca_dagua` — texto da marca d'água diagonal antifraude
  - `rodape_contato` — rodapé com contato da empresa
  - `fonte_ttf` — fonte TTF (UTF-8 completo)
  - `parcela_atual` / `total_parcelas` — selo "PARCELA n/N"
- 🧱 Constantes `TEMPLATES`, `PDF_ONLY_TEMPLATES` e `THEME_FIELDS` +
  helpers `template_supported?` / `pdf_only_template?` em `Config::Constants`.
- 🧪 Specs de integração `spec/integration/carne_boleto_spec.rb` (carnê single,
  carnê em lote e tema no template prawn).
- 📖 OpenAPI: parâmetro `template` documentado (`rghost`/`prawn`/`carne`) e
  campos de tema adicionados ao schema `BoletoData`.

### Modificado

- 📦 **brcobranca atualizado**: `12.9.0` → `12.10.1` (revision `fa43157` → `cca5f1a`),
  que traz PrawnCarne, PrawnTema, marca d'água, fontes TTF e fixes de PIX/QR.
- 🐳 **Docker focado em Prawn**: a imagem principal (`Dockerfile`) passa a ser a
  variante **sem GhostScript** (PDF-only, mais leve e com menor uso de memória —
  ideal para o Render Free Tier). A antiga imagem com GhostScript foi movida para
  **`Dockerfile.rghost`** (use-a para gerar JPG/PNG/TIF). O `render.yaml` e o
  `docker-compose` (serviço padrão) usam a imagem Prawn; a variante rghost fica no
  profile `rghost`.
- ⚙️ **Template padrão por ambiente**: o default de `template` em `/api/boleto` e
  `/api/boleto/multi` agora vem de `BOLETO_TEMPLATE` (helper `Constants.default_template`).
  Na imagem principal o padrão é `prawn`; na `Dockerfile.rghost`, `rghost`.

### Corrigido (herdado do brcobranca)

- 🐛 **PIX/QR Code**: correção de sobreposição QR × código de barras no Bolepix
  (Prawn e RGhost) e nível de correção de erro do QR ajustado para M (padrão BACEN).
- 🐛 **Normalização de remessa**: além do Sicoob CNAB400 (`carteira`/`convenio`),
  agora também Banco do Brasil CNAB 240/400 recebe padding automático de campos.

## [1.3.2] - 2026-06-12

### Modificado

- 📦 **brcobranca atualizado**: `12.8.1` → `12.9.0` (revision `5e85c31` → `fa43157`).

### Corrigido

- 🐛 **Remessa Sicoob (CNAB400) — `carteira`/`convenio`**: a versão 12.9.0 do
  brcobranca adiciona *setters* que normalizam os campos automaticamente
  (`carteira` → `rjust(2, '0')`, `convenio` → `rjust(9, '0')`). Isso resolve os
  erros de validação `"Carteira deve ter 2 dígitos."` e `"Convenio deve ter 9
  dígitos."` que ocorriam ao gerar a remessa Sicoob com dados que geravam o
  boleto sem problemas (a classe de boleto era mais leniente que a de remessa).
  Agora `carteira: "1"` é aceito e tratado como `"01"`.

## [1.3.1] - 2026-06-12

### Otimizações de Docker / Render Free Tier (512MB RAM)

#### Memória
- ✅ **jemalloc** ativado via `LD_PRELOAD` no `Dockerfile` e `Dockerfile.prawn`.
  Substitui o allocator padrão do musl (Alpine), que tem alta fragmentação sob
  múltiplas threads — ganho real de RAM no free tier.
- ❌ Removido `MALLOC_ARENA_MAX`: é um tunable **exclusivo do glibc** e não tinha
  efeito algum em Alpine/musl (era um no-op).
- ✅ `MALLOC_CONF` (jemalloc) e `RUBY_GC_MALLOC_LIMIT` / `RUBY_GC_OLDMALLOC_LIMIT`
  ajustados para devolver memória ociosa ao SO de forma mais agressiva.

#### Imagem mais enxuta
- ✅ `bundle clean --force` + `deployment mode` no build stage.
- ✅ `.dockerignore` exclui `python-client/`, `*.md`, `scripts/` e `Dockerfile.prawn`
  → contexto de build reduzido para ~330KB.

#### Robustez de deploy
- ✅ `tini` como PID 1 (`ENTRYPOINT`) → propaga `SIGTERM` ao Puma, garantindo
  shutdown gracioso durante deploys.
- ✅ `PUMA_WORKER_TIMEOUT=60` → evita kill do worker durante o cold start
  (wake-up do sleep no free tier).
- ✅ `config/puma.rb`: `min_threads=1` (elimina latência na 1ª requisição) e
  `preload_app!` apenas em cluster mode (workers ≥ 1).
- ✅ `HEALTHCHECK` usa `${PORT}` em vez de porta fixa.

#### render.yaml
- ✅ Valores de env como strings (padrão exigido pelo Render).
- ✅ `PORT` não é mais fixado — o Render injeta a porta e o Puma faz bind via
  `ENV['PORT']`.
- 📖 `DEPLOY.md` atualizado com as novas variáveis de ambiente e dicas de OOM.

## [1.3.0] - 2026-04-10

### Adicionado

#### Banco C6 (336) — NOVO
- ✅ `banco_c6` adicionado em `SUPPORTED_BANKS` e `CNAB400_BANKS`
- ✅ Suporte completo a geração de boletos C6 (código 336)
- ✅ Remessa e retorno CNAB 400 para Banco C6
- ✅ PIX híbrido suportado (campo `emv`)
- ✅ Fixture `banco_c6_valido` em `spec/fixtures/sample_data.json`
- ✅ Testes no `all_banks_spec.rb` incluindo PDF generation

#### PIX Híbrido documentado
- 📄 `docs/api/pix.md` — Guia completo de PIX híbrido
- 📄 Bancos com PIX: Banco do Brasil, Bradesco, Itaú, Sicoob, Caixa, Banco C6, Santander, Sicredi
- 📄 Campos `emv` e `pix_label` adicionados no schema OpenAPI `BoletoData`
- 📄 Objeto `pix` no schema `BoletoResponse`

#### Documentação brcobranca-fork.md reescrita
- 📄 Tabela completa de 18 bancos com colunas Boleto, CNAB 400, CNAB 240, PIX
- 📄 Histórico de versões do fork (v12.0 → v12.6.1)
- 📄 Métodos modernos da gem: `to_hash`, `dados_calculados`, `dados_entrada`, `dados_pix`, `valido?`, `to_hash_seguro`
- 📄 Factory methods: `Brcobranca::Remessa.criar`, `Brcobranca::Retorno.parse`
- 📄 Seção detalhada por banco com particularidades

### Modificado
- 📦 **brcobranca atualizado**: 12.6.0 → 12.6.1 (traz suporte nativo a Banco C6)
- 📖 OpenAPI v1.2.0 → v1.3.0, schema `BankCode` inclui `banco_c6`
- 📖 README.md, ARCHITECTURE.md, python-client/README.md atualizados para v1.3.0
- 📖 `docs/fields/all-banks.md` inclui seção detalhada do Banco C6

### Versão da Gem

Este release atualiza brcobranca de 12.6.0 → 12.6.1, trazendo:
- Banco C6 (336) com CNAB 400 completo
- PIX expandido (6 bancos: Bradesco, Itaú, Banco C6, Sicoob, Caixa, Banco Brasil)
- Sicoob: suporte a Carteira 9 e Layout 810
- PrawnBolepix (alternativa ao Ghostscript para PIX)

---

## [1.2.0] - 2026-04-09

### Adicionado

#### Endpoint OFX (Extrato Bancário)
- `POST /api/ofx/parse` - Parsing de arquivos OFX com retorno JSON estruturado
- Suporte a OFX v1 (SGML) e v2 (XML)
- Conversão automática de encoding Latin-1 para UTF-8
- Filtro `somente_creditos=true` para retornar apenas créditos
- Extração automática de `nosso_numero` do campo memo por banco

#### Módulo NossoNumeroExtractor
- Extração por regex para Sicoob (756), Itaú (341), BB (001), Bradesco (237), Caixa (104)
- Fallback genérico para bancos não mapeados

#### Testes
- 20 testes unitários para NossoNumeroExtractor
- 14 testes unitários para OFXParserService
- 7 testes de integração para endpoint OFX
- Fixtures OFX para Sicoob e Itaú
- **Total: 158 testes Ruby + 44 testes Python (202 passando)**

#### Documentação
- `docs/README.md` - Índice central da documentação
- `docs/api/ofx-parsing.md` - Guia detalhado do endpoint OFX
- `docs/openapi.yaml` atualizado com schemas `OfxResponse`, `OfxTransacao`, `OfxError`
- Troubleshooting reescrito com seções por endpoint incluindo OFX

### Modificado
- Gemfile: adicionada gem `ofx` para parsing de extratos bancários
- Gemfile: adicionadas gems `rspec` e `rack-test` no grupo de teste
- ErrorHandler: trata `Grape::Exceptions::ValidationErrors` e `Brcobranca::NaoImplementado` como HTTP 400
- BoletoService.create: filtra campos não suportados por banco (evita NoMethodError em Bradesco por `digito_conta`)
- BoletoService.data: normaliza contrato público (`documento_numero` → `numero_documento` alias)
- BoletoService.nosso_numero: mantém compatibilidade com `nosso_numero` como chave formatada
- BoletoService.generate_multi: valida array vazio
- RemessaService: factory method usa `**kwargs` corretamente (Ruby 3.0+)
- RemessaService: converte hashes em objetos `Brcobranca::Remessa::Pagamento`
- FieldMapper: novo mapeamento `PAGAMENTO_FIELD_MAPPINGS` (sacado → nome_sacado, etc)
- Endpoints POST retornam explicitamente status 200 para binários (boleto, remessa, retorno, multi)
- Dockerfile: `BUNDLE_WITHOUT=development:test` no runtime stage
- Dockerfile: label de versão atualizado para 1.2.0
- docker-compose: serviço test instala dev deps antes de rodar rspec
- CI workflow: tag Docker em lowercase, dependências pytest instaladas via pip install -e

### Corrigido
- Remessa: `tipo:` → `formato:` (chave correta para `Brcobranca::Remessa.criar`)
- Remessa: passagem posicional → keyword arguments em Ruby 3.0+
- Remessa: formato correto `cnab400`/`cnab240` (não apenas `400`/`240`)
- Client Python: `RetryError` convertido para `BoletoAPIError`
- Fixtures: `caixa_valido` carteira `"SR"` → `"1"`, `santander_valido` ajustado para convenio válido
- `spec_helper.rb`: forçar encoding UTF-8 para arquivos com acentos
- `all_banks_spec.rb`: correção de scoping (`let` dentro de `context.each`)

### Removido
- `docs/DEPLOY.md` (duplicado do `DEPLOY.md` na raiz)
- `docs/TODO_INTEGRACAO.md` (roadmap concluído, histórico disponível em commits)
- `docs/swagger.html` (deve ser gerado sob demanda do `openapi.yaml`)

---

## [1.1.0] - 2026-01-06

### Adicionado

#### Arquitetura Modular (Fase 1)
- ✅ Refatoração completa: de 444 linhas em 1 arquivo para 12 arquivos modulares
- ✅ `lib/boleto_api/config/constants.rb` - Constantes centralizadas
- ✅ `lib/boleto_api/services/` - Camada de serviços (BoletoService, RemessaService, RetornoService)
- ✅ `lib/boleto_api/endpoints/` - Endpoints separados por domínio
- ✅ `lib/boleto_api/middleware/` - Error handler e request logger

#### Cliente Python (Fase 3)
- ✅ `pyproject.toml` - Configuração moderna PEP 517/518
- ✅ `types.py` - TypedDict para tipagem estática (BoletoDataDict, BoletoResponseDict, etc.)
- ✅ Suite de testes pytest completa (test_client.py, test_models.py, test_exceptions.py, test_types.py)
- ✅ Compatibilidade com Python 3.8+ via typing_extensions

#### Infraestrutura (Fase 4)
- ✅ Testes de integração: `spec/integration/` (remessa, retorno, multi_boleto)
- ✅ Documentação OpenAPI 3.0: `docs/openapi.yaml`
- ✅ Interface Swagger UI: `docs/swagger.html`
- ✅ Docker multi-stage build otimizado (~150MB)

#### Integração brcobranca v12.5+ (Fase 5)
- ✅ BoletoService usa `boleto.to_hash` e `dados_calculados`
- ✅ RemessaService usa `Brcobranca::Remessa.criar` factory method
- ✅ RetornoService usa `Brcobranca::Retorno.parse` com detecção automática
- ✅ Fallback mantido para versões anteriores da gem

### Modificado
- 📦 Gemfile atualizado para usar fork @maxwbh do brcobranca
- 📝 TODO_INTEGRACAO.md - Todas as 5 fases concluídas
- 🔧 Services refatorados para usar novos métodos da gem

### Repositórios
- brcobranca: https://github.com/Maxwbh/brcobranca (v12.5.0)
- boleto_cnab_api: https://github.com/Maxwbh/cobranca-api (v1.1.0)

---

## [1.0.0] - 2025-11-27

### Adicionado
- 🎉 Versão inicial estável
- ✅ Suporte completo para 6+ bancos brasileiros
- ✅ API REST com Grape framework
- ✅ Endpoints para validação, geração de dados e PDF
- ✅ Mapeamento automático `numero_documento` ↔ `documento_numero`
- ✅ Logs estruturados com timestamps e tempo de processamento
- ✅ Tratamento seguro de métodos que podem não existir em todos os bancos
- ✅ Testes automatizados com RSpec para múltiplos bancos
- ✅ Docker e Docker Compose para desenvolvimento
- ✅ Configuração otimizada para Render Free Tier
- ✅ Documentação completa de campos por banco
- ✅ Guia de deploy detalhado
- ✅ Health check endpoint

### Bancos Suportados
- Banco do Brasil (001)
- Sicoob (756)
- Bradesco (237)
- Itaú (341)
- Caixa Econômica Federal (104)
- Santander (033)
- Sicredi (748)
- Banrisul (041)
- Banestes (021)
- BRB (070)

### Endpoints
- `GET /api/health` - Health check
- `GET /api/boleto/validate` - Validar dados do boleto
- `GET /api/boleto/data` - Obter dados completos sem gerar PDF
- `GET /api/boleto/nosso_numero` - Gerar nosso número
- `GET /api/boleto` - Gerar boleto (PDF/JPG/PNG/TIF)
- `POST /api/boleto/multi` - Gerar múltiplos boletos
- `POST /api/remessa` - Gerar arquivo de remessa CNAB
- `POST /api/retorno` - Processar arquivo de retorno CNAB

### Segurança
- ✅ Validação de tipos de parâmetros
- ✅ Tratamento robusto de erros
- ✅ Logs sem informações sensíveis
- ✅ Execução como usuário não-root no Docker

### Performance
- ✅ Otimizações para 512MB RAM (Render Free Tier)
- ✅ Puma com 1 worker e até 5 threads
- ✅ MALLOC_ARENA_MAX=2 para reduzir uso de memória
- ✅ Build Docker otimizado

### Documentação
- ✅ README completo e profissional
- ✅ Guia de campos por banco
- ✅ Exemplos práticos Python/Ruby
- ✅ Troubleshooting detalhado
- ✅ Deploy guide para Render
- ✅ Documentação de API inline

### Testes
- ✅ Suite completa com RSpec
- ✅ Testes de integração para todos os bancos
- ✅ Fixtures com dados válidos
- ✅ Cobertura de casos de erro
- ✅ Testes de mapeamento de campos

---

## Tipos de Mudanças

- `Adicionado` - Novas funcionalidades
- `Modificado` - Mudanças em funcionalidades existentes
- `Obsoleto` - Funcionalidades que serão removidas
- `Removido` - Funcionalidades removidas
- `Corrigido` - Correção de bugs
- `Segurança` - Correções de vulnerabilidades

---

**Formato:** [MAJOR.MINOR.PATCH]
- **MAJOR** - Mudanças incompatíveis na API
- **MINOR** - Novas funcionalidades compatíveis
- **PATCH** - Correções de bugs compatíveis

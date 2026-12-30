---
title: Novidades regulatórias 2027 — o que muda para a API
description: Cobrança híbrida (Res. BCB 587), split payment do IBS/CBS, duplicata escritural, Pix Automático e MED 2.0, com o impacto em cada banco integrado.
---

# Novidades regulatórias 2027 — o que muda para a API

Levantamento de 29/12/2026. O que vem do **texto oficial** está citado entre
aspas, com o artigo. O que vem de imprensa ou de consultoria está marcado como
tal, porque as datas divergem entre as fontes. Nada aqui está implementado:
cada item termina no que **falta medir** antes de virar código.

| Tema | Vigência | Bancos integrados atingidos | Prioridade |
|---|---|---|---|
| [Cobrança híbrida](#cobrança-híbrida--res-bcb-587) | **1º/02/2027** | C6 (Bolepix), Inter, Sicoob | **alta** — data marcada |
| [Pix Automático](#pix-automático) | 1º/07/2027 | C6, Inter, Sicoob | média |
| [Split payment IBS/CBS](#split-payment-do-ibscbs) | 2º semestre de 2027 | todos (Pix, boleto) | acompanhar |
| [Duplicata escritural](#duplicata-escritural) | jun/2027 → jun/2028 | indireto | acompanhar |
| [MED 2.0](#med-20) | em vigor desde 02/2026 | C6, Inter, Sicoob | baixa |

## Cobrança híbrida — Res. BCB 587

A [Resolução BCB nº 587, de 18/09/2026](https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o%20BCB&numero=587),
cria no Regulamento do Pix o art. 11-AA: boleto e QR Pix no mesmo documento,
que até aqui os bancos faziam sem regra. Vigora em **1º de fevereiro de 2027**
(art. 5º, I).

O que o texto diz:

- **Só com cobv.** "A cobrança híbrida aplica-se exclusivamente ao Pix Cobrança
  com vencimento" (§ 2º). Um QR de cobrança imediata (`cob`) ou de chave
  estática não é cobrança híbrida.
- **Quais boletos.** O comum e o dinâmico, este "desde que não esteja vinculado
  a ativo financeiro objeto de escrituração, de registro ou de depósito
  centralizado" (§ 3º) — ou seja, boleto de duplicata registrada fica fora.
- **Facultativa para o banco.** "A oferta da cobrança híbrida é facultativa
  para o participante prestador de serviços de pagamento do usuário recebedor"
  (§ 4º). Nenhum dos três bancos é obrigado a manter o híbrido.
- **Mesmo banco nos dois.** O PSP do Pix "deve ser a mesma instituição emissora
  do boleto" (§ 5º).
- **Pagou pelo boleto.** O banco "deve providenciar o cancelamento do Pix
  Cobrança correspondente" (§ 7º), e um Pix que chegue depois é rejeitado
  quando "a cobrança híbrida já tiver sido paga por meio do arranjo de
  pagamento do boleto" (art. 39, V).
- **Pagou duas vezes.** Se o Pix liquidou com o boleto já pago, o banco "deve
  devolver a totalidade dos recursos ao usuário pagador, usando recursos
  próprios, em até vinte e quatro horas após a liquidação do Pix Cobrança"
  (art. 41-A, § 3º).
- **Duplicata vinculada depois.** Se o Pix liquidou com o boleto dinâmico já
  vinculado a ativo financeiro, o banco garante os recursos ao beneficiário do
  boleto, com recursos próprios (§ 8º).

### O que muda nesta API

Hoje a resposta diz `liquidado`, sem dizer **por qual meio**, e o contrato
normalizado não tem evento para o Pix cancelado nem para a devolução de
duplicidade. A partir de fevereiro os três bancos podem devolver as três
situações abaixo, e o consumidor precisa distinguir:

| Situação | Hoje | Proposta |
|---|---|---|
| Liquidado pelo boleto | `status: liquidado` | `liquidado_via: "boleto"` |
| Liquidado pelo Pix | `status: liquidado` | `liquidado_via: "pix"` |
| Pix cancelado porque o boleto foi pago | não normalizado | evento `cobranca.pix_cancelado` |
| Pix duplicado devolvido em 24 h | não normalizado | evento `cobranca.pix_devolvido`, com o `e2eid` |

O dinheiro não passa pela API (régua de escopo do
[roadmap](roadmap-providers.md)): ela só **traduz** o que o banco informa.
Cancelamento e devolução são do banco.

### O que falta medir, banco por banco

| Banco | Rota do híbrido | Hoje no código | A conferir |
|---|---|---|---|
| C6 | `POST /v2/bank_slips` (Bolepix) | EMV devolvido pelo banco, QR dinâmico vinculado ao título (`c6.py`, `_bolepix_out`) | **cobv: sim** (medido, abaixo). Falta: o C6 mantém o Bolepix depois de 1º/02? Como informa o meio de liquidação e a devolução? |
| Inter | `/cobranca/v3/cobrancas` | `pixCopiaECola` na emissão | **cobv: sim**; o meio vem em `origemRecebimento` (medido, abaixo). Falta: rodar os casos BH no sandbox |
| Sicoob | `/cobranca-bancaria/v3` | `pixCopiaECola`/`qrCode` quando a conta tem chave Pix | **não medível no sandbox** (mock de schema); o exemplo da spec aponta para cobv (abaixo). Falta: spec com login ou conta real |

#### C6 — medido em 30/12/2026 ([#81](https://github.com/Maxwbh/cobranca-api/issues/81))

Fonte: a evidência do sandbox de 26/08/2026
([`docs/homologacao/evidencia-sandbox-c6.json`](../homologacao/evidencia-sandbox-c6.json)),
casos BP_01_01 a BP_04.

| Pergunta | Resposta | Prova |
|---|---|---|
| O QR do Bolepix é uma **cobv**? | **Sim** | o EMV aponta para a location `qrcode-h.c6pix.com/qrs2/v2/cobv/…` nos quatro casos BP. Na mesma evidência, a cob imediata usa `qrs1/v2/…` (P_01) e a cobv avulsa `qrs1/v2/cobv/…` (P_02): a location distingue os dois tipos |
| O Bolepix diz o txid da cobv? | **Provável**: `payment_method.pix.reference` | 35 caracteres alfanuméricos, o formato de txid; consultá-lo como cobv é o caso `BH_01` do roteiro, ainda não executado |
| O que acontece com a cobv quando o boleto é cancelado? | não medido | caso `BH_02`: consulta a cobv depois do BP_04 |
| Como o C6 informa **por qual meio** a cobrança foi liquidada? | não medido | a resposta do Bolepix não traz campo de pagamento; o webhook normalizado lê só `payments[0].date` e `amount`. O roteiro v3.0 não tem caso que pague a cobrança no sandbox |
| Como informa o cancelamento do Pix e a devolução do duplicado? | não medido | idem |
| O C6 mantém o Bolepix depois de 1º/02/2027? | não medido | o portal (`developers.c6bank.com.br/apis/bolepix`) responde `403` sem login, e as specs não são versionadas aqui (ver [c6-rest.md](c6-rest.md)) |

**Para fechar o C6:**
1. rodar `scripts/homologacao_c6.py BP_01_01 BP_02 BH_01 BP_04 BH_02` na janela do sandbox (seg–sex, 7h–23h) e anexar a evidência. O BP_04 depende de a CIP ter processado o registro (ver o [README da homologação](../homologacao/README.md)): só vale o BH_02 de um cancelamento que respondeu 2xx;
2. ler, com login, a spec do Bolepix e a de notificações, procurando o campo do meio de pagamento, o `e2eid` e a devolução;
3. perguntar ao C6 se o Bolepix continua depois de 1º/02/2027, já que a oferta é facultativa (§ 4º).

#### Inter — medido em 30/12/2026 ([#82](https://github.com/Maxwbh/cobranca-api/issues/82))

Fontes: a evidência do sandbox de 26/08/2026
([`evidencia-sandbox-inter.json`](../homologacao/evidencia-sandbox-inter.json)) e a
spec publicada da API Cobrança (Boleto com Pix), com os campos extraídos em
[`evidencia-cobranca-hibrida-inter.json`](../homologacao/evidencia-cobranca-hibrida-inter.json).

| Pergunta | Resposta | Prova |
|---|---|---|
| O QR do boleto híbrido é uma **cobv**? | **Sim** | o EMV aponta para `cdpj-sandbox.partners.uatinter.co/pj-s/v2/cobv/…` (B_01, B_02, C_01); a cob imediata vem em `pj-s/v2/…`, sem `cobv` (P_01). A spec diz o mesmo: sem `formasRecebimento`, a cobrança sai com o boleto e "o PIX cobrança com vencimento" |
| O Inter diz o txid da cobv? | **Sim**: `pix.txid` | na consulta e no callback (`^[a-zA-Z0-9]{26,35}$`) |
| Por qual meio a cobrança foi paga? | **`origemRecebimento`**: `BOLETO` ou `PIX` | na consulta da cobrança e em cada item do callback |
| Dá para medir no sandbox? | **Sim** | `POST /cobrancas/{codigoSolicitacao}/pagar` com `pagarCom` `PIX` ou `BOLETO`, exclusivo do sandbox, dispara o callback. Casos `BH_01` a `BH_05` do roteiro, ainda não executados |
| Pix depois do boleto pago (art. 39, V) | não medido | caso `BH_05` |
| Cancelamento do Pix e devolução do duplicado | não medido | a spec não tem campo de devolução na cobrança; o `situacao` do callback não tem estado para ela |

**Achados que a medição trouxe, fora da cobrança híbrida:**
- **o webhook de cobrança do Inter era recusado — corrigido.** A spec declara o
  corpo do callback como **array** de `CallbackCobranca`, e `/webhooks/inter`
  respondia `422` ("deve ser um objeto JSON; recebido: list"); o Inter tenta
  mais quatro vezes e desiste. Agora cada item vira um evento, com dedup,
  confirmação no banco e entrega por item, e a resposta é a lista dos eventos;
- **o `valor` do evento saía nulo — corrigido.** O normalizador lia
  `valorNominal`, que o callback não tem; agora lê `valorTotalRecebido`;
- **`formasRecebimento` sai como a string `"BOLETO_PIX"`.** A spec define uma
  lista com `BOLETO`, `PIX` e `SEM_FORMA_PAGAMENTO`; o sandbox aceitou e devolveu
  o QR, mas o valor não está no contrato.

**Para fechar o Inter:**
1. rodar `scripts/homologacao_inter.py BH_01 BH_02 BH_03 BH_04 BH_05` com a credencial do sandbox e anexar a evidência;
2. cadastrar no Inter a rota com tenant (`/webhooks/inter/{tenant_id}`) e conferir que o callback do `BH_01` chega como evento.

#### Sicoob — medido em 30/12/2026 ([#83](https://github.com/Maxwbh/cobranca-api/issues/83))

Fonte: a evidência do sandbox de 26/08/2026
([`evidencia-sandbox-sicoob.json`](../homologacao/evidencia-sandbox-sicoob.json)).
O sandbox do Sicoob é **mock de schema**: devolve o exemplo da spec, sem relação
com o que foi enviado. O que ele mostra é o **contrato**, não o comportamento.
O portal (`developers.sicoob.com.br/portal/`) responde `403` com a página de
"Acesso Bloqueado" do WAF.

| Pergunta | Resposta | Prova |
|---|---|---|
| O QR do boleto híbrido é uma **cobv**? | **provável, pelo contrato** | o `qrCode` que o mock devolve na consulta (B_02) e na segunda via (B_03) aponta para `pix.sicoob.com.br/qr/payload/v2/cobv/…` — é o exemplo da spec, o mesmo nos dois casos. Nenhum boleto real foi emitido |
| O Sicoob diz o txid da cobv? | não medido | a consulta do boleto não traz `txid`; só o EMV |
| Por qual meio a cobrança foi paga? | não medido | a consulta do mock não tem campo de meio de pagamento, e o boleto **não tem webhook** — a conciliação é por polling (`GET /cobranca/{id}`). O Pix da cobv pode chegar pelo webhook Pix por chave (`pix.recebido`), mas isso não foi verificado |
| Cancelamento do Pix e devolução do duplicado | não medido | idem |

**Achado que a medição trouxe, fora da cobrança híbrida:**
- **a consulta do boleto perdia o QR — corrigido.** O Sicoob devolve o EMV em
  `qrCode`; a emissão lia `pixCopiaECola` ou `qrCode`, mas a consulta lia só
  `pixCopiaECola`. No B_02, `pix_copia_cola` saía `null` com o `qrCode` presente
  no `raw` — e o polling de liquidação é justamente a consulta. A segunda via
  (B_03) tinha o mesmo defeito. Agora a consulta e a segunda via leem os dois
  campos, como a emissão.

**Para fechar o Sicoob:**
1. ler a spec da Cobrança Bancária v3 com login no portal, fora do WAF,
   procurando o meio de liquidação e o vínculo boleto–cobv;
2. emitir um boleto híbrido com uma conta real (credencial `producao`) e
   conferir se o Pix pago chega pelo webhook Pix por chave, com o txid da cobv.

Sem essa medição, o campo `liquidado_via` seria palpite. O primeiro passo é ler
o contrato de cada banco (ou o que o sandbox devolve) e registrar aqui.

## Split payment do IBS/CBS

A Lei Complementar 214/2025 prevê separar o IBS e a CBS **na liquidação** do
pagamento. Segundo a imprensa e as consultorias (não há norma de arranjo
publicada):

- testes em 2026, sem recolhimento real
  ([Contábeis](https://www.contabeis.com.br/noticias/78421/split-payment-tera-testes-em-2026-mas-implantacao-sera-gradual/));
- início no **2º semestre de 2027**, opcional e só entre empresas, em Pix,
  boleto, TED e TEF
  ([Brasil 61](https://brasil61.com/n/reforma-tributaria-split-payment-sera-testado-em-operacoes-entre-empresas-em-2027-bras2617158.amp),
  [Machado Meyer](https://www.machadomeyer.com.br/pt/inteligencia-juridica/publicacoes-ij/tributario-ij/split-payment-o-que-as-empresas-devem-fazer-agora-para-se-preparar-para-o-novo-modelo-de-arrecadacao-do-ibs-e-da-cbs));
- no boleto, na cobv e no Pix Automático, os dados vêm de quem vende
  ([Finsiders](https://finsidersbrasil.com.br/regulamentacao/split-payment-2027-regulamento-cbs-ibs-reforma-tributaria/)).

**Para esta API:** a régua de escopo vale — a API não calcula imposto. Se os
bancos passarem a exigir dados fiscais na emissão, a API **repassa** os campos.
Nenhum banco integrado publicou esses campos ainda. **Ação:** acompanhar os
portais do C6, do Inter e do Sicoob; nada a implementar antes disso.

## Duplicata escritural

Obrigatória por porte, segundo cronograma atribuído ao BC: grandes empresas em
jun/2027, médias em dez/2027, pequenas em jun/2028
([InfoMoney](https://www.infomoney.com.br/?p=3408072),
[Times Brasil](https://timesbrasil.com.br/empresas-e-negocios/duplicata-escritural-empresas-aceleram-adaptacao-ao-sistema/)).
Registradoras autorizadas: B3, CERC e Núcleo
([DGABC](https://www.dgabc.com.br/noticia/4332379/cronograma-do-bc-para-duplicatas-escriturais-preve-implementacao-escalonada-ate-junho-de-2028)).

**Para esta API:** o registro é feito na registradora, não na API do banco —
fora de escopo. O ponto de contato é a cobrança híbrida: boleto vinculado a duplicata
registrada não pode ser híbrido (art. 11-AA, § 3º, II).

## Pix Automático

A mesma Res. BCB 587, em **1º/07/2027** (art. 5º, II):

- Pix Automático passa a valer a partir de **conta-salário**, e é a única
  forma de Pix que sai dela (art. 3º);
- as jornadas de autorização do art. 11-S passam a valer para todos os
  pagadores, com exceção de duas na conta-salário;
- os bancos devem agir contra recebedores que enviem "solicitações excessivas
  de autorização" — segundo
  [Cescon Barrieu](https://cesconbarrieu.com.br/resolucao-bcb-no-587-2026-novas-obrigacoes-e-impactos-para-participantes-do-pix/),
  sem data no resumo.

Antes disso, em **1º/02/2027** (art. 5º, I): o Pix Automático é rejeitado
quando a ordem diverge dos parâmetros da cobrança que a originou (art. 39, IV).

**Para esta API:** recusas novas podem chegar nas rotas de
[Pix Automático](pix-automatico.md). **Ação:** quando aparecerem, mapear o
código de cada banco no erro normalizado.

## MED 2.0

Em vigor desde 02/02/2026
([InfoMoney](https://www.infomoney.com.br/minhas-financas/med-2-0-passa-a-ser-obrigatorio-em-todas-as-plataformas-que-oferecem-pix/)):
a vítima de fraude pede a devolução pelo app, e o rastreamento segue o
dinheiro por várias contas. Para o recebedor, isso chega como **devolução**
de um Pix recebido.

**Para esta API:** a devolução já é consultável em
`GET /pix/recebidos/{e2eid}/devolucao/{id}`. **Ação:** conferir se o webhook
`pix.recebido` de cada banco distingue a devolução por MED da devolução pedida
pelo próprio recebedor.

## O que não foi encontrado

- Mudança da Febraban no boleto em 2026 — os resultados eram da Nova
  Plataforma de Cobrança (2016–2018).
- Novidades nas APIs do C6, do Inter e do Sicoob.
- Data confirmada do Pix Parcelado.

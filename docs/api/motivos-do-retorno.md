---
title: "Motivos de rejeição no retorno CNAB, banco a banco"
description: "Por que o banco recusou o título: em que campo vem o motivo no retorno CNAB 240/400, de que posição do arquivo ele sai e qual tabela traduz o código, banco a banco."
---

# Motivos do retorno — por que o banco recusou

> Versão do serviço: `GET /api/metadata`.
> 🕒 Revisado em 2026-12-14 contra a engine **pyCobrança 1.1.3**, banco a
> banco. Cada posição abaixo é a que a engine lê, conferida pela engine contra
> o manual do banco, e `gateway/tests/test_motivos_do_retorno.py` falha se a
> página e a engine divergirem. Os exemplos de resposta são de arquivos reais.

Esta página é para quem integra **outro sistema** ao `POST /api/retorno`: ERP,
conciliação, régua de cobrança. Ela responde três perguntas:

1. **Em que campo** da resposta vem o motivo.
2. **De onde** do arquivo ele sai, banco a banco.
3. **Que tabela** traduz o código. Na maioria dos casos não é a da FEBRABAN.

## O campo: `motivos`, e não `motivo_ocorrencia`

Cada item do retorno tem **três** campos sobre a ocorrência:

| Campo | O que é | Exemplo |
|---|---|---|
| `codigo_ocorrencia` | **O que** aconteceu, em código | `"03"` |
| `motivo_ocorrencia` | O mesmo, **em texto**: o rótulo do código no vocabulário daquele banco | `"Entrada rejeitada"` |
| `motivos` | **Por que** aconteceu: os códigos do motivo, como o banco gravou | `["05"]` |

Resposta real ao retorno CNAB 400 do Sicoob (um título pago e um recusado):

```json
[
  {
    "nosso_numero": "000000002461",
    "codigo_ocorrencia": "06",
    "motivo_ocorrencia": "Liquidação normal",
    "layout_generico": false
  },
  {
    "nosso_numero": "000000002472",
    "codigo_ocorrencia": "03",
    "motivo_ocorrencia": "Entrada rejeitada",
    "motivos": ["05"],
    "layout_generico": false
  }
]
```

*(Campos de data e valor omitidos aqui. A resposta traz todos.)*

- **`motivos` é sempre lista**, mesmo no banco que grava um código só (Sicoob,
  Safra, Unicred) ou texto livre (Inter, BRB). O consumidor trata um tipo só.
- **Sem motivo, a chave não vem.** Faixa em branco ou zerada não é motivo. A
  liquidação do Sicoob grava `00` e a do Safra `000`, e nenhuma das duas vira
  `motivos`.
- **No CSV** (`formato=csv`), a coluna *Motivos* traz os códigos separados por
  vírgula (`37, 48`).

> ⚠️ **Vindo do BRCobrança: o mesmo nome mudou de sentido.** No BRCobrança,
> `motivo_ocorrencia` era a **lista de códigos do motivo** (`["37", "48"]`).
> Nesta API, `motivo_ocorrencia` é o **rótulo da ocorrência**
> (`"Entrada rejeitada"`), e os códigos estão em **`motivos`**.
>
> Uma integração que migrou e continuou lendo `motivo_ocorrencia` recebe um
> texto plausível e perde o motivo, sem erro nenhum. Até 12/2026 a API nem
> tinha `motivos`: a engine lia os códigos e a resposta os descartava. O campo
> chegou com a pyCobrança 1.1.3, que também corrigiu a faixa de cinco bancos.

## Que tabela traduz o código

**O código do motivo não tem sentido sozinho.** Ele depende de três coisas:

1. **Do layout.**
   - **CNAB 240:** a FEBRABAN padroniza a tabela de motivos (nota **C047** do
     layout padrão), e os bancos a seguem com extensões próprias.
   - **CNAB 400:** **não há tabela comum.** Cada banco publica a sua no próprio
     manual, e o mesmo `"05"` significa coisas diferentes em bancos diferentes.
     **Não traduza motivo de CNAB 400 pela tabela da FEBRABAN.**
2. **Do banco.** Mesmo no 240, um banco pode acrescentar ou redefinir códigos.
   Na dúvida, vale o manual do banco.
3. **Da ocorrência.** O mesmo campo carrega coisas diferentes conforme o
   `codigo_ocorrencia`:
   - numa rejeição (`03`, `26`, `30`…), é **o erro**;
   - numa liquidação (`06`, `17`…), é **o canal ou a forma** do pagamento;
   - numa baixa (`09`…), é **a razão da baixa**.

   Exemplo real: o retorno CNAB 240 da Caixa traz `motivos: ["02", "01", "01"]`
   em títulos **liquidados**. Ali não há erro nenhum: são os códigos da
   liquidação.

**Regra para quem mapeia:** a chave de tradução é
**(banco, layout, código de ocorrência, código do motivo)**, nunca só o
código do motivo.

A API **não traduz** os motivos, de propósito. A tradução exige a tabela de
cada banco, e um rótulo errado seria pior do que o código cru. O código cru
continua conferível no manual.

## CNAB 400

Posições em base 1, como nos manuais. **Formato** é como a engine recorta a
faixa:

- **pares**, **trios**, **quádruplas**: códigos de 2, 3 ou 4 posições,
  descartando os que valem zero;
- **único**: a faixa inteira é um código só;
- **texto**: motivo por extenso;
- **bandeiras**: cada posição é um erro (ver o Banco do Nordeste).

| Banco | Cód | Onde no arquivo | Formato | Chega em `motivos`? | Manual conferido pela engine |
|---|:---:|---|---|:---:|---|
| Banco do Brasil | 001 | 87–88 | pares (descarta zeros) | ✅ | CBR643, convênios de 7 posições (jul/2023), campo 14 e nota 05¹ |
| Banco do Nordeste | 004 | 280–394 | bandeiras, só em registro rejeitado² | ✅ | *Novo Manual Leiaute CNAB 400* v2.0 (15/07/2011), notas 7 e 8 |
| Santander | 033 | 137–145 | trios (até 3 códigos) | ✅ | H7800 v2.38 (out/2026), nota 31 |
| Banrisul | 041 | 383–392 | pares, nas ocorrências 03, 16 e 18 | ✅ | Leiaute CNAB 400 Padrão Febraban, ed. 06-2 (jul/2015), item 3.6 |
| BRB | 070 | 365–394 | texto (ex.: "CEP inválido") | ✅ | *BRB Cobrança — Manual e Leiautes* v077 (maio/2017) |
| Inter | 077 | 241–380 | texto livre, quando a ocorrência é `03` | ✅ | Manual CNAB 400 V9 (06/07/2026), seção 5.2³ |
| CrediSIS | 097 | a engine não lê motivo | — | ❌ | o layout não tem o campo |
| Unicred | 136 | 319–326 | único (código de 2 ou 3 dígitos) | ✅ | *Layout de Retorno de Boletos – CNAB 400* (Unicred do Brasil)⁴ |
| Bradesco | 237 | 319–328 | pares (até 5) | ✅ | Manual 4008.524.0121, versão 11 |
| Banco C6 | 336 | 378–393 | quádruplas (até 4) | ✅ | *Layout de Arquivos CNAB 400* v2.7 (jul/2025), campo 143, nota 13 |
| Itaú | 341 | 378–385 | pares (até 4)⁵ | ✅ | *Layout de Arquivos – CNAB 400* (jan/2017), nota 20 |
| Safra | 422 | 105–107 | único (código de rejeição, 3 posições) | ✅ | Leiaute de Arquivos Safra, Cobrança CNAB 400, seção 6.2 |
| Sicredi | 748 | 319–328 | pares (até 5) | ✅ | Manual CNAB 400 v2.4 (26/09/2022), seção 9.2 · retorno real |
| Sicoob | 756 | 81–82 | único (código de baixa/recusa) | ✅ | `Layout_Cobranca_CNAB400.xls` (portal Sicoob, 19/05/2025) · retorno real |

A fonte de cada manual, com link e seção, está em
[Fontes oficiais da engine](https://github.com/Maxwbh/pyCobranca/blob/main/docs/bancos/fontes-oficiais.md).

¹ **Banco do Brasil:** a faixa traz a natureza do recebimento e, no comando
`03`, o motivo da recusa. A engine conferiu a faixa do motivo, mas **não o
mapa de retorno do BB inteiro**: o único retorno real do BB que ela tem lê o
nosso número errado. Confira um retorno real antes de conciliar pelo BB.

² **Banco do Nordeste:** a faixa não guarda códigos. Cada posição é um erro da
"Tabela de Erros" do manual: um `1` na posição 280 é o erro `01`, na 281 o
`02`, e assim até o `77`. A API devolve os números dos erros marcados
(`["02", "05"]`). Isso só vale em registro **rejeitado**, que volta com o
código do serviço original acrescido de 50 (`51` = entrada rejeitada). Em
qualquer outra ocorrência, não há `motivos`. Até a engine 1.1.2, a faixa crua
saía também na liquidação, onde o banco grava outra coisa.

³ **Inter:** a engine tem só uma fixture montada a partir do manual, e nenhum
retorno real.

⁴ **Unicred:** o mapa foi conferido contra o manual, mas **nunca foi
exercitado por um retorno real**. O arquivo de teste que se dizia do Unicred é
um retorno do Banco do Brasil.

⁵ **Itaú:** os códigos vêm nas rejeições (`03`, `15`, `16`, `17` e `18`). Na
confirmação de entrada (`02`), a mesma faixa pode trazer uma mensagem
informativa (tabela 10 do manual), e não um erro.

**Citibank (745), Banestes (021) e HSBC (399)** não têm mapa de retorno 400
próprio na engine. O arquivo é lido pelo layout de reserva, que é o do Itaú
(378–385), e cada item sai com `layout_generico: true`. Nesse caso, `motivos`
sai de posições que podem não ser as daquele banco. Trate como suspeito.

## CNAB 240

O motivo fica no **segmento T**: até cinco códigos de 2 posições. Os
significados seguem a tabela C047 da FEBRABAN, que depende da ocorrência.

| Banco | Cód | Onde no arquivo | Chega em `motivos`? | Observação |
|---|:---:|---|:---:|---|
| Santander | 033 | segmento T, 209–218 | ✅ | H7815 v8.5 (fev/2026), notas 40-A e 40-C. Até a engine 1.1.2, a faixa estava invertida e o motivo nunca era lido. Retorno real: liquidação com `["04"]` |
| Ailos | 085 | segmento T, 214–223 | ✅ | posição do padrão FEBRABAN. Retorno real: liquidação com `["03"]` |
| Caixa | 104 | segmento T, 214–223 | ✅ | posição do padrão FEBRABAN. Retorno real: liquidação com `["02", "01", "01"]` |
| Sicredi | 748 | segmento T, 214–223 | ✅ | posição do padrão FEBRABAN |
| Sicoob | 756 | segmento T, 214–223 | ✅ | posição do padrão FEBRABAN. Retorno real: liquidação com `["03"]` |
| Banco do Brasil | 001 | segmento T, 214–223 | ✅ | sem mapa 240 próprio: `layout_generico: true` |
| Unicred | 136 | segmento T, 214–223 | ✅ | sem mapa 240 próprio: `layout_generico: true` |

Na conferência de 14/12/2026, a engine releu o manual 240 só do Santander. Nos
demais, a posição 214–223 é a do layout padrão FEBRABAN, e os retornos reais
de Ailos, Caixa e Sicoob a confirmam na prática.

## Para quem integra

1. Leia o motivo de **`motivos`**. `motivo_ocorrencia` é o rótulo da
   ocorrência.
2. Trate `motivos` como **opcional**: a chave só vem quando o arquivo traz
   motivo.
3. Monte a tradução com a chave **(banco, layout, ocorrência, motivo)**:
   - **CNAB 240:** parta da tabela C047 da FEBRABAN e sobreponha o manual do
     banco.
   - **CNAB 400:** use a tabela do manual de **cada** banco.
4. Para **código desconhecido**, guarde o código cru e mostre-o. Não caia num
   rótulo genérico.
5. Com **`layout_generico: true`**, o motivo pode ter vindo da posição errada.
   Não automatize decisão em cima dele.

---

**Mantido por:** Maxwell da Silva Oliveira ([@maxwbh](https://github.com/maxwbh)) — [M&S do Brasil](https://msbrasil.inf.br)

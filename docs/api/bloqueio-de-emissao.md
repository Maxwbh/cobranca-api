---
title: "Bloqueio de emissão no sistema consumidor (exemplo: HU-06)"
description: "Como um sistema que consome a Cobranca-API bloqueia a emissão de boleto por regra de negócio própria, como o reajuste pendente da HU-06, e como validar."
---

# Bloqueio de emissão no sistema consumidor

> 🕒 Escrita em 2026-12-17. O código desta página é executado por
> `gateway/tests/test_bloqueio_de_emissao.py`: se um exemplo parar de
> funcionar, o teste falha.

> **A HU-06 não é desta API.** "Bloqueio de boleto por reajuste" é uma
> história de usuário de outro sistema, de outro dono: o sistema de gestão de
> contratos que consome a Cobranca-API. Esta página mostra **onde** e **como**
> um consumidor encaixa uma regra desse tipo antes de chamar a API. A regra da
> HU-06 aparece como exemplo, reescrita aqui de forma independente.

## Por que a API não bloqueia

A Cobranca-API emite **o que recebe**. Ela não conhece contrato, ciclo de
reajuste, índice de correção nem a parcela do consumidor. Um boleto com valor
desatualizado chega à API como um boleto válido, e ela o gera.

Por isso a regra de negócio que decide **se** um boleto pode ser emitido fica
no consumidor, **antes da chamada**. Depois que o boleto sai, o valor está no
PDF ou registrado no banco, e a trava já não adianta.

## Onde colocar a trava

Antes de **toda** rota que transforma um valor em cobrança. Uma trava em só uma
delas deixa as outras passarem.

| Rota | Caminho | O que sai |
|---|---|---|
| `POST /cobranca` | online | boleto registrado no banco |
| `POST /bolepix` | online | boleto com Pix registrado no banco |
| `POST /carne` | online | carnê, várias parcelas registradas no banco |
| `POST /pix` | online | cobrança Pix |
| `POST /checkout` | online | link de pagamento com cartão |
| `POST /jobs/boletos` | online | lote assíncrono de boletos |
| `POST /jobs/cnab/remessas` | online | lote assíncrono de remessas |
| `GET /api/boleto` | offline | PDF do boleto |
| `GET /api/boleto/data` | offline | linha digitável, código de barras e nosso número |
| `POST /api/boleto/multi` | offline | PDF com vários boletos |
| `POST /api/remessa` | offline | arquivo de remessa CNAB |
| `POST /api/render/boleto` | offline | PDF de um boleto já montado |
| `POST /api/render/carne` | offline | PDF de um carnê já montado |

As rotas **online** são as mais sensíveis: o boleto fica registrado no banco
com o valor que foi enviado.

## A regra, como exemplo (HU-06)

A HU-06 bloqueia a emissão quando um reajuste de contrato venceu e ainda não
foi aplicado:

- **Índice fixo** nunca bloqueia, porque não há reajuste.
- **Ciclo 1** nunca bloqueia.
- O ciclo `k` vence em `data_contrato + (k − 1) × prazo_reajuste_meses`.
- **Cascata:** para uma parcela do ciclo `N`, verifica os ciclos de 2 até `N`.
  - Um ciclo que **ainda não venceu** encerra a verificação, e a parcela é
    liberada.
  - Um ciclo vencido **com** o reajuste aplicado está ok, e a verificação segue.
  - Um ciclo vencido **sem** o reajuste aplicado **bloqueia**, com o motivo.

```python
# exemplo: regra
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Contrato:
    data_contrato: date
    prazo_reajuste_meses: int = 12
    indice_fixo: bool = False
    ciclos_aplicados: set[int] = field(default_factory=set)


def somar_meses(dia: date, meses: int) -> date:
    """31/01 + 1 mês = 28/02 (ou 29/02): o dia é limitado ao fim do mês."""
    total = dia.month - 1 + meses
    ano, mes = dia.year + total // 12, total % 12 + 1
    return date(ano, mes, min(dia.day, calendar.monthrange(ano, mes)[1]))


def pode_gerar_boleto(contrato: Contrato, numero_parcela: int, hoje: date) -> tuple[bool, str]:
    """(True, "") quando pode emitir; (False, motivo) quando bloqueia."""
    if contrato.indice_fixo:
        return True, ""
    prazo = contrato.prazo_reajuste_meses or 12
    ciclo_da_parcela = (numero_parcela - 1) // prazo + 1
    for ciclo in range(2, ciclo_da_parcela + 1):
        vencimento = somar_meses(contrato.data_contrato, (ciclo - 1) * prazo)
        if hoje < vencimento:
            break  # este ciclo e os seguintes ainda não venceram
        if ciclo not in contrato.ciclos_aplicados:
            return False, f"Reajuste do ciclo {ciclo} pendente desde {vencimento:%d/%m/%Y}"
    return True, ""
```

`hoje` é um parâmetro, e não `date.today()` dentro da função. Assim a regra se
testa com qualquer data.

## Como implementar: a trava antes da chamada

### Uma parcela

```python
# exemplo: emissão
import json


class BoletoBloqueado(Exception):
    """A regra do consumidor bloqueou: a API não foi chamada."""


def emitir_boleto(cliente, base_url: str, banco: str, dados: dict,
                  contrato: Contrato, numero_parcela: int, hoje: date,
                  force: bool = False) -> bytes:
    """`cliente` é um requests.Session ou httpx.Client."""
    pode, motivo = pode_gerar_boleto(contrato, numero_parcela, hoje)
    if not pode and not force:
        raise BoletoBloqueado(motivo)
    resposta = cliente.get(f"{base_url}/api/boleto", params={
        "bank": banco, "type": "pdf", "data": json.dumps(dados)})
    resposta.raise_for_status()
    return resposta.content
```

- **Bloqueio** vira exceção do consumidor, **sem chamada à API**. Não deixe para
  tratar o erro na resposta: a API vai responder `200` com o boleto.
- **`force=True`** é a saída administrativa. Registre quem forçou e por quê,
  porque o boleto sai com o valor que o bloqueio existia para impedir.

### Em lote

Na cascata, o primeiro bloqueio vale para todas as parcelas seguintes. Ordene
pelo número da parcela, pare no primeiro bloqueio e envie só o que passou:

```python
# exemplo: lote
def emitir_lote(cliente, base_url: str, contrato: Contrato,
                parcelas: list[tuple[int, dict]], hoje: date):
    """`parcelas` é (número da parcela, dados do boleto com `bank`).

    Devolve (resposta da API ou None, (parcela, motivo) do bloqueio ou None).
    """
    elegiveis, bloqueio = [], None
    for numero, dados in sorted(parcelas, key=lambda p: p[0]):
        pode, motivo = pode_gerar_boleto(contrato, numero, hoje)
        if not pode:
            bloqueio = (numero, motivo)
            break  # cascata: as seguintes também estão bloqueadas
        elegiveis.append(dados)
    if not elegiveis:
        return None, bloqueio
    resposta = cliente.post(
        f"{base_url}/api/boleto/multi", params={"type": "pdf"},
        files={"data": ("lote.json", json.dumps(elegiveis).encode(), "application/json")})
    resposta.raise_for_status()
    return resposta, bloqueio
```

- **`/api/boleto/multi` não filtra por regra de negócio.** Ele recusa só item
  inválido (CPF, valor, data). Um item bloqueado pela HU-06 tem de sair **antes**
  do envio.
- **`/jobs/boletos`** segue a mesma ideia: filtre antes de criar o job. Depois
  de aceito, o job emite cada item que for válido para a API.
- **Remessa (`/api/remessa`, `/jobs/cnab/remessas`)**: inclua só boletos que já
  passaram pela trava quando foram emitidos. Uma parcela bloqueada não entra na
  remessa.

### Quando o reajuste é aplicado

A trava some sozinha: o ciclo passa a constar em `ciclos_aplicados`, e a mesma
chamada a `pode_gerar_boleto` libera. Boletos emitidos **antes** do bloqueio,
com o valor antigo, continuam valendo. A trava impede emissões novas, mas não
corrige as que já saíram.

## Como validar

### A regra, cenário a cenário

São os cenários de teste da HU-06, mais dois de borda (ciclo ainda não vencido
e o dia 31):

```python
# exemplo: testes
def test_ct01_ciclo_1_sempre_liberado():
    contrato = Contrato(date(2025, 1, 10), 12)
    assert pode_gerar_boleto(contrato, 5, hoje=date(2030, 1, 1)) == (True, "")


def test_ct02_indice_fixo_nunca_bloqueia():
    contrato = Contrato(date(2025, 1, 10), 12, indice_fixo=True)
    assert pode_gerar_boleto(contrato, 30, hoje=date(2030, 1, 1)) == (True, "")


def test_ct03_ciclo_2_vencido_e_pendente_bloqueia():
    contrato = Contrato(date(2025, 1, 10), 12)
    assert pode_gerar_boleto(contrato, 13, hoje=date(2026, 2, 1)) == (
        False, "Reajuste do ciclo 2 pendente desde 10/01/2026")


def test_ct04_cascata_ciclo_2_ok_ciclo_3_pendente():
    contrato = Contrato(date(2025, 1, 10), 12, ciclos_aplicados={2})
    assert pode_gerar_boleto(contrato, 25, hoje=date(2027, 2, 1)) == (
        False, "Reajuste do ciclo 3 pendente desde 10/01/2027")


def test_ct05_aplicar_o_reajuste_levanta_o_bloqueio():
    contrato = Contrato(date(2025, 1, 10), 12)
    assert pode_gerar_boleto(contrato, 13, hoje=date(2026, 2, 1))[0] is False
    contrato.ciclos_aplicados.add(2)
    assert pode_gerar_boleto(contrato, 13, hoje=date(2026, 2, 1)) == (True, "")


def test_ciclo_que_ainda_nao_venceu_nao_bloqueia():
    contrato = Contrato(date(2025, 1, 10), 12)
    assert pode_gerar_boleto(contrato, 13, hoje=date(2026, 1, 9)) == (True, "")


def test_contrato_do_dia_31_vence_no_fim_do_mes():
    contrato = Contrato(date(2025, 1, 31), 1)
    assert pode_gerar_boleto(contrato, 2, hoje=date(2025, 2, 28)) == (
        False, "Reajuste do ciclo 2 pendente desde 28/02/2025")
```

### A trava: o bloqueado não chega à API

O teste que importa na integração é que **nenhuma chamada** sai para a API
quando a regra bloqueia. Um cliente falso, que só conta as chamadas, basta:

```python
# exemplo: testes
import pytest


class ClienteQueConta:
    def __init__(self):
        self.chamadas = []

    def _registrar(self, metodo, url, **kwargs):
        self.chamadas.append((metodo, url, kwargs))
        resposta = type("Resposta", (), {})()
        resposta.content = b"%PDF"
        resposta.raise_for_status = lambda: None
        return resposta

    def get(self, url, **kwargs):
        return self._registrar("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self._registrar("POST", url, **kwargs)


def test_parcela_bloqueada_nao_chama_a_api():
    cliente = ClienteQueConta()
    contrato = Contrato(date(2025, 1, 10), 12)
    with pytest.raises(BoletoBloqueado, match="ciclo 2"):
        emitir_boleto(cliente, "http://api", "sicoob", {}, contrato, 13, hoje=date(2026, 2, 1))
    assert cliente.chamadas == []


def test_force_emite_mesmo_bloqueado():
    cliente = ClienteQueConta()
    contrato = Contrato(date(2025, 1, 10), 12)
    emitir_boleto(cliente, "http://api", "sicoob", {}, contrato, 13,
                  hoje=date(2026, 2, 1), force=True)
    assert [c[1] for c in cliente.chamadas] == ["http://api/api/boleto"]


def test_lote_para_no_primeiro_bloqueio():
    cliente = ClienteQueConta()
    contrato = Contrato(date(2025, 1, 10), 12)
    parcelas = [(14, {"bank": "sicoob", "n": 14}), (12, {"bank": "sicoob", "n": 12}),
                (13, {"bank": "sicoob", "n": 13})]
    _, bloqueio = emitir_lote(cliente, "http://api", contrato, parcelas, hoje=date(2026, 2, 1))
    assert bloqueio == (13, "Reajuste do ciclo 2 pendente desde 10/01/2026")
    enviado = json.loads(cliente.chamadas[0][2]["files"]["data"][1])
    assert [b["n"] for b in enviado] == [12], "só a parcela 12 vai para a API"
```

### Contra a API de verdade

Para conferir o caminho inteiro, troque `ClienteQueConta` por um
`requests.Session()` apontado para uma instância da API, de homologação ou
local (`docker run -p 8000:8000 ghcr.io/maxwbh/cobranca-api:latest`):

1. **Parcela liberada:** `emitir_boleto` devolve um PDF, que começa por `%PDF`.
2. **Parcela bloqueada:** sai `BoletoBloqueado`, e o log de acesso da API
   **não** registra a chamada.
3. **Lote com bloqueio no meio:** o PDF traz só as parcelas anteriores ao
   bloqueio. Com `include_data=true`, o campo `total` da resposta confere a
   contagem.

## Swagger

O Swagger **não muda** por causa da HU-06. A Cobranca-API não recebe nem
devolve nada sobre contrato, reajuste ou bloqueio, então não há campo a
documentar. A regra mora no consumidor, e é esta página que a descreve.

---

**Mantido por:** Maxwell da Silva Oliveira ([@maxwbh](https://github.com/maxwbh)) — [M&S do Brasil](https://msbrasil.inf.br)

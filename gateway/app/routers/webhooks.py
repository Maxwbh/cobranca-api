from __future__ import annotations

import hmac
import json
import os
from enum import Enum
from typing import Any

from fastapi import APIRouter, HTTPException, Path, Request

from app.core import outbox
from app.core.forwarder import forward_event
from app.core.subscriptions import resolve_callback
from app.core.vault import get_vault
from app.providers.c6 import C6Provider
from app.providers.inter import InterProvider
from app.providers.sicoob import SicoobProvider
from app.schemas import Status, WebhookEvent

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

_NORMALIZERS = {"c6": C6Provider, "sicoob": SicoobProvider, "inter": InterProvider}


class BancoEmissor(str, Enum):
    """Slugs que esta API sabe normalizar.

    Era `str` livre, e a combinação com o `_check_token` (que faz `.upper()`)
    deixava passar: `/webhooks/C6` autenticava — o token bate — e caía no
    `_NORMALIZERS.get("C6")`, que é `None`. O evento virava `ignorado` com
    **200**, e 200 diz ao banco "recebi, pode parar de reentregar". Uma
    maiúscula na URL cadastrada, e toda liquidação sumia em silêncio.
    """

    c6 = "c6"
    sicoob = "sicoob"
    inter = "inter"

# Status que move dinheiro na ponta do consumidor: é o que ele usa para dar
# baixa. Só estes valem a ida ao banco para confirmar.
_TERMINAIS_FAVORAVEIS = {Status.liquidado}


def _flag(nome: str, default: bool = False) -> bool:
    bruto = os.environ.get(nome)
    if bruto is None:
        return default
    return bruto.strip().lower() in ("1", "true", "yes", "on")


def _check_token(banco: str, request: Request) -> None:
    """Autenticidade do webhook por token de rota (query `?token=` ou header
    `x-webhook-token`), comparado em tempo constante.

    Os bancos (C6 incluso) não documentam assinatura no payload; o padrão de
    mercado é embutir um segredo na URL cadastrada no banco — `WEBHOOK_TOKEN__<BANCO>`.

    **Fail-closed**: sem a env configurada, a rota RECUSA. Antes ela aceitava, e
    aceitar era o problema: quem descobrisse a URL postava `{"status":"PAID"}`, o
    evento saía normalizado como `liquidado` e o push ia adiante ASSINADO PELA
    NOSSA CHAVE — a assinatura autentica este gateway, não o banco, então o
    consumidor não tinha como recusar. `WEBHOOK_ALLOW_UNAUTHENTICATED=1` volta ao
    comportamento antigo, de propósito difícil de digitar por acidente.
    """
    expected = os.environ.get(f"WEBHOOK_TOKEN__{banco.upper()}", "")
    if not expected:
        if _flag("WEBHOOK_ALLOW_UNAUTHENTICATED"):
            return
        raise HTTPException(
            status_code=401,
            detail=f"webhook sem autenticação configurada: defina WEBHOOK_TOKEN__{banco.upper()}"
                   " e cadastre a URL no banco com ?token=<segredo>"
                   " (ou WEBHOOK_ALLOW_UNAUTHENTICATED=1 para aceitar sem token)",
        )
    got = request.query_params.get("token") or request.headers.get("x-webhook-token", "")
    if not hmac.compare_digest(got, expected):
        raise HTTPException(status_code=401, detail="webhook token inválido")


def _confirmar_no_banco(banco: str, tenant_id: str | None, event: WebhookEvent) -> WebhookEvent:
    """Reconsulta o banco e faz a resposta DELE prevalecer sobre o corpo recebido.

    O token de rota prova que quem postou conhece o segredo; não prova que o
    conteúdo é verdade. Esta é a defesa que não depende de o banco documentar
    assinatura: para o status que move dinheiro, perguntamos à fonte.

    Três resultados, no campo `confirmado`:
      True  — o banco confirma o status recebido
      False — o banco discorda; vale o dele, e o evento segue com o status real
      None  — não deu para perguntar (sem tenant, sem credencial no cofre, ou o
              provider não consulta esse recurso). Segue como veio, e o `None`
              diz ao consumidor que ninguém verificou.

    Desligável com `WEBHOOK_CONFIRM=0` — quem tem volume alto e confia na rede
    do banco paga uma chamada a menos por evento.
    """
    if not _flag("WEBHOOK_CONFIRM", default=True):
        return event
    if event.status not in _TERMINAIS_FAVORAVEIS or not event.id or not tenant_id:
        return event

    consultar = _consulta_para(banco, tenant_id, event)
    if consultar is None:
        return event

    try:
        real = consultar(event.id)
    except Exception:  # noqa: BLE001 — banco fora do ar não invalida a notificação
        return event

    status_real = getattr(real, "status", None)
    if status_real is None:
        return event
    if status_real == event.status:
        return event.model_copy(update={"confirmado": True})
    # Divergência: o corpo diz uma coisa, o banco diz outra. O banco é a fonte.
    return event.model_copy(update={"confirmado": False, "status": status_real})


# Cada família de evento tem o seu método de consulta — o id significa coisas
# diferentes (id de cobrança, txid, id de checkout) e não dá para chamar um só.
# `pix_automatico.*` fica de fora: o id é de recorrência, sem consulta 1-para-1.
_CONSULTA_POR_EVENTO = {
    "cobranca.": "consultar",
    "checkout.": "consultar_checkout",
    "pix.": "consultar_pix",
}


def _consulta_para(banco: str, tenant_id: str, event: WebhookEvent):
    """Método de consulta do provider já com a credencial do cofre, ou None
    quando não há como perguntar (evento sem consulta, sem credencial provisionada,
    ou provider que não implementa aquele recurso)."""
    metodo = next((m for p, m in _CONSULTA_POR_EVENTO.items() if event.event.startswith(p)), None)
    if metodo is None:
        return None

    klass = _NORMALIZERS.get(banco)
    if klass is None:
        return None

    try:
        creds = get_vault().get_credentials(tenant_id, banco)
    except Exception:  # noqa: BLE001 — cofre indisponível vira "não confirmado"
        return None
    if not creds:
        return None

    fn = getattr(klass(account_config={}, credentials=creds), metodo, None)
    return fn if callable(fn) else None


#: Bancos cujo callback chega como LISTA de notificações. O Inter declara na
#: spec da API Cobrança (Boleto com Pix) o corpo do callback como array de
#: `CallbackCobranca` — e a rota recusava todo array com 422, então nenhuma
#: liquidação do Inter chegava (o banco tenta mais 4 vezes e desiste).
_CORPO_EM_LISTA = {"inter"}


async def _handle(banco: str, request: Request,
                  tenant_id: str | None) -> WebhookEvent | list[WebhookEvent]:
    _check_token(banco, request)
    bruto = await request.body()
    try:
        body = await request.json()
    except ValueError as e:
        raise HTTPException(status_code=422, detail="corpo do webhook não é JSON") from e
    if isinstance(body, list) and banco in _CORPO_EM_LISTA:
        if not body:
            raise HTTPException(status_code=422, detail="corpo do webhook vazio")
        if not all(isinstance(item, dict) and item for item in body):
            raise HTTPException(
                status_code=422,
                detail="cada item do webhook deve ser um objeto JSON não vazio")
        # Cada item é uma notificação: dedup, confirmação e entrega são por item.
        # A identidade do item é o JSON canônico dele — a reentrega do mesmo
        # array casa item a item, e um item que falhar libera só a marca dele:
        # na reentrega, os que já saíram voltam como `duplicado`.
        headers = dict(request.headers)
        return [
            _processar(banco, tenant_id, headers, item,
                       json.dumps(item, sort_keys=True, ensure_ascii=False).encode())
            for item in body
        ]
    # JSON VÁLIDO de forma errada (`"texto"`, `[1,2,3]`) estourava dentro do
    # normalizador: 500 não-JSON, e o banco reentregando em loop um payload que
    # nunca ia funcionar. Corpo vazio virava evento com todos os campos nulos,
    # empurrado ao consumidor assinado pela nossa chave.
    if not isinstance(body, dict):
        raise HTTPException(
            status_code=422,
            detail=f"corpo do webhook deve ser um objeto JSON; recebido: {type(body).__name__}")
    if not body:
        raise HTTPException(status_code=422, detail="corpo do webhook vazio")
    return _processar(banco, tenant_id, dict(request.headers), body, bruto)


def _processar(banco: str, tenant_id: str | None, headers: dict[str, str],
               body: dict[str, Any], bruto: bytes) -> WebhookEvent:
    klass = _NORMALIZERS[banco]

    # Dedup ANTES de normalizar: o banco reentrega até receber 2xx, e sem isto o
    # consumidor recebe a mesma liquidação N vezes e dá baixa N vezes. A
    # resposta continua 2xx — reentrega é comportamento correto do banco, não erro.
    marca = _reservar(banco, tenant_id, bruto)
    if marca is _DUPLICADO:
        return WebhookEvent(event="duplicado", raw={"banco": banco})

    try:
        event = klass(account_config={}, credentials={}).normalizar_webhook(headers, body)
        event = _confirmar_no_banco(banco, tenant_id, event)

        # Push assinado (HMAC) ao consumidor DONO do tenant, para a URL que ele
        # inscreveu em /config/webhook-eventos. Sem tenant na rota ou sem
        # inscrição não há destino (não existe destino global): forward_event no-op.
        cb = resolve_callback(tenant_id)
        entregue = forward_event(event.model_dump(), url=cb[0] if cb else None,
                                 secret=cb[1] if cb else None)
    except Exception:
        # A marca é uma RESERVA, não um recibo. Se o processamento morreu, esta
        # notificação não foi processada — soltar a marca é o que permite a
        # reentrega do banco tentar de novo. Sem isto, um payload que quebrasse a
        # normalização viraria evento perdido em silêncio: 500 na primeira,
        # `duplicado` em todas as seguintes.
        _liberar(marca)
        raise

    if cb and not entregue:
        # Não é falha da notificação: o evento está no outbox e volta a sair.
        event = event.model_copy(update={"pendente_de_entrega": True})
    return event


# Sentinela distinta de `None`: dedup desligado também devolve "siga em frente",
# mas sem marca para liberar depois.
_DUPLICADO = object()


def _reservar(banco: str, tenant_id: str | None, bruto: bytes) -> Any:
    """Reserva esta notificação. Devolve `_DUPLICADO` se já passou por aqui, a
    marca se é nova, ou None se o dedup está desligado/indisponível.

    Nunca levanta: disco ruim não pode virar 5xx, senão o banco reentrega e o
    problema dobra."""
    if not _flag("WEBHOOK_DEDUP", default=True):
        return None
    try:
        marca = outbox.impressao(banco, tenant_id, bruto)
        if outbox.get_outbox().ja_visto(marca, banco, tenant_id):
            return _DUPLICADO
        return marca
    except Exception:  # noqa: BLE001
        return None


def _liberar(marca: Any) -> None:
    if isinstance(marca, str):
        try:
            outbox.get_outbox().esquecer(marca)
        except Exception:  # noqa: BLE001
            pass


_BANCO_EMISSOR = Path(
    description="Banco que está notificando — é o slug usado na URL cadastrada nele "
                "(`c6`, `sicoob`, `inter`), **em minúsculas**. Define qual "
                "`WEBHOOK_TOKEN__<BANCO>` valida a chamada. Slug fora da lista é "
                "`422`, e não `200`: 200 faria o banco parar de reentregar um evento "
                "que ninguém processou. Não confundir com o parâmetro `banco` das "
                "rotas de cobrança, que é a instituição do request.",
    examples=["c6"],
)


@router.post("/{banco}", response_model=WebhookEvent | list[WebhookEvent])
async def receber(request: Request, banco: BancoEmissor = _BANCO_EMISSOR) -> WebhookEvent | list[WebhookEvent]:
    """Webhook sem tenant na rota: o evento é normalizado e devolvido, mas
    **não é repassado a ninguém** — o destino é por tenant
    (`/config/webhook-eventos`), e aqui não há tenant.

    Exige `WEBHOOK_TOKEN__<BANCO>` (ou o opt-out explícito). Também **não há
    confirmação no banco** — o cofre é por tenant. Cadastre no banco a rota
    com tenant: `/webhooks/{banco}/{tenant_id}`."""
    return await _handle(banco.value, request, tenant_id=None)


@router.post("/{banco}/{tenant_id}", response_model=WebhookEvent | list[WebhookEvent])
async def receber_por_tenant(request: Request, tenant_id: str,
                             banco: BancoEmissor = _BANCO_EMISSOR) -> WebhookEvent | list[WebhookEvent]:
    """Webhook por tenant (multi-sistema). O banco aponta o callback de cada conta
    para esta URL; o tenant vem do path e roteia para o consumidor dono.

    O Inter manda o callback de cobrança como **lista**: cada item vira um
    evento, e a resposta é a lista dos eventos."""
    return await _handle(banco.value, request, tenant_id=tenant_id)

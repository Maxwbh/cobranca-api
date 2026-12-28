# Inscrição do CONSUMIDOR nos eventos do tenant dele (ver core/subscriptions.py).
#
# É a contrapartida de `/config/webhook-banco`: lá o gateway diz ao BANCO para
# onde notificar; aqui o consumidor diz ao GATEWAY para onde repassar. A API
# não guarda destino de consumidor nenhum na própria configuração.
#
# A posse do tenant se prova com o token `bapi_` do `POST /credenciais`: quem
# não tem credencial daquele tenant não aponta os eventos dele para si.
from __future__ import annotations

import httpx
from fastapi import APIRouter, Header, HTTPException, Response

from app.core import credential_store, forwarder
from app.core import subscriptions as insc
from app.routers._params import TENANT as _TENANT
from app.schemas import InscricaoEventosIn, InscricaoEventosOut, TesteEventosOut

router = APIRouter(prefix="/config/webhook-eventos", tags=["config"])

_AUTH = Header(default=None, description="Bearer bapi_... — um token do `POST /credenciais` "
                                        "deste tenant (de qualquer banco)")


def _exigir_tenant(authorization: str | None, tenant_id: str) -> None:
    """401 sem token ou com token inválido; 403 com token de outro tenant."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401,
                            detail="use Authorization: Bearer bapi_... (token do POST /credenciais "
                                   "deste tenant)")
    resolvido = credential_store.resolve(credential_store.get_store(), authorization[7:].strip())
    if resolvido is None:
        raise HTTPException(status_code=401, detail="token inválido")
    if resolvido[0] != tenant_id:
        raise HTTPException(status_code=403, detail="token não corresponde ao tenant do request")


def _saida(inscricao: dict, *, segredo_inteiro: bool = False) -> InscricaoEventosOut:
    segredo = inscricao["secret"]
    return InscricaoEventosOut(
        tenant_id=inscricao["tenant_id"], url=inscricao["url"],
        secret=segredo if segredo_inteiro else insc.mascarar(segredo),
        criado_em=inscricao["criado_em"], atualizado_em=inscricao["atualizado_em"])


def _inscricao(tenant_id: str) -> dict:
    inscricao = insc.get_inscricoes().buscar(tenant_id)
    if inscricao is None:
        raise HTTPException(status_code=404,
                            detail=f"tenant {tenant_id!r} não tem inscrição de eventos; "
                                   "crie com PUT /config/webhook-eventos")
    return inscricao


@router.put("", response_model=InscricaoEventosOut,
            responses={201: {"model": InscricaoEventosOut,
                             "description": "Inscrição criada — o `secret` vem inteiro, só agora"}})
def inscrever(body: InscricaoEventosIn, response: Response, tenant_id: str = _TENANT,
              authorization: str | None = _AUTH) -> InscricaoEventosOut:
    """Diz para onde vão os eventos deste tenant.

    **Criação (`201`)**: a API gera o segredo do HMAC e o devolve **inteiro, uma
    vez só**. **Troca de URL (`200`)**: o segredo continua o mesmo e volta
    mascarado — para trocá-lo, use `POST /config/webhook-eventos/segredo`.

    Sem inscrição, os eventos do tenant não vão para ninguém.
    """
    _exigir_tenant(authorization, tenant_id)
    store = insc.get_inscricoes()
    existente = store.buscar(tenant_id)
    segredo = existente["secret"] if existente else insc.novo_segredo()
    store.gravar(tenant_id, body.url, segredo)
    response.status_code = 200 if existente else 201
    return _saida(store.buscar(tenant_id), segredo_inteiro=existente is None)


@router.get("", response_model=InscricaoEventosOut)
def consultar(tenant_id: str = _TENANT, authorization: str | None = _AUTH) -> InscricaoEventosOut:
    """A inscrição do tenant, com o segredo **mascarado**."""
    _exigir_tenant(authorization, tenant_id)
    return _saida(_inscricao(tenant_id))


@router.delete("", status_code=204)
def remover(tenant_id: str = _TENANT, authorization: str | None = _AUTH) -> Response:
    """Remove a inscrição: os eventos do tenant deixam de sair."""
    _exigir_tenant(authorization, tenant_id)
    if not insc.get_inscricoes().remover(tenant_id):
        _inscricao(tenant_id)  # 404 com a mesma mensagem
    return Response(status_code=204)


@router.post("/segredo", response_model=InscricaoEventosOut)
def rotacionar(tenant_id: str = _TENANT, authorization: str | None = _AUTH) -> InscricaoEventosOut:
    """Gera um segredo novo e o devolve **inteiro, uma vez só**. O anterior
    deixa de valer na hora: troque no seu sistema antes do próximo evento."""
    _exigir_tenant(authorization, tenant_id)
    inscricao = _inscricao(tenant_id)
    store = insc.get_inscricoes()
    store.gravar(tenant_id, inscricao["url"], insc.novo_segredo())
    return _saida(store.buscar(tenant_id), segredo_inteiro=True)


@router.post("/teste", response_model=TesteEventosOut)
def testar(tenant_id: str = _TENANT, authorization: str | None = _AUTH) -> TesteEventosOut:
    """Manda um evento `ping` assinado para a URL inscrita, agora, e diz o que
    o seu sistema respondeu. Serve para validar o HMAC antes do primeiro evento
    de verdade. Não entra na fila de reentrega."""
    _exigir_tenant(authorization, tenant_id)
    inscricao = _inscricao(tenant_id)
    corpo = forwarder.outbox.evento_para_corpo(
        {"event": "ping", "tenant_id": tenant_id, "enviado_em": insc.agora()})
    headers = {"Content-Type": "application/json",
               "X-Signature": forwarder.sign(corpo, inscricao["secret"])}
    try:
        with httpx.Client(timeout=10.0) as c:
            r = c.post(inscricao["url"], content=corpo, headers=headers)
    except httpx.HTTPError as e:
        return TesteEventosOut(entregue=False, erro=f"{type(e).__name__}: {e}")
    return TesteEventosOut(entregue=r.status_code < 400, status_code=r.status_code,
                           erro=None if r.status_code < 400 else f"o seu sistema respondeu {r.status_code}")

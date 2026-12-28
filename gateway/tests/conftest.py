import base64
import datetime

import pytest
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from fastapi.testclient import TestClient

from app.core import idempotency, outbox, subscriptions
from app.main import app


def make_pfx_base64(password: bytes = b"secret") -> str:
    """Gera um PKCS12 (.pfx) autoassinado em base64 — para testar o mTLS sem rede."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    # `utcnow()` está deprecado desde o 3.12 (devolvia datetime NAIVE marcado
    # como UTC). Uma leitura só para os dois limites: com duas chamadas a
    # validade não fica exatamente simétrica em torno de agora.
    agora = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(agora - datetime.timedelta(days=1))
        .not_valid_after(agora + datetime.timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    enc = serialization.BestAvailableEncryption(password) if password else serialization.NoEncryption()
    data = pkcs12.serialize_key_and_certificates(b"test", key, cert, None, enc)
    return base64.b64encode(data).decode()


@pytest.fixture(autouse=True)
def stores_isolados(tmp_path, monkeypatch):
    """Outbox e idempotência em arquivo próprio por teste.

    Sem isto, o dedup de webhook faria o SEGUNDO caso que posta o mesmo corpo
    receber `duplicado` por causa do primeiro, e o `credentials.db` do repositório
    acumularia lixo de teste. O drenador fica desligado: quem testa fila chama
    `outbox.drenar()` na mão, sem depender de relógio."""
    monkeypatch.setenv("OUTBOX_DB_PATH", str(tmp_path / "outbox.db"))
    monkeypatch.setenv("IDEMPOTENCY_DB_PATH", str(tmp_path / "idempotencia.db"))
    monkeypatch.setenv("OUTBOX_DRAIN_INTERVAL", "0")
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    outbox.reset_outbox()
    idempotency.reset_idempotency_store()
    subscriptions.reset_inscricoes()
    yield
    outbox.reset_outbox()
    idempotency.reset_idempotency_store()
    subscriptions.reset_inscricoes()


#: Hosts que um teste ainda pode alcançar de verdade: só a própria máquina.
_HOSTS_LOCAIS = {"localhost", "127.0.0.1", "::1", "testserver"}


@pytest.fixture(autouse=True)
def sem_rede_externa(monkeypatch):
    """Nenhum teste fala com banco nem com host nenhum de fora.

    Regra do projeto: teste contra banco não roda no git. Ela dependia de cada
    teste lembrar de simular o cliente HTTP — e, com `on` deixando de cair na
    engine, um teste esquecido chegou ao sandbox do C6 e levou `403 mTLS`.
    Agora a recusa é do pool de conexões do httpcore, pelo host de DESTINO —
    não pelo do socket: atrás de um proxy local o socket é `localhost`, e uma
    trava no socket deixava a chamada ao banco passar. Fica abaixo do `respx`,
    que continua servindo as rotas que um teste simula.
    """
    import httpcore

    def _host(request):
        host = request.url.host
        return host.decode() if isinstance(host, bytes) else host

    original = httpcore.ConnectionPool.handle_request
    original_async = httpcore.AsyncConnectionPool.handle_async_request

    def handle_request(self, request):
        if _host(request) not in _HOSTS_LOCAIS:
            raise httpcore.ConnectError(f"teste sem rede: {_host(request)}")
        return original(self, request)

    async def handle_async_request(self, request):
        if _host(request) not in _HOSTS_LOCAIS:
            raise httpcore.ConnectError(f"teste sem rede: {_host(request)}")
        return await original_async(self, request)

    monkeypatch.setattr(httpcore.ConnectionPool, "handle_request", handle_request)
    monkeypatch.setattr(httpcore.AsyncConnectionPool, "handle_async_request",
                        handle_async_request)


@pytest.fixture
def webhook_aberto(monkeypatch):
    """Aceita webhook sem token — o que a rota NÃO faz por padrão.

    Existe como fixture nomeada, e não como default do conftest, porque o
    fail-closed é a decisão: um teste que precise do modo aberto tem de dizer
    isso em voz alta, senão o dia em que o default voltar a afrouxar passa
    despercebido."""
    monkeypatch.setenv("WEBHOOK_ALLOW_UNAUTHENTICATED", "1")


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def cobranca_payload() -> dict:
    return {
        "valor": "1000.00",
        "vencimento": "2026-07-10",
        "nosso_numero": "123",
        "seu_numero": "A-1",
        "pagador": {"nome": "Fulano", "documento": "12345678901"},
    }


@pytest.fixture
def pfx_b64() -> str:
    return make_pfx_base64()

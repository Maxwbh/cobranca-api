# A página docs/api/bloqueio-de-emissao.md ensina um consumidor a bloquear a
# emissão por regra de negócio própria (exemplo: HU-06, reajuste pendente),
# com código para copiar. Código de documentação que ninguém executa apodrece
# calado; aqui ele roda: os blocos marcados da página são executados e os
# testes que eles definem, chamados.
#
# Também se confere que a tabela "Onde colocar a trava" só cita rota que
# existe e não esquece nenhuma rota que emite.
from __future__ import annotations

import inspect
import re
import sys
import types
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "docs" / "api" / "bloqueio-de-emissao.md"

#: Rotas que transformam um valor em cobrança. Rota nova que emite entra aqui
#: e na tabela da página.
EMISSORAS = {
    "POST /cobranca", "POST /bolepix", "POST /carne", "POST /pix", "POST /checkout",
    "POST /jobs/boletos", "POST /jobs/cnab/remessas",
    "GET /api/boleto", "GET /api/boleto/data", "POST /api/boleto/multi",
    "POST /api/remessa", "POST /api/render/boleto", "POST /api/render/carne",
}


def _texto() -> str:
    return PAGINA.read_text(encoding="utf-8")


def _blocos(marcador: str) -> list[str]:
    blocos = re.findall(r"```python\n(.*?)```", _texto(), re.S)
    escolhidos = [b for b in blocos if b.startswith(f"# exemplo: {marcador}\n")]
    assert escolhidos, f"a página perdeu o bloco '# exemplo: {marcador}'"
    return escolhidos


@pytest.fixture(scope="module")
def exemplo():
    """Executa os blocos da página, na ordem em que um leitor os copiaria,
    num módulo de verdade — `dataclass` procura o módulo em `sys.modules`."""
    nome = "exemplo_bloqueio_de_emissao"
    modulo = types.ModuleType(nome)
    sys.modules[nome] = modulo
    try:
        for marcador in ("regra", "emissão", "lote", "testes"):
            for bloco in _blocos(marcador):
                exec(compile(bloco, f"{PAGINA.name}:{marcador}", "exec"), modulo.__dict__)
        yield modulo.__dict__
    finally:
        sys.modules.pop(nome, None)


def _testes_da_pagina() -> list[str]:
    nomes = []
    for bloco in _blocos("testes"):
        nomes += re.findall(r"^def (test_\w+)\(", bloco, re.M)
    return nomes


@pytest.mark.parametrize("nome", _testes_da_pagina())
def test_o_exemplo_da_pagina_passa(exemplo, nome):
    funcao = exemplo[nome]
    assert not inspect.signature(funcao).parameters, f"{nome} não pode pedir fixture"
    funcao()


def test_a_pagina_traz_os_cinco_cenarios_da_hu06():
    nomes = _testes_da_pagina()
    for ct in ("ct01", "ct02", "ct03", "ct04", "ct05"):
        assert any(n.startswith(f"test_{ct}_") for n in nomes), f"falta o cenário {ct.upper()}"


def _rotas_da_api(client) -> set[str]:
    rotas = set()
    online = client.get("/openapi.json").json()["paths"]
    offline = yaml.safe_load((RAIZ / "docs" / "openapi.yaml").read_text(encoding="utf-8"))["paths"]
    for caminhos in (online, offline):
        for caminho, ops in caminhos.items():
            rotas |= {f"{m.upper()} {caminho}" for m in ops if m in ("get", "post", "put", "patch", "delete")}
    return rotas


def test_a_tabela_cita_exatamente_as_rotas_que_emitem(client):
    citadas = set(re.findall(r"^\| `((?:GET|POST) /[^`]+)` \|", _texto(), re.M))
    assert citadas == EMISSORAS, (
        f"faltam {sorted(EMISSORAS - citadas)}; sobram {sorted(citadas - EMISSORAS)}")
    inexistentes = EMISSORAS - _rotas_da_api(client)
    assert not inexistentes, f"a página cita rota que a API não tem: {sorted(inexistentes)}"


def test_a_pagina_diz_que_a_hu06_e_de_outro_sistema():
    texto = _texto()
    assert "A HU-06 não é desta API" in texto
    assert "outro dono" in texto


def test_a_pagina_esta_ligada_ao_indice_da_documentacao():
    assert "api/bloqueio-de-emissao.md" in (RAIZ / "docs" / "README.md").read_text(encoding="utf-8")

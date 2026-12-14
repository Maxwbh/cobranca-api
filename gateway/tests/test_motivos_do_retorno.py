# O motivo da recusa (o PORQUÊ de uma ocorrência 03, 26, 30...) chega ao
# sistema que consome o retorno.
#
# Até 12/2026 não chegava. A engine lia os códigos do motivo nas posições de
# cada banco, e a API os descartava: `motivo_ocorrencia` saía só com o rótulo
# do código de ocorrência ("Entrada rejeitada"). No BRCobrança, o mesmo nome era
# a LISTA DE CÓDIGOS do motivo. Quem migrou de lá lia o rótulo achando que era
# o motivo, e nenhum sistema tinha como saber por que um título foi recusado.
#
# Os arquivos aqui são sintéticos: um título por arquivo, com o motivo gravado
# na faixa que a engine lê para aquele banco. Assim o guarda roda no CI, sem
# depender das fixtures do repositório da engine.
from __future__ import annotations

import re
import warnings
from pathlib import Path

import pytest

from app.core.pycob import SLUG_POR_CODIGO
from pycobranca.cnab.retorno import Retorno
from pycobranca.cnab.retorno.cnab240 import LAYOUTS_240
from pycobranca.cnab.retorno.cnab400 import LAYOUTS_400

RAIZ = Path(__file__).resolve().parents[2]
PAGINA = RAIZ / "docs" / "api" / "motivos-do-retorno.md"

#: Bancos em que a faixa do motivo, na engine, cobre outros campos — o que sai
#: dali não é motivo. Medido no retorno real do BNB (fixture da engine): num
#: título LIQUIDADO, a faixa 280-394 devolveu "000…0111000…", lido de campos
#: de valor. A API não repassa isso como motivo.
SEM_MOTIVO_CONFIAVEL_400 = {"004"}

#: Amostras por modo de leitura: o que se grava na faixa e o que deve sair.
AMOSTRA = {
    "chunk2": ("3748", ["37", "48"]),
    "chunk4": ("A001A002", ["A001", "A002"]),
    "bb2": ("52", ["52"]),
}


def _put(linha: str, inicio: int, fim: int, valor: str) -> str:
    valor = valor.ljust(fim - inicio + 1)[: fim - inicio + 1]
    return linha[:inicio] + valor + linha[fim + 1:]


def _arquivo_400(codigo: str, ocorrencia: str, motivo: str | None) -> bytes:
    layout = LAYOUTS_400[codigo]
    header = _put(_put(" " * 400, 0, 0, "0"), 76, 78, codigo)
    detalhe = _put(" " * 400, 0, 0, "1")
    detalhe = _put(detalhe, *layout["codigo_ocorrencia"], ocorrencia)
    if motivo is not None:
        inicio, fim, _ = layout["motivo_ocorrencia"]
        detalhe = _put(detalhe, inicio, fim, motivo)
    trailer = _put(" " * 400, 0, 0, "9")
    return ("\r\n".join([header, detalhe, trailer]) + "\r\n").encode("latin-1")


def _arquivo_240(codigo: str, ocorrencia: str, motivo: str) -> bytes:
    faixas = LAYOUTS_240[codigo]["ranges"]
    header = _put(" " * 240, 0, 2, codigo)
    t = _put(_put(_put(" " * 240, 0, 2, codigo), 7, 7, "3"), 13, 13, "T")
    t = _put(t, *faixas["codigo_ocorrencia"], ocorrencia)
    inicio, fim, _ = faixas["motivo_ocorrencia"]
    t = _put(t, inicio, fim, motivo)
    u = _put(_put(_put(" " * 240, 0, 2, codigo), 7, 7, "3"), 13, 13, "U")
    return ("\r\n".join([header, t, u]) + "\r\n").encode("latin-1")


def _post(client, arquivo: bytes, codigo: str, layout: str) -> dict:
    slug = SLUG_POR_CODIGO[codigo]
    r = client.post(f"/api/retorno?bank={slug}&type=cnab{layout}",
                    files={"data": ("retorno.ret", arquivo)})
    assert r.status_code == 200, r.text
    itens = r.json()
    assert len(itens) == 1, itens
    return itens[0]


_COM_MOTIVO_400 = sorted(c for c, lay in LAYOUTS_400.items()
                         if "motivo_ocorrencia" in lay and c not in SEM_MOTIVO_CONFIAVEL_400)


@pytest.mark.parametrize("codigo", _COM_MOTIVO_400)
def test_a_recusa_400_traz_os_codigos_do_motivo(client, codigo):
    """Ocorrência 03 com motivo gravado: a API devolve `motivos` como o banco
    escreveu, e `motivo_ocorrencia` continua sendo o rótulo da OCORRÊNCIA."""
    _, _, modo = LAYOUTS_400[codigo]["motivo_ocorrencia"]
    gravado, esperado = AMOSTRA.get(modo, ("A1", ["A1"]))
    item = _post(client, _arquivo_400(codigo, "03", gravado), codigo, "400")
    assert item.get("motivos") == esperado, f"{codigo}: {item}"
    assert item["codigo_ocorrencia"] == "03"
    assert isinstance(item.get("motivo_ocorrencia"), str), "o rótulo não pode virar lista"


def test_o_texto_livre_do_inter_chega_inteiro(client):
    texto = "CPF DO PAGADOR INVALIDO"
    item = _post(client, _arquivo_400("077", "03", texto), "077", "400")
    assert item["motivos"] == [texto]


@pytest.mark.parametrize("codigo", _COM_MOTIVO_400)
def test_motivo_zerado_ou_em_branco_nao_vira_motivo(client, codigo):
    """Liquidação traz a faixa zerada ou em branco (o Sicoob grava "00", o Safra
    "000"). Zero não é motivo: a chave fica fora, como todo campo sem valor."""
    inicio, fim, _ = LAYOUTS_400[codigo]["motivo_ocorrencia"]
    for gravado in ("0" * (fim - inicio + 1), None):
        item = _post(client, _arquivo_400(codigo, "06", gravado), codigo, "400")
        assert "motivos" not in item, f"{codigo} {gravado!r}: {item}"


def test_o_bnb_nao_repassa_a_faixa_que_invade_campos_de_valor(client):
    item = _post(client, _arquivo_400("004", "06", "0" * 17 + "111" + "0" * 20), "004", "400")
    assert "motivos" not in item


_COM_MOTIVO_240 = sorted(c for c, lay in LAYOUTS_240.items()
                         if c != "default" and lay["ranges"]["motivo_ocorrencia"][0]
                         <= lay["ranges"]["motivo_ocorrencia"][1])


@pytest.mark.parametrize("codigo", _COM_MOTIVO_240)
def test_a_recusa_240_traz_os_codigos_do_segmento_t(client, codigo):
    item = _post(client, _arquivo_240(codigo, "03", "0912"), codigo, "240")
    assert item.get("motivos") == ["09", "12"], f"{codigo}: {item}"


def test_o_santander_240_e_o_unico_240_sem_faixa_valida():
    """A engine tem a faixa do Santander 240 invertida (209-118): o motivo
    nunca é lido. A página tem de dizer isso, e o guarda acusa quando a engine
    corrigir — aí a página muda junto."""
    a, b, _ = LAYOUTS_240["033"]["ranges"]["motivo_ocorrencia"]
    assert a > b, "a engine corrigiu a faixa do Santander 240 — atualize a página e este guarda"
    assert [c for c in LAYOUTS_240 if c != "default" and c not in _COM_MOTIVO_240] == ["033"]


# --------------------------------------------------------------------------- #
# A página do mapa concorda com a engine
# --------------------------------------------------------------------------- #

def _linhas_do_mapa(titulo: str) -> dict[str, list[str]]:
    texto = PAGINA.read_text(encoding="utf-8")
    secao = texto.split(titulo, 1)[1].split("\n## ", 1)[0]
    linhas = {}
    for linha in secao.splitlines():
        m = re.match(r"\|[^|]*\|\s*(\d{3})\s*\|", linha)
        if m:
            linhas[m.group(1)] = [c.strip() for c in linha.strip("|").split("|")]
    return linhas


def test_a_pagina_mapeia_todo_banco_400_na_posicao_da_engine():
    mapa = _linhas_do_mapa("## CNAB 400")
    assert set(mapa) == set(LAYOUTS_400), (
        f"faltam {sorted(set(LAYOUTS_400) - set(mapa))}; sobram {sorted(set(mapa) - set(LAYOUTS_400))}")
    for codigo, layout in LAYOUTS_400.items():
        celula = mapa[codigo][2]
        faixa = layout.get("motivo_ocorrencia")
        if faixa is None:
            assert "não lê" in celula, f"{codigo}: a engine não lê motivo; a página diz {celula!r}"
        else:
            assert f"{faixa[0] + 1}–{faixa[1] + 1}" in celula, (
                f"{codigo}: engine lê {faixa[0] + 1}–{faixa[1] + 1}; a página diz {celula!r}")


def test_a_pagina_mapeia_todo_banco_240_com_layout_proprio():
    mapa = _linhas_do_mapa("## CNAB 240")
    proprios = {c for c in LAYOUTS_240 if c != "default"}
    assert proprios <= set(mapa), f"faltam {sorted(proprios - set(mapa))}"


def test_a_pagina_esta_ligada_ao_indice_da_api():
    assert "motivos-do-retorno.md" in (RAIZ / "docs" / "README.md").read_text(encoding="utf-8")

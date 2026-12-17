# Título e descrição de busca das páginas do site (GitHub Pages).
#
# Revisão de 17/12/2026, a partir do Search Console:
# - a home tinha `title` igual ao `site.title`, e nesse caso o jekyll-seo-tag
#   monta o <title> como "site.title | site.description": ~200 caracteres, que o
#   Google corta no meio;
# - a página do Swagger offline, a com mais impressões, saía sem meta
#   description e sem URL canônica;
# - o front matter de `development/open-finance.md` não era YAML válido (dois
#   pontos sem aspas na description). O Jekyll o descartava EM SILÊNCIO: a
#   página saía com o título do H1 e a descrição genérica do site;
# - a descrição de busca do guia de PIX anunciava "o campo emv", que a API
#   responde com 400 desde a revisão de 08/2026.
from __future__ import annotations

import html
import re
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
DOCS = RAIZ / "docs"
URL_SITE = "https://maxwbh.github.io/cobranca-api"

#: O Google mostra ~155-160 caracteres da descrição; o resto vira reticências.
LIMITE_DESCRICAO = 160


def _paginas_com_front_matter() -> list[Path]:
    paginas = []
    for f in sorted(DOCS.rglob("*.md")):
        partes = f.relative_to(DOCS).parts
        if any(p.startswith(("_", ".")) for p in partes) or "vendor" in partes:
            continue
        if f.read_text(encoding="utf-8").startswith("---\n"):
            paginas.append(f)
    return paginas


def _front_matter(f: Path) -> dict:
    return yaml.safe_load(f.read_text(encoding="utf-8").split("---", 2)[1]) or {}


@pytest.mark.parametrize("pagina", _paginas_com_front_matter(),
                         ids=lambda p: str(p.relative_to(DOCS)))
def test_o_front_matter_e_yaml_valido(pagina):
    """YAML inválido não quebra o build: o Jekyll descarta o front matter e
    publica a página sem título nem descrição próprios."""
    try:
        _front_matter(pagina)
    except yaml.YAMLError as e:
        pytest.fail(f"{pagina.relative_to(DOCS)}: front matter não é YAML válido — "
                    f"o Jekyll o ignora em silêncio.\n{e}")


@pytest.mark.parametrize("pagina", _paginas_com_front_matter(),
                         ids=lambda p: str(p.relative_to(DOCS)))
def test_a_descricao_de_busca_cabe_no_resultado(pagina):
    try:
        descricao = _front_matter(pagina).get("description")
    except yaml.YAMLError:
        pytest.skip("front matter inválido — o guarda acima acusa")
    if descricao:
        assert len(descricao) <= LIMITE_DESCRICAO, (
            f"{pagina.relative_to(DOCS)}: {len(descricao)} caracteres; o Google corta "
            f"em ~{LIMITE_DESCRICAO}")


def test_o_titulo_da_home_nao_e_o_do_site():
    site = yaml.safe_load((DOCS / "_config.yml").read_text(encoding="utf-8"))
    home = _front_matter(DOCS / "index.md")
    assert home.get("title") and home["title"] != site["title"], (
        "com o mesmo título do site, o jekyll-seo-tag junta título e descrição do "
        "site num <title> de ~200 caracteres")


def test_a_descricao_do_guia_de_pix_nao_anuncia_o_campo_que_a_api_recusa():
    descricao = _front_matter(DOCS / "api" / "pix.md")["description"]
    assert "emv" not in descricao.lower(), (
        "`emv` responde 400: a descrição de busca não pode vendê-lo como caminho")


def test_o_swagger_offline_publicado_tem_descricao_e_canonica():
    pagina = (DOCS / "swagger" / "offline.html").read_text(encoding="utf-8")
    assert re.search(r'<meta name="description" content="[^"]{50,}">', pagina)
    assert f'<link rel="canonical" href="{URL_SITE}/swagger/offline.html">' in pagina


def test_a_pagina_do_swagger_escapa_a_descricao():
    from app.core.swagger_tema import pagina_swagger
    texto = 'boleto "híbrido" <Pix> & CNAB'
    pagina = pagina_swagger(titulo="t", superficie="s", pill="p", detalhe="d",
                            links=[], spec_url="x", descricao=texto,
                            canonico="https://exemplo.test/a?b=1&c=2")
    assert f'<meta name="description" content="{html.escape(texto)}">' in pagina
    assert '<link rel="canonical" href="https://exemplo.test/a?b=1&amp;c=2">' in pagina


@pytest.mark.parametrize("rota", ["/docs", "/api/docs"])
def test_o_swagger_do_servico_nao_aponta_canonica_para_o_site(client, rota):
    """O serviço é self-hosted: uma canônica para o GitHub Pages diria ao
    buscador que a instalação do cliente é cópia da documentação."""
    pagina = client.get(rota).text
    assert 'rel="canonical"' not in pagina
    assert '<meta name="description"' not in pagina

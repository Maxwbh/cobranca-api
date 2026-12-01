# A licença do projeto é uma só, e a dos terceiros que ele redistribui vai junto.
#
# Revisão de 01/12/2026. O GitHub detecta o `LICENSE` como MIT e todos os
# rótulos dizem MIT (Dockerfile, release, README, site, specs). O que estava
# errado era em volta:
#
#   - `docs/swagger/vendor/` redistribui o Swagger UI (Apache-2.0) e o Redoc
#     (MIT) — no site e, pelo Dockerfile, dentro da imagem — sem o texto de
#     nenhuma das duas licenças. A Apache-2.0 exige entregar uma cópia da
#     licença e o NOTICE junto com a obra (seção 4); a MIT, o aviso de
#     copyright. O próprio `redoc.standalone.js` aponta para um
#     `redoc.standalone.js.LICENSE.txt` que não estava ao lado dele.
#   - o link da licença diferia entre a spec do gateway (o `LICENSE` do
#     repositório), a offline e o JSON-LD (opensource.org). O `LICENSE` é o
#     que tem os titulares do copyright; é para ele que os três apontam.
#   - o titular grafava a empresa "Ltda"; a razão social é "M&S do Brasil
#     LTDA", como no `legalName` e no rótulo `vendor` da imagem.
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
VENDOR = RAIZ / "docs" / "swagger" / "vendor"
URL_LICENCA = "https://github.com/Maxwbh/cobranca-api/blob/main/LICENSE"

#: Arquivo de licença de terceiro → texto que prova que é o certo.
LICENCAS_DE_TERCEIROS = {
    "swagger-ui-dist.LICENSE": "Apache License",
    "swagger-ui-dist.NOTICE": "SmartBear Software",
    "redoc.LICENSE": "Rebilly",
    "redoc.standalone.js.LICENSE.txt": "ReDoc",
}


def test_o_projeto_e_mit_com_os_titulares_certos():
    licenca = (RAIZ / "LICENSE").read_text(encoding="utf-8")
    assert licenca.startswith("MIT License"), "o LICENSE deixou de começar como MIT — o GitHub para de detectar"
    titular = re.search(r"^Copyright \(c\) (\d{4}(?:-\d{4})?) Maxwell da Silva Oliveira - (.+)$", licenca, re.M)
    assert titular, "a linha de copyright do mantenedor mudou de forma"
    assert titular.group(2) == "M&S do Brasil LTDA", (
        f"titular {titular.group(2)!r}; a razão social é 'M&S do Brasil LTDA', como no legalName e na imagem")
    assert "Raphaël Valyi - Akretion" in licenca, "o crédito histórico do projeto original sumiu do LICENSE"


def test_as_duas_specs_e_o_json_ld_apontam_para_o_mesmo_license():
    from app.main import app
    gateway = app.openapi()["info"]["license"]
    offline = yaml.safe_load((RAIZ / "docs/openapi.yaml").read_text(encoding="utf-8"))["info"]["license"]
    html = (RAIZ / "docs/_includes/head-custom.html").read_text(encoding="utf-8")
    json_ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
    assert gateway == {"name": "MIT", "url": URL_LICENCA}, gateway
    assert offline == {"name": "MIT", "url": URL_LICENCA}, offline
    assert json_ld["license"] == URL_LICENCA, json_ld["license"]


def test_o_que_o_projeto_redistribui_leva_a_licenca_junto():
    for nome, prova in LICENCAS_DE_TERCEIROS.items():
        arquivo = VENDOR / nome
        assert arquivo.is_file(), (
            f"docs/swagger/vendor/{nome} não existe — o site e a imagem redistribuem o "
            "renderizador sem o texto da licença dele")
        assert prova in arquivo.read_text(encoding="utf-8"), f"{nome} não é a licença esperada"


def test_todo_bundle_que_cita_um_arquivo_de_licenca_o_tem_ao_lado():
    """O cabeçalho do bundle diz onde está a licença dele. Se o arquivo não
    está ao lado, o aviso aponta para o nada — era o caso do Redoc. O Swagger
    UI cita um `swagger-ui-bundle.js.LICENSE.txt` que o próprio pacote npm não
    publica; para ele vale o LICENSE + NOTICE do pacote."""
    sem_arquivo_no_pacote = {"swagger-ui-bundle.js.LICENSE.txt"}
    for bundle in sorted(VENDOR.glob("*.js")):
        m = re.match(r"/\*! For license information please see (\S+) \*/", bundle.read_text(encoding="utf-8")[:200])
        if not m:
            continue
        citado = m.group(1)
        if citado in sem_arquivo_no_pacote:
            continue
        assert (VENDOR / citado).is_file(), f"{bundle.name} cita {citado}, que não está ao lado dele"


def test_a_imagem_leva_a_pasta_inteira_do_vendor():
    dockerfile = (RAIZ / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^COPY docs/swagger/vendor /swagger-ui$", dockerfile, re.M), (
        "o Dockerfile deixou de copiar a pasta inteira do vendor — se copiar arquivo a "
        "arquivo, as licenças de terceiros ficam de fora da imagem")


def test_a_nota_do_vendor_lista_as_licencas():
    nota = (VENDOR / "README.md").read_text(encoding="utf-8")
    for nome in LICENCAS_DE_TERCEIROS:
        assert f"`{nome}`" in nota, f"a nota do vendor não lista {nome}"

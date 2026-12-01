---
# Fora do sitemap: é nota sobre bibliotecas copiadas do npm, sem valor de busca.
# Continua publicada (quem chega por link a lê) — só não é oferecida ao Google,
# onde diluía o rastreio junto com as outras 31 páginas.
sitemap: false
---

# Renderizadores de documentação (vendorizados)

Copiados do npm sem modificação:

| Arquivo | Pacote | O quê |
|---|---|---|
| `swagger-ui.css` | `swagger-ui-dist@5.17.14` | folha de estilo do swagger-ui |
| `swagger-ui-bundle.js` | `swagger-ui-dist@5.17.14` | o renderizador do `/docs` e do `/api/docs` |
| `redoc.standalone.js` | `redoc@2.1.5` | o renderizador do `/redoc` |

**Por que versionado e não por CDN:** esta documentação existe para continuar
no ar quando o serviço de demonstração não está. Buscar o renderizador num
terceiro devolveria a página à mesma classe de problema — só que com outro
dono.

**O serviço usa estes mesmos arquivos.** O Dockerfile os copia para
`/swagger-ui` e a aplicação os serve; `/docs`, `/api/docs` e `/redoc` apontam
para lá.
Até 08/2026 o serviço buscava na unpkg.com, com a justificativa de que "a rede
já é premissa" — e a premissa estava errada: alcançar a API não implica
alcançar a unpkg. Este produto é **self-hosted**, em rede que libera saída
**host a host** (é o que o `examples/oracle/acl_setup.sql` configura). Onde a
saída não inclui a unpkg, a página abria com o cabeçalho da plataforma e o
Swagger não renderizava — em branco, sem erro nenhum.

A CDN continua como plano B, com **versão pinada**, para quem roda do checkout
sem `docs/` (é de lá que estes arquivos vêm, e o `.dockerignore` corta o
diretório por padrão).

## Licenças

Estes arquivos **não** são cobertos pela MIT do repositório: cada um mantém a
licença do seu autor. Os textos vão junto, nesta pasta, porque o site e a
imagem Docker (o Dockerfile copia a pasta inteira) redistribuem os bundles, e
as duas licenças exigem isso.

| Arquivo | De onde | O que é |
|---|---|---|
| `swagger-ui-dist.LICENSE` | `swagger-ui-dist@5.17.14` | Apache-2.0 do Swagger UI |
| `swagger-ui-dist.NOTICE` | `swagger-ui-dist@5.17.14` | NOTICE do Swagger UI (SmartBear) |
| `redoc.LICENSE` | `redoc@2.1.5` | MIT do Redoc (Rebilly) |
| `redoc.standalone.js.LICENSE.txt` | `redoc@2.1.5` | licenças das dependências embutidas no bundle, o arquivo que o próprio `redoc.standalone.js` cita no cabeçalho |

O `swagger-ui-bundle.js` cita no cabeçalho um `swagger-ui-bundle.js.LICENSE.txt`
que o pacote `swagger-ui-dist` não publica; para ele valem o `LICENSE` e o
`NOTICE` do pacote, acima.

Até 12/2026 esta pasta redistribuía os três bundles sem nenhum desses textos.
`gateway/tests/test_licencas.py` impede que volte a acontecer.

**Atualizar** = baixar a versão nova do npm e trocar o bundle **e** os arquivos
de licença da mesma versão.

# API do Memorare

Referência resumida. A especificação completa é gerada pelo FastAPI e fica em `/docs` (Swagger UI), `/redoc` e `/openapi.json` com a API rodando.

Todas as rotas ficam sob `/api`, recebem e devolvem JSON e, fora `auth/register`, `auth/login` e `health`, exigem o cabeçalho:

```http
Authorization: Bearer <access_token>
```

Datas são ISO 8601 em UTC. Erros seguem o formato do FastAPI: `{"detail": "mensagem"}` ou, em erros de validação (422), `{"detail": [{"loc": [...], "msg": "..."}]}`. Recursos de outra conta respondem 404, como se não existissem.

## Autenticação

| Método | Rota | Descrição |
| --- | --- | --- |
| `POST` | `/auth/register` | Cria a conta e devolve um token. 201, ou 409 se o e-mail já existe. |
| `POST` | `/auth/login` | Devolve um token. 401 para e-mail ou senha incorretos. |
| `GET` | `/auth/me` | Usuário do token. |

```json
// POST /api/auth/login
{ "email": "ana@exemplo.com", "password": "senha-forte-123" }

// 200
{ "access_token": "eyJhbGciOi...", "token_type": "bearer" }
```

A senha precisa ter de 8 a 128 caracteres.

## Baralhos e cartões

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/decks` | Lista os baralhos com `total`, `due` (para hoje) e `new`. |
| `POST` | `/decks` | Cria um baralho: `{ "name", "description" }`. |
| `GET` | `/decks/{id}` | Um baralho com as contagens. |
| `PATCH` | `/decks/{id}` | Altera nome ou descrição. |
| `DELETE` | `/decks/{id}` | Exclui o baralho e seus cartões. 204. |
| `GET` | `/decks/{id}/cards?q=` | Cartões do baralho; `q` busca na frente e no verso, sem diferenciar maiúsculas. |
| `POST` | `/decks/{id}/cards` | Cria um cartão: `{ "front", "back", "tags": [] }`. |
| `PATCH` | `/cards/{id}` | Altera frente, verso ou tags. |
| `DELETE` | `/cards/{id}` | Exclui o cartão. 204. |
| `POST` | `/decks/{id}/import` | Importa um CSV (multipart, campo `file`, até 2 MB). |

Tags são normalizadas para minúsculas e sem repetição.

### Importação de CSV

Uma linha por cartão: `frente,verso,tags`. Aceita vírgula ou ponto e vírgula, cabeçalho opcional (`front,back,tags` ou `frente,verso,tags`), UTF-8 com ou sem BOM e tags separadas por espaço ou `|`. Linhas inválidas não impedem as válidas:

```json
{
  "imported": 11,
  "errors": [{ "row": 9, "message": "Frente e verso não podem ficar vazios." }]
}
```

`row` é o número da linha na planilha, contando o cabeçalho. Arquivos acima de 2 MB respondem 413.

## Estudo

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/study/queue?deck_id=&limit=20` | Cartões vencidos, do mais antigo para o mais novo (`limit` de 1 a 100). |
| `POST` | `/study/review` | Registra uma nota e reagenda o cartão. |
| `POST` | `/study/undo` | Desfaz a revisão mais recente do usuário. 404 se não houver. |

Cada item da fila traz o intervalo, em segundos, que cada nota vai gerar, calculado pelo mesmo agendador que grava a revisão:

```json
{
  "items": [
    {
      "card": { "id": 7, "front": "carpe diem", "back": "aproveite o dia", "state": 2, "due": "2026-03-02T12:00:00Z", "...": "..." },
      "intervals": { "again": 600, "hard": 864000, "good": 1728000, "easy": 3196800 }
    }
  ],
  "remaining": 14
}
```

Notas: `1` Errei, `2` Difícil, `3` Bom, `4` Fácil. Estados do cartão: `0` novo, `1` aprendendo, `2` em revisão, `3` reaprendendo.

```json
// POST /api/study/review
{ "card_id": 7, "grade": 3 }

// 200
{ "card": { "id": 7, "state": 2, "due": "2026-03-22T12:00:00Z", "...": "..." }, "review_id": 120 }
```

## Estatísticas

`GET /stats?tz=America/Sao_Paulo&deck_id=` agrupa por dia no fuso informado (nome IANA; 422 se desconhecido).

| Campo | Significado |
| --- | --- |
| `reviews_by_day` | Revisões por dia nos últimos 30 dias. |
| `forecast` | Cartões que vencem em cada um dos próximos 14 dias; atrasados contam para hoje. |
| `retention` | Fração de acertos entre revisões de cartões já em revisão, ou `null` sem dados. |
| `reviews_30d` | Total de revisões nos últimos 30 dias. |
| `cards_by_state` | Contagem de cartões `new`, `learning`, `review` e `relearning`. |
| `total_cards` | Total de cartões. |

## Saúde

`GET /health` devolve `{"status": "ok"}`, ou 503 com `{"status": "degraded"}` se o banco não responder.

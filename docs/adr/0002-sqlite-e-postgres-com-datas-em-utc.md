# 0002. SQLite e PostgreSQL com datas sempre em UTC

- Status: aceita
- Data: 2026-12-11

## Contexto

O agendamento compara instantes o tempo todo: um cartão vence quando `due <= agora`, e as estatísticas agrupam revisões pelo dia local do usuário. Queríamos rodar em desenvolvimento e nos testes sem nenhum serviço externo, mas usar PostgreSQL em produção.

O SQLite não guarda fuso horário: um `datetime` com fuso volta sem fuso, e misturar datas "ingênuas" e "conscientes" no Python gera erros ou, pior, comparações silenciosamente erradas.

## Decisão

- SQLAlchemy 2 em modo assíncrono, com `aiosqlite` em desenvolvimento e nos testes e `asyncpg` em produção. A URL do banco é a única diferença.
- Um tipo próprio, `UTCDateTime`, para todas as colunas de data:
  - recusa datas sem fuso na escrita;
  - converte para UTC;
  - grava sem fuso no SQLite e como `timestamptz` no PostgreSQL;
  - devolve sempre datas com fuso UTC na leitura.
- O fuso do usuário só aparece nas estatísticas, recebido como parâmetro (`tz`, nome IANA) e aplicado na hora de agrupar.
- O esquema de produção vem das migrações do Alembic (com `render_as_batch` para o SQLite). Um teste aplica a migração e compara o resultado com os modelos; outro roda a suíte inteira contra PostgreSQL quando `MEMORARE_TEST_DATABASE_URL` está definido, e a CI faz isso com um serviço Postgres.

## Consequências

- Os testes rodam em segundos com um arquivo SQLite novo por teste e ainda assim cobrem o PostgreSQL na CI.
- Datas sem fuso viram erro imediato em vez de bug de agendamento.
- Recursos específicos do PostgreSQL (busca textual, `jsonb`) ficam fora enquanto o SQLite for suportado; a busca de cartões usa `LIKE`, o que é suficiente para o volume de um usuário.

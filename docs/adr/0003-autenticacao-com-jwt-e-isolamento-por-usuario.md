# 0003. Autenticação com JWT e isolamento por usuário

- Status: aceita
- Data: 2026-12-11

## Contexto

Cada pessoa tem seus próprios baralhos e histórico. O vazamento ou a alteração de dados entre contas é o pior erro possível nesta aplicação. O front é uma SPA servida pela própria API, e a aplicação precisa rodar em um único container sem serviços extras como Redis.

## Decisão

- Senhas com **Argon2id** (`argon2-cffi`), com parâmetros padrão da biblioteca.
- Login devolve um **JWT HS256** com o id do usuário e validade configurável (`MEMORARE_JWT_TTL_MINUTES`, 7 dias por padrão). O segredo vem de `MEMORARE_JWT_SECRET` e precisa ter pelo menos 32 caracteres.
- O token vai no cabeçalho `Authorization: Bearer`. Sem cookies, então não há superfície de CSRF.
- Login com e-mail inexistente e com senha errada devolve a mesma resposta 401, para não revelar quais e-mails têm conta.
- **Toda consulta filtra por `user_id`**, inclusive buscas por id. Um recurso de outra conta responde 404, igual a um recurso inexistente. A coluna `user_id` existe também em cartões e logs, não só em baralhos, para que o filtro nunca dependa de um join.
- Testes de isolamento cobrem leitura, edição, exclusão, importação, fila, revisão, desfazer e estatísticas entre duas contas.

## Consequências

- Não há estado de sessão no servidor; a API escala horizontalmente sem armazenamento compartilhado.
- Um token não pode ser revogado antes de expirar. Sair apaga o token no navegador; revogação real (lista de bloqueio ou tokens curtos com refresh) fica para quando houver necessidade.
- O token fica no `localStorage`, acessível a scripts da página. A mitigação é não renderizar HTML vindo do usuário (o React escapa todo o conteúdo dos cartões) e servir tudo na mesma origem com `X-Content-Type-Options: nosniff`.

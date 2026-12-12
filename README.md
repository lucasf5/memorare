# Memorare

Aplicativo de estudo com repetição espaçada, no estilo do Anki, com agendamento pelo algoritmo **FSRS-5**. Você cria baralhos de cartões, estuda pelo teclado e o Memorare decide quando cada cartão volta: um pouco antes de você esquecê-lo.

API em **Python 3.13 + FastAPI** e front em **React 19 + TypeScript**, com o agendador escrito do zero como um módulo puro e testado à parte.

**Ao vivo:** https://memorare-app.onrender.com (conta de demonstração `demo@memorare.dev` / `memorare-demo`; plano gratuito do Render, então o primeiro acesso pode levar alguns segundos e os dados voltam ao estado inicial a cada reinício).

![Sessão de estudo](docs/screenshots/estudo.jpg)

| Estatísticas | Importação de CSV |
| --- | --- |
| ![Painel de estatísticas](docs/screenshots/estatisticas.jpg) | ![Importação com erros por linha](docs/screenshots/importacao.jpg) |

| Entrada | Celular | Tema escuro |
| --- | --- | --- |
| ![Tela de entrada](docs/screenshots/login.jpg) | ![Estudo no celular](docs/screenshots/estudo-mobile.jpg) | ![Estatísticas no tema escuro](docs/screenshots/estatisticas-escuro.jpg) |

## Funcionalidades

- **Agendamento FSRS-5** com retenção desejada configurável (90% por padrão), passos de aprendizado de 1 e 10 minutos e de reaprendizado de 10 minutos.
- **Sessão de estudo pelo teclado**: Espaço vira o cartão, 1 a 4 dão a nota, U ou Ctrl+Z desfaz. Cada botão mostra o intervalo que aquela nota vai gerar.
- **Desfazer** a última revisão, restaurando o estado exato do cartão a partir do log.
- **Baralhos e cartões** com busca, tags e edição.
- **Importação de CSV** com vírgula ou ponto e vírgula, cabeçalho opcional (`front/back` ou `frente/verso`), BOM do Excel e erro por linha, sem perder as linhas válidas.
- **Estatísticas** no fuso do usuário: revisões dos últimos 30 dias, taxa de retenção contra a meta, cartões por estado e previsão de carga para 14 dias, em gráficos SVG desenhados à mão e legíveis por leitor de tela.
- **Contas isoladas**: senhas com Argon2, tokens JWT e testes garantindo que um usuário nunca vê ou altera dados de outro.
- **Visual de ficha pautada**: cada cartão é uma ficha com pauta azul e cabeçalho vermelho, em Literata; a interface usa IBM Plex Sans e Plex Mono para intervalos e números.
- **Tema claro e escuro** automáticos, responsivo até 360 px, foco visível e respeito a `prefers-reduced-motion`.
- **Conta de demonstração** com quatro semanas de estudo simuladas, para o painel já nascer com dados.

## Arquitetura

```mermaid
flowchart LR
    subgraph Navegador
        UI[React 19 + TanStack Query]
    end
    subgraph API[FastAPI]
        R[Routers<br/>auth, decks, study, stats]
        S[Serviços<br/>importação CSV, estatísticas]
        F[scheduler/fsrs.py<br/>FSRS-5 puro]
        M[SQLAlchemy 2 async]
    end
    DB[(PostgreSQL<br/>ou SQLite)]

    UI -- "JSON + Bearer JWT" --> R
    R --> S
    R --> F
    R --> M
    S --> M
    M --> DB
```

Em produção a API também serve o build do front (`MEMORARE_STATIC_DIR`), então tudo roda numa única origem, sem CORS. O agendador não conhece banco, relógio nem HTTP: recebe o estado do cartão, a nota e o instante atual e devolve o novo estado. As decisões de projeto estão registradas em [`docs/adr`](docs/adr).

## Como o FSRS funciona

O FSRS modela a memória de cada cartão com três números:

- **Estabilidade (S)**: em quantos dias a chance de lembrar cai para 90%.
- **Dificuldade (D)**: de 1 a 10, o quanto o cartão resiste a ficar estável.
- **Recuperabilidade (R)**: a probabilidade de lembrar agora, que cai com o tempo desde a última revisão.

A curva de esquecimento do FSRS-5 é uma lei de potência:

$$R(t, S) = \left(1 + \frac{19}{81} \cdot \frac{t}{S}\right)^{-0{,}5}$$

O fator 19/81 faz com que R valha exatamente 0,9 quando t = S. O próximo intervalo é o tempo até R cair para a retenção desejada r:

$$I(r, S) = \frac{81}{19} \cdot S \cdot \left(r^{-2} - 1\right)$$

Com r = 0,9 o intervalo é a própria estabilidade. Depois de cada revisão:

- **Acertou** (Difícil, Bom ou Fácil): a estabilidade cresce mais para cartões fáceis, para memórias ainda fracas e para revisões feitas quando o cartão já estava sendo esquecido.

$$S' = S \cdot \left(1 + e^{w_8} \cdot (11 - D) \cdot S^{-w_9} \cdot \left(e^{w_{10}(1 - R)} - 1\right) \cdot b\right)$$

  onde b aplica a penalidade de Difícil (w₁₅) ou o bônus de Fácil (w₁₆).

- **Errou**: a estabilidade é recalculada para baixo, nunca acima da anterior, e o cartão entra em reaprendizado.

$$S'_f = \min\left(S,\ w_{11} \cdot D^{-w_{12}} \cdot \left((S + 1)^{w_{13}} - 1\right) \cdot e^{w_{14}(1 - R)}\right)$$

- **Dificuldade**: anda conforme a nota, com amortecimento perto de 10 e uma leve reversão à média para não travar cartões como "difíceis para sempre".

Os 19 pesos padrão (`w₀` a `w₁₈`) são os publicados pelo projeto [open-spaced-repetition](https://github.com/open-spaced-repetition). A implementação está em [`api/memorare/scheduler/fsrs.py`](api/memorare/scheduler/fsrs.py), com 32 testes cobrindo a curva, a ordem dos intervalos, os limites e a determinação.

## Como rodar

### Com Docker

```bash
cp .env.example .env
# defina MEMORARE_JWT_SECRET no .env
docker compose up --build
```

Abra <http://localhost:8000>. O container aplica as migrações ao subir. Para criar a conta de demonstração:

```bash
docker compose exec app python -m memorare.seed
```

Entre com `demo@memorare.dev` e senha `memorare-demo`.

### Em desenvolvimento

Requer Python 3.12+ e Node 22+.

```bash
make install   # .venv com a API em modo editável e dependências do front
make seed      # opcional: conta de demonstração no SQLite local
make api       # API em http://localhost:8000 (docs em /docs)
make web       # front em http://localhost:5173, com proxy para a API
```

As variáveis de ambiente estão documentadas em [`.env.example`](.env.example).

## Testes

```bash
make check     # ruff, mypy --strict, pytest, tsc e Vitest
```

- **API**: 67 testes com pytest e httpx, do agendador puro até a API completa: autenticação, isolamento entre contas, fila, revisão e desfazer com relógio controlado, importação, estatísticas por fuso, seed e uma checagem de que as migrações do Alembic geram exatamente o esquema dos modelos.
- **Front**: 27 testes com Vitest e Testing Library, incluindo a sessão de estudo dirigida pelo teclado.
- **PostgreSQL**: por padrão os testes usam SQLite. Para rodar contra Postgres:

```bash
MEMORARE_TEST_DATABASE_URL=postgresql+asyncpg://usuario:senha@localhost:5432/memorare_test make test
```

A CI no GitHub Actions roda tudo isso com um serviço Postgres, faz o build do front e da imagem Docker.

## Estrutura

```text
api/
  memorare/
    scheduler/fsrs.py    FSRS-5 puro
    routers/             auth, baralhos e cartões, estudo, estatísticas
    services/            importação de CSV e cálculo das estatísticas
    models.py            SQLAlchemy 2 (usuários, baralhos, cartões, logs)
    db.py                engine async e tipo de data sempre em UTC
    security.py          Argon2 e JWT
    seed.py              conta de demonstração
  migrations/            Alembic
  tests/
web/
  src/
    api/                 cliente tipado e sessão
    components/          layout, diálogo, estados, gráficos SVG
    pages/               entrada, baralhos, baralho, estudo, estatísticas
    styles.css           tokens de cor, temas e layout
docs/
  adr/                   decisões de arquitetura
  api.md                 resumo da API
  screenshots/
```

## API

A documentação interativa fica em `/docs` (Swagger) e `/redoc`, geradas pelo OpenAPI do FastAPI. Há um resumo em [`docs/api.md`](docs/api.md).

## Roadmap

- Otimizar os pesos do FSRS a partir do histórico de cada usuário.
- Markdown e imagens nos cartões.
- Importação de baralhos do Anki (`.apkg`).
- Limite diário de cartões novos por baralho.
- Modo offline com service worker e sincronização.
- Testes end-to-end com Playwright na CI.

## Licença

[MIT](LICENSE).

---

Desenvolvido por [Lucas Ferreira Pinto](https://github.com/lucasf5)

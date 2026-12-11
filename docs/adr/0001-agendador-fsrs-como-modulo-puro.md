# 0001. Agendador FSRS como módulo puro

- Status: aceita
- Data: 2026-12-11

## Contexto

O coração do Memorare é decidir quando cada cartão volta. Esse cálculo tem fórmulas numéricas delicadas, depende do instante exato da revisão e precisa ser fácil de auditar e de trocar por uma versão nova do algoritmo. Se ele lesse o relógio, consultasse o banco ou conhecesse HTTP, cada teste precisaria montar todo o resto, e bugs de agendamento ficariam escondidos atrás de detalhes de infraestrutura.

Havia duas opções: usar a biblioteca `fsrs` publicada no PyPI ou implementar o FSRS-5 diretamente.

## Decisão

Implementar o FSRS-5 em `memorare/scheduler/fsrs.py` como um módulo puro:

- Sem I/O, sem relógio e sem estado global. Toda função recebe o instante atual como argumento.
- `CardState` é um dataclass imutável; `Scheduler.review` devolve um estado novo em vez de alterar o anterior.
- Os pesos e a retenção desejada ficam em `Parameters`, validados na construção.
- A camada de banco só converte entre a linha `Card` e `CardState` (`Card.schedule()` e `Card.apply()`).

## Consequências

- O algoritmo é testado de forma exaustiva e determinística, sem banco: curva de esquecimento, ordem dos intervalos (Difícil ≤ Bom < Fácil), limites de dificuldade e estabilidade, passos de aprendizado.
- A API mostra nos botões o intervalo de cada nota chamando `Scheduler.preview`, a mesma função usada para gravar a revisão; a interface nunca promete um intervalo diferente do que será aplicado.
- O seed da conta de demonstração reaproveita o mesmo agendador para simular semanas de estudo.
- Uma dependência a menos, ao custo de acompanhar manualmente mudanças nas próximas versões do FSRS. Os pesos padrão estão isolados numa constante para facilitar essa troca, e a otimização de pesos por usuário fica para o roadmap.

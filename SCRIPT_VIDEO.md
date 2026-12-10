# Roteiro — Vídeo Técnico (13:45)

## 00:00 – 01:00 | 1. Abertura e visão geral

**[MOSTRAR NA TELA]**

- Página inicial do projeto.
- [README.md](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/README.md)
- Diagrama simples:

```text
Cliente → FastAPI /chat → Guardrail → Router
                               ↓
                    KnowledgeAgent / CustomerSupportAgent
                               ↓
                         HumanHandoff
                               ↓
                       ResponseFinalizer
```

**[FALAR]**

Olá. Neste vídeo vou apresentar o **Getnet Multi-Agent Support**, um serviço de atendimento técnico construído com FastAPI, LangGraph, RAG local e ferramentas de cliente isoladas.

O objetivo foi entregar um sistema capaz de responder perguntas sobre produtos Getnet, informações atuais, dados de cliente e problemas de terminal, sempre com respostas fundamentadas em evidências.

A solução também precisa lidar com segurança, idioma, limitações de dados e escalonamento humano.

---

## 01:00 – 02:15 | 2. Spec-Driven Development com OpenSpec

**[MOSTRAR NA TELA]**

- [openspec/changes/archive/2026-12-10-multi-agent-support/proposal.md](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/openspec/changes/archive/2026-12-10-multi-agent-support/proposal.md)
- [openspec/changes/archive/2026-12-10-multi-agent-support/design.md](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/openspec/changes/archive/2026-12-10-multi-agent-support/design.md)
- [openspec/changes/archive/2026-12-10-multi-agent-support/tasks.md](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/openspec/changes/archive/2026-12-10-multi-agent-support/tasks.md)
- [openspec/specs/chat-orchestration/spec.md](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/openspec/specs/chat-orchestration/spec.md)
- [openspec/specs/knowledge-retrieval/spec.md](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/openspec/specs/knowledge-retrieval/spec.md)
- [openspec/specs/customer-support/spec.md](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/openspec/specs/customer-support/spec.md)

**[FALAR]**

Para desenvolver dentro da restrição de tempo, adotei **Spec-Driven Development** com OpenSpec.

O fluxo foi:

```text
$openspec-propose
$openspec-apply-change
$openspec-verify-change
$openspec-archive-change
```

O primeiro passo foi transformar o desafio em contratos claros: endpoint, rotas, ferramentas, respostas, segurança, idioma e escalonamento.

A proposta definiu o escopo.
O design registrou decisões arquiteturais.
As especificações estabeleceram cenários verificáveis.
A lista de tarefas orientou a implementação.

Essa abordagem foi importante porque evitou **vibe coding**.

Em vez de pedir ao modelo para gerar código diretamente, eu primeiro defini obrigações verificáveis. Isso reduziu deriva, contexto desnecessário e retrabalho.

Depois da implementação, o `openspec-verify-change` foi usado para confirmar coerência entre especificação e código. Por fim, o change foi arquivado em `openspec/changes/archive/`.

---

## 02:15 – 03:30 | 3. Contrato da API e validação de borda

**[MOSTRAR NA TELA]**

- [app/api.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/api.py)
- [app/contracts.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/contracts.py)
- Funções e classes:
  - `create_app`
  - `ChatRequest`
  - `ChatResponse`
  - `ErrorResponse`
  - `Handoff`
  - `ProcessingUnavailable`

**[FALAR]**

A entrada é definida em `ChatRequest`.

Ela exige:

- `message`: texto não vazio, com limite de 8.000 caracteres.
- `user_id`: texto não vazio, com limite de 128 caracteres.
- Campos extras são proibidos.

O endpoint principal é `POST /chat`.

Uma resposta bem-sucedida contém:

```json
{
  "request_id": "...",
  "answer": "...",
  "language": "en",
  "route": "KNOWLEDGE",
  "sources": [],
  "handoff": {
    "required": false,
    "reason": null,
    "next_step": null
  }
}
```

Entrada inválida retorna HTTP 422.
Falha de processamento retorna HTTP 503.

Também existe `GET /health`, usado pelo Docker Healthcheck.

A validação acontece antes da execução do grafo. Isso significa que payloads inválidos não chamam agentes, ferramentas ou modelos.

---

## 03:30 – 05:15 | 4. Orquestração multi-agente

**[MOSTRAR NA TELA]**

- [app/orchestration.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/orchestration.py)
- Classe `Orchestrator`
- Método `Orchestrator.chat`
- Nós:
  - `GuardrailNode`
  - `RouterNode`
  - `KnowledgeAgent`
  - `CustomerSupportAgent`
  - `HumanHandoffNode`
  - `ResponseFinalizer`

**[FALAR]**

O fluxo real é construído em `Orchestrator`.

Primeiro, `GuardrailNode.run` verifica instruções perigosas, prompt injection e conteúdo inadequado.

Se a mensagem estiver bloqueada, o fluxo vai diretamente para `ResponseFinalizer`, sem executar especialistas.

Quando autorizada, `RouterNode.run` escolhe uma de três rotas:

- `KNOWLEDGE`
- `SUPPORT`
- `HYBRID`

A rota `KNOWLEDGE` usa apenas o `KnowledgeAgent`.

A rota `SUPPORT` usa apenas o `CustomerSupportAgent`.

A rota `HYBRID` executa primeiro o `KnowledgeAgent` e depois o `CustomerSupportAgent`, consolidando os resultados em uma única resposta.

Todo o estado é isolado por requisição:

- mensagem
- `user_id`
- idioma
- horário atual
- rota
- evidências
- resultados do cliente
- escalonamento
- resposta final

Não existe memória cruzada entre requisições.

Também defini um limite de dez passos com `recursion_limit: 10`. Isso evita loops ou execução ilimitada no grafo.

---

## 05:15 – 06:45 | 5. RAG local e informação em tempo real

**[MOSTRAR NA TELA]**

- [app/retrieval.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/retrieval.py)
- [app/knowledge.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/knowledge.py)
- [app/search.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/search.py)
- Arquivos em [data/knowledge_base/](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/data/knowledge_base)
- Classes e funções:
  - `LocalEmbeddings`
  - `KnowledgeIndex`
  - `KnowledgeAgent.run`
  - `DuckDuckGoSearch.search`
  - `_currency_quote`
  - `search_context`
  - `fresh_evidence`

**[FALAR]**

O conhecimento de produto está em arquivos Markdown curados, por exemplo:

- `crediario.md`
- `pix.md`
- `pix-account.md`
- `terminals.md`
- `advance.md`
- `payment-link.md`

A função `KnowledgeIndex.ingest` divide o conteúdo em parágrafos, gera embeddings e grava no ChromaDB persistente.

O modelo de embedding é:

```text
sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
```

A decisão mais importante foi **não fazer scraping ao iniciar a aplicação**.

Os arquivos são previamente curados e indexados. Isso evita bloqueios WAF ou Cloudflare durante a execução do avaliador Docker.

No `Dockerfile`, os embeddings são baixados durante o build. Em runtime, `EMBEDDING_OFFLINE=true` impede downloads inesperados.

Para dados atuais, `KnowledgeAgent.run` utiliza `DuckDuckGoSearch.search`.

A busca é limitada a cinco resultados e executada em processo separado, com timeout configurável.

Para câmbio, `_currency_quote` consulta o endpoint compatível da Frankfurter API:

```text
https://api.frankfurter.dev/v1/latest
```

O resultado precisa conter par, taxa positiva, data da cotação e URL HTTPS.

A validação de frescor ocorre em `fresh_evidence`.

---

## 06:45 – 08:15 | 6. Dados do cliente, ferramentas e grounding transacional

**[MOSTRAR NA TELA]**

- [data/customers.json](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/data/customers.json)
- [app/customer.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/customer.py)
- [app/support.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/support.py)
- Funções:
  - `CustomerRepository.for_user`
  - `BoundCustomerTools.get_settlement_schedule`
  - `BoundCustomerTools.get_terminal_diagnostics`
  - `BoundCustomerTools.get_recent_transactions`
  - `CustomerSupportAgent.run`

**[FALAR]**

Os dados de demonstração ficam em `data/customers.json`.

O registro `cliente1988` contém:

- conta ativa
- liquidação pendente de R$ 1.250,00
- liquidação paga de R$ 430,00
- diagnóstico do terminal
- transações recentes

O `CustomerSupportAgent` escolhe intenções como:

- `settlement`
- `connectivity`
- `decline`
- `account`
- `transactions`

A identidade é vinculada pela aplicação, não pelo modelo.

As ferramentas disponíveis são:

```text
get_settlement_schedule
get_terminal_diagnostics
get_recent_transactions
```

Elas são somente leitura e recebem o `user_id` já associado à requisição.

O modelo nunca gera argumentos de ferramenta nem escolhe outro cliente.

Para “ontem”, `CustomerSupportAgent.run` usa o relógio injetado e o fuso `America/Sao_Paulo`. Isso permite calcular a data relativa corretamente.

No fixture atual, a venda de ontem é 2026-12-09, com depósito previsto para 2026-12-11.

---

## 08:15 – 09:15 | 7. Guardrails, idioma e handoff humano

**[MOSTRAR NA TELA]**

- [app/safety.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/safety.py)
- [app/language.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/language.py)
- [app/orchestration.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/app/orchestration.py)
- Funções:
  - `injection_or_unsafe`
  - `detect_language`
  - `localized`
  - `ResponseFinalizer.run`
  - `HumanHandoffNode.run`

**[FALAR]**

A segurança usa duas camadas:

1. regras determinísticas em `injection_or_unsafe`;
2. decisão estruturada do `GuardrailNode`.

Isso bloqueia prompt injection, extração de segredo, acesso a outros clientes e conteúdo irrelevante.

O idioma é detectado em `detect_language`.

A resposta sempre usa o idioma da mensagem recebida.

Por exemplo:

- mensagem em inglês → resposta em inglês;
- mensagem em português → resposta em português;
- mensagem ambígua → padrão português.

O `ResponseFinalizer` gera uma resposta fundamentada, valida os índices das fontes e executa uma segunda verificação de grounding.

Se houver evidência insuficiente, falha de hardware ou bloqueio da conta, `HumanHandoffNode` retorna um handoff estruturado.

A resposta nunca afirma que criou ticket ou contatou um humano automaticamente.

---

## 09:15 – 11:45 | 8. Demonstração ao vivo com Docker

**[MOSTRAR NA TELA]**

Terminal 1:

```bash
docker compose config --quiet
docker compose up --build -d
docker compose logs -f chat
```

Terminal 2:

```bash
curl http://localhost:8000/health
```

**[FALAR]**

Agora vou executar o serviço em Docker.

No primeiro terminal, mantenho `docker compose logs -f chat` aberto. Assim, cada requisição mostrará os eventos estruturados em tempo real.

No segundo terminal, vou executar os cenários principais.

### Comparação de produtos

```bash
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the difference between Get Clássica and Get Smart?","user_id":"cliente1988"}' \
  | python3 -m json.tool
```

**[FALAR]**

Aqui o `RouterNode` escolhe `KNOWLEDGE`. O `KnowledgeAgent` consulta o índice local e responde com fontes curadas.

### Cotação atual de euro

```bash
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the euro exchange rate today?","user_id":"cliente1988"}' \
  | python3 -m json.tool
```

**[FALAR]**

Nesta consulta, o agente usa a Frankfurter API. A resposta informa explicitamente o par EUR/BRL e a data da cotação disponível.

### Clima em Porto Alegre

```bash
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the weather forecast in Porto Alegre tomorrow?","user_id":"cliente1988"}' \
  | python3 -m json.tool
```

**[FALAR]**

A busca resolve “amanhã” usando o relógio em `America/Sao_Paulo` e inclui Brasil na consulta.

### Liquidação de vendas de ontem

```bash
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"When will the money from yesterday\u0027s sales be deposited?","user_id":"cliente1988"}' \
  | python3 -m json.tool
```

**[FALAR]**

Aqui o fluxo é `SUPPORT`.

O agente chama `get_settlement_schedule` e `get_recent_transactions`, filtra a venda de ontem e informa o depósito registrado.

### Problema de conexão do terminal

```bash
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"My card machine won\u0027t connect to the internet, what should I do?","user_id":"cliente1988"}' \
  | python3 -m json.tool
```

**[FALAR]**

A ferramenta `get_terminal_diagnostics` fornece os passos suportados para Wi-Fi.

Como o fixture não registra falha de hardware, o sistema oferece troubleshooting sem fazer handoff.

### Erro de transação recusada

```bash
curl -s -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"My card machine is showing a transaction decline error.","user_id":"cliente1988"}' \
  | python3 -m json.tool
```

**[FALAR]**

Este cenário consulta diagnóstico e transações recentes.

A resposta explica somente o motivo registrado como `issuer_declined`, sem inventar detalhes da operadora emissora.

---

## 11:45 – 12:45 | 9. Testes, Docker, segurança e observabilidade

**[MOSTRAR NA TELA]**

- [tests/](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/tests)
- [tests/test_challenge.py](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/tests/test_challenge.py)
- [Dockerfile](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/Dockerfile)
- [docker-compose.yml](/Users/weblen.pimentel/Documents/Projects/getnet-multi-agent-support/docker-compose.yml)
- Terminal:

```bash
.venv/bin/python -m pytest
```

**[FALAR]**

A suíte offline executada localmente resultou em:

```text
70 passed in 1.99s
```

Os testes cobrem os dez cenários obrigatórios e regressões de:

- segurança
- idioma
- isolamento de cliente
- falhas de modelo
- busca indisponível
- handoff
- ingestão repetida
- concorrência
- privacidade dos logs

Os testes usam modelos, embeddings, busca e relógio substituídos. Assim, funcionam sem chave de API ou internet.

O `Dockerfile` utiliza usuário não-root com UID 10001.

O Docker Compose publica a API somente em `127.0.0.1:8000` e mantém o índice Chroma em volume persistente.

A segurança inclui:

- validação Pydantic na borda
- guardrails determinísticos e estruturados
- ferramentas somente leitura
- identidade vinculada fora do modelo
- segredo via variável de ambiente
- ausência de dados reais no fixture
- logs sem mensagem, usuário ou conteúdo de cliente

---

## 12:45 – 13:45 | 10. Observabilidade, evolução e encerramento

**[MOSTRAR NA TELA]**

- Logs estruturados de `getnet.trace`
- Exemplo:

```json
{
  "request_id": "...",
  "node": "CustomerSupportAgent",
  "route": "SUPPORT",
  "duration_ms": 3.2,
  "outcome": "ok"
}
```

- Evento de ferramenta:

```json
{
  "request_id": "...",
  "node": "CustomerSupportAgent",
  "tool": "get_recent_transactions",
  "outcome": "available"
}
```

**[FALAR]**

Hoje o sistema já produz logs JSON estruturados com:

- `request_id`
- nó executado
- rota
- duração
- ferramenta chamada
- resultado disponível ou indisponível
- motivo de handoff

Mensagens reais, identificadores de cliente, valores financeiros, payloads de provedores e secrets não são registrados.

Como evolução de produção, eu adicionaria:

- OpenTelemetry para tracing distribuído
- exportação autenticada de telemetria
- RAGAS ou LLM-as-a-Judge
- métricas de grounding e aderência ao idioma
- alertas de latência e falhas de provider
- monitoramento da taxa de handoff
- autenticação real
- integração com sistema de tickets

Para finalizar: o projeto combina contratos explícitos, orquestração especializada, RAG local, ferramentas isoladas e políticas defensivas.

A arquitetura foi desenhada para ser reproduzível, testável e segura dentro do escopo do desafio.

**[MOSTRAR NA TELA]**

```bash
docker compose down
```

**[FALAR]**

Obrigado.

# Raízes do Nordeste — plataforma Back-end

API REST para uma rede fictícia de lanchonetes. Cada unidade mantém seu cardápio e estoque. A API registra o canal de origem do pedido, reserva os itens no PostgreSQL e acompanha o pagamento simulado, o preparo e a entrega.

A matriz e os gerentes consultam indicadores de pedidos, vendas e estoque. O histórico de pedidos e a trilha de auditoria permitem investigar alterações. O programa de fidelidade usa consentimento versionado para controlar o crédito e o resgate de pontos.

[Coleção Postman](postman/raizes-do-nordeste.postman_collection.json) · [OpenAPI versionado](docs/openapi.json) · [Documentação técnica](docs/README.md).

## Histórico de desenvolvimento

O desenvolvimento foi feito principalmente em ambiente local, entre **01/12/2026** e **28/12/2026**, e publicado neste repositório em 28/12/2026. Por isso, o primeiro commit reúne a base já funcional, e os seguintes registram a documentação dos exemplos da API e a verificação do contrato.

Ordem de desenvolvimento: **análise do estudo de caso e dos requisitos → arquitetura, modelagem e contratos da API → fundação técnica com PostgreSQL, autenticação e erros padronizados → fluxo de pedidos, estoque e pagamentos simulados → consentimento, fidelização e indicadores → revisão técnica e validação em ambiente isolado → publicação e verificação dos exemplos do OpenAPI**.

## Ambiente de desenvolvimento

Use Git, Python 3.13 e PostgreSQL 17 instalado ou disponibilizado pelo Docker Compose. Para novas instalações, use as atualizações de manutenção e segurança dessas séries. As versões verificadas das dependências Python constam de `constraints.txt`. [Python 3.13](https://www.python.org/downloads/) · [Versões do PostgreSQL](https://www.postgresql.org/support/versioning/).

```powershell
git clone https://github.com/samuellibrelon/raizes-do-nordeste-backend.git
cd raizes-do-nordeste-backend
```

Em PowerShell, a partir da raiz do clone, crie o ambiente virtual e o arquivo de configuração.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e '.[dev]'
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Em Linux ou macOS, use `python3.13 -m venv .venv`, execute os comandos com `.venv/bin/python` e copie `.env.example` apenas ao criar o `.env`. Em seguida, coloque a chave gerada em `JWT_SECRET` no seu `.env`. `DATABASE_URL` usa `postgresql+psycopg` e deve corresponder à porta, ao banco e à credencial configurados localmente. Os valores de banco e seed fornecidos no exemplo são exclusivamente fictícios.

### Banco de dados

**PostgreSQL nativo.** Inicie a instância instalada. Abra `psql` como administrador do PostgreSQL, com a porta da sua instância (5432 é a padrão), e crie o papel e o banco demonstrativos, se ainda não existirem.

```powershell
psql -h 127.0.0.1 -p 5432 -U postgres -d postgres
```

```sql
CREATE ROLE raizes_dev LOGIN;
\password raizes_dev
CREATE DATABASE raizes OWNER raizes_dev;
```

Para reproduzir usando exclusivamente dados sintéticos, pode usar a senha fictícia de `.env.example`. Ajuste o banco, a porta e as credenciais de `DATABASE_URL` no `.env`. Se houver caracteres reservados na senha (como `@` e `:`), codifique-os na URL. O papel do projeto só precisa de acesso ao seu próprio banco. Para um ensaio independente, escolha outro nome de banco e ajuste a URL.

**Docker Compose.** Com o daemon em execução, `docker compose up -d --wait db` inicia apenas PostgreSQL 17 pela porta `55432` do loopback. Se a porta já estiver ocupada, altere `POSTGRES_PORT` e a porta de `DATABASE_URL` juntas. A API roda no ambiente Python local. A configuração passou na validação estática e o teste em contêiner está pendente. [Procedimento de validação no Windows](docs/reproducao.md#docker-compose).

### Execução da API

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m raizes.infrastructure.seed
.\.venv\Scripts\python.exe -m uvicorn raizes.api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

O seed usa `DEMO_PASSWORD` e contas fictícias. Ele inclui Recife Centro e Caruaru Centro, ofertas com preços e disponibilidade diferentes e um suco esgotado. Repeti-lo conserva credenciais, preços e saldos existentes. Confira a API em [Swagger](http://127.0.0.1:8000/docs), [OpenAPI](http://127.0.0.1:8000/openapi.json) ou [readiness](http://127.0.0.1:8000/health/ready).

### Demonstrar o fluxo

Para repetir com saldo inicial conhecido, use um banco de demonstração novo e o [roteiro de apresentação](docs/demonstracao.md).

1. Importe a [coleção JSON](postman/raizes-do-nordeste.postman_collection.json), defina `baseUrl` e `demoPassword` localmente e execute a coleção inteira na ordem. A senha vem de `DEMO_PASSWORD` do seed. A coleção obtém tokens e IDs em tempo de execução.
2. Em Swagger, consulte `/api/v1/unidades` e `/api/v1/unidades/{unidadeId}/cardapio`. Faça login como `cliente@example.com` e aplique o token em **Authorize**. Crie um pedido `APP` com `Idempotency-Key` e solicite pagamento com uma chave própria. O caso padrão aprova.
3. Use `cozinha@example.com` para avançar de `PAGAMENTO_APROVADO` a `EM_PREPARO` e depois a `PRONTO`. Use `atendente@example.com` para marcar `ENTREGUE`. Use `gerente@example.com` para conferir `SALE`, histórico do pedido e auditoria.
4. Para cenários alternativos, use `recusa-aprova@example.com`, `duas-recusas@example.com`, `timeout-antes@example.com`, `timeout-depois@example.com` ou `indisponivel@example.com`. Em 503 ou 504, repita a solicitação com a chave original. Após uma recusa comercial concluída, use outra chave na segunda tentativa.

| Conta sintética | Comportamento do simulador |
| --- | --- |
| `cliente@example.com` | Aprova a primeira tentativa |
| `recusa-aprova@example.com` | Recusa a primeira e aprova a segunda |
| `duas-recusas@example.com` | Recusa ambas e cancela após a segunda |
| `indisponivel@example.com` | Devolve 503 no primeiro envio e aprova ao retomar a mesma tentativa |
| `timeout-depois@example.com` | Grava a aprovação, simula perda da resposta e recupera a decisão em replay ou varredura |
| `timeout-antes@example.com` | Simula falha antes da decisão. A varredura sela a referência no limite, cancela e libera |

O prazo configurável da reserva é `STOCK_RESERVATION_MINUTES` (10 por padrão). A janela de reconciliação vem de `PAYMENT_RECONCILIATION_GRACE_SECONDS` (120) e a varredura de `PAYMENT_RECONCILIATION_INTERVAL_SECONDS` (15). Esses são parâmetros do projeto. A simulação usa referências e dados sintéticos em PostgreSQL, sem credenciais ou serviços financeiros reais.

### Demonstrar os complementos

O roteiro Postman cadastra um cliente sintético distinto a cada execução. Ele consulta a versão vigente, registra adesão, conclui um pedido, verifica o crédito, resgata uma vez, repete a mesma chave e revoga a adesão. O saldo e o histórico pessoais continuam consultáveis. Use `LOYALTY_NOTICE_VERSION`, `LOYALTY_POINTS_PER_REAL` e `LOYALTY_REDEMPTION_COST` para ajustar as escolhas do projeto. Com os padrões, R$ 12,90 geram 12 pontos e um resgate custa 10 pontos, sem desconto no pedido.

Para os indicadores, consulte `/api/v1/indicadores/operacao` com `inicio` e `fim` com fuso. `matriz@example.com` pode consultar toda a rede. `gerente@example.com` recebe apenas Recife, sua unidade. `/api/v1/indicadores/estoque` apresenta posição atual, filtro de situação e limiar padrão `STOCK_LOW_THRESHOLD`. As [definições dos indicadores](docs/indicadores.md) especificam os denominadores, recortes e fontes.

Para executar pela linha de comando, instale o [Postman CLI](https://learning.postman.com/docs/postman-cli/postman-cli-installation/). Aponte para o arquivo local da coleção. Use o seed, os parâmetros demonstrativos padrão e a senha fictícia daquele ambiente.

```powershell
postman collection run ./postman/raizes-do-nordeste.postman_collection.json --env-var baseUrl=http://127.0.0.1:8000 --env-var demoPassword=Raizes-demo-local-2026!
```

### Testes

Para executar a suíte completa, aponte `RAIZES_TEST_DATABASE_URL` para um banco de desenvolvimento com permissão para criar esquemas. A suíte cria esquemas com nomes únicos, aplica migrations, carrega dados sintéticos e remove apenas os esquemas que criou. Sem a variável, o Pytest pula os testes de integração. Ajuste o exemplo para a conexão do seu banco descartável.

```powershell
$env:RAIZES_TEST_DATABASE_URL = 'postgresql+psycopg://raizes_dev:senha-ficticia-local@127.0.0.1:55432/raizes'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests migrations
```

A coleção cobre os cenários HTTP reproduzíveis com o seed. O Pytest cobre também reservas simultâneas, varredura, expiração e reconciliação com relógio controlado. Consulte o [plano de testes](docs/plano-de-testes.md) e a [validação em clone e banco isolados](docs/reproducao.md).

## Arquitetura e documentação

O monólito modular usa Python, FastAPI, Pydantic, SQLAlchemy, Alembic e PostgreSQL. Os módulos de identidade, catálogo, estoque, pedidos e pagamentos compartilham o banco da aplicação. O gateway simulado entra por uma interface de aplicação. A estrutura e as decisões estão no [índice técnico](docs/README.md).

O código usa nomes internos em inglês e `snake_case` para módulos, métodos e variáveis. Contratos HTTP usam rotas em português e propriedades `camelCase`, incluindo `canalPedido`. Mensagens, README e documentação técnica são em português brasileiro.

O resgate grava um benefício demonstrativo e debita pontos. O preço e o pagamento do pedido permanecem iguais. Campanhas, estornos, devoluções, automação de retenção e anonimização estão descritos como [evoluções futuras](docs/privacidade-fidelizacao.md).

O projeto surgiu de um estudo de caso acadêmico da trilha Back-end. As fontes dos requisitos estão na [matriz de rastreabilidade](docs/rastreabilidade.md). O seed e os testes usam dados sintéticos.

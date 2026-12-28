# Arquitetura

```mermaid
flowchart TB
    C[APP · WEB · PICKUP · TOTEM · BALCAO · operação]
    subgraph B[Monólito modular]
        API["API FastAPI e Pydantic<br/>Identidade, escopo, contratos e OpenAPI"]
        APP["Application<br/>Casos de uso e fronteiras transacionais"]
        D["Domain<br/>Canais, saldo e transições"]
        I["Infrastructure<br/>Repositório SQLAlchemy e migrations Alembic"]
        P[Interface PaymentGateway]
        R["Varredura periódica<br/>Expiração e reconciliação"]
        L["Privacidade e fidelidade<br/>Consentimento e ledger por titular"]
        O["Indicadores operacionais<br/>Agregações em snapshot de leitura"]
        API --> APP
        APP --> D
        APP --> I
        APP --> P
        R --> APP
        API --> L
        APP --> L
        API --> O
    end
    DB[(PostgreSQL)]
    MOCK["Gateway mock local<br/>Decisão durável em transação independente"]
    C -->|HTTP local| API
    I --> DB
    L --> DB
    O --> DB
    MOCK -. implementa .-> P
    MOCK --> DB
```

O mock simula a integração por uma interface e transação independente. Ele compartilha a instância PostgreSQL na demonstração, com uma tabela de decisões própria. Os testes de integração usam PostgreSQL nativo. A [validação de reprodução](../reproducao.md) descreve o ensaio local de leitura e o procedimento de Compose.

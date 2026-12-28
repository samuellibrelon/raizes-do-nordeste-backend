# Fundação técnica e verificação do ambiente

## Verificações da infraestrutura

| Componente | Estado | Verificação |
| --- | --- | --- |
| Configuração com `.env` e versões verificadas | Implementado e testado | Configuração válida, rejeição de entrada inválida e tempos de reserva e reconciliação configuráveis |
| PostgreSQL 17.12 nativo e SQLAlchemy | Implementado e testado | Conexão TCP no loopback e consulta pelo papel `raizes_dev` |
| Compose com PostgreSQL 17 | Configuração verificada | Docker Compose 2.39.4 aceitou a configuração com `config --quiet`. Execução do contêiner pendente de um daemon Docker |
| Migration `0001_foundation` | Implementada e testada | Aplicada a PostgreSQL vazio. `alembic current` on head e `alembic check` sem diferenças detectadas |
| Unidades e identidades | Implementadas e testadas | PKs, FK para unidade, login único e restrições de perfis. Seed sintético repetível |
| Cadastro e login | Implementados e testados | Perfil de cliente no autocadastro, Argon2id, login com JWT e credenciais inválidas uniformes |
| Consulta do próprio perfil | Implementada e testada | Validação de token e identidade ativa por requisição. Bloqueio 403 para totem |
| HTTP, OpenAPI, logs e saúde | Implementados e testados | Swagger, OpenAPI, 401/403/409/422, padrões de erro, correlação e proteção de segredos em logs, readiness 503 sem banco |

## Verificações executadas

- Pytest com PostgreSQL 17.12 e esquema isolado: 24 testes passaram. A biblioteca Starlette emitiu um aviso de depreciação do adaptador de testes com HTTPX. Os testes concluíram a execução com esse aviso.
- `ruff check src tests migrations` e `alembic check` passaram. Os testes verificam token assinado, expiração, emissor, público-alvo, rejeição de assinatura indevida e conta inativada depois do login.
- A API foi iniciada em Uvicorn no loopback. Readiness respondeu `ok`, login e Swagger retornaram 200, o perfil retornou `CLIENTE`, o OpenAPI 3.1.0 foi servido e o login incluiu `X-Request-ID`.
- Os testes de logs HTTP verificaram a ausência de e-mail, senha de entrada e parâmetros da URL.

## PostgreSQL no ambiente Windows

O ensaio usou um cluster PostgreSQL 17.12 no loopback e um papel com propriedade do banco de desenvolvimento. O [README](../README.md#banco-de-dados) documenta o provisionamento com PostgreSQL nativo, e o [guia de reprodução](reproducao.md#docker-compose) descreve a opção com Docker Compose.

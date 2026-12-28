# Reprodução e links de entrega

Siga o [README](../README.md) em um clone novo. Use ambiente virtual, `.env` e banco dedicados.

## Ensaio em clone novo

Ambiente do ensaio de 28/12/2026: clone limpo, ambiente virtual novo, Windows 11, Python 3.13.1, Node.js 24.18.0 e PostgreSQL 17.12. As [evidências por cenário](evidencias-finais.md) registram os resultados e os IDs de correlação da execução.

| Passo | Resultado observado |
| --- | --- |
| Preparar clone, `.env` e dependências | Instalação com `constraints.txt` concluída. `pip check` aprovou. Chave JWT gerada localmente. |
| Iniciar banco separado | Cluster PostgreSQL dedicado em loopback e porta alternativa. Banco de demonstração independente e esquemas únicos para Pytest. |
| Migrar e repetir seed | Quatro migrations aplicadas a partir de banco vazio, versão `0004_indicators` e `alembic check` sem divergência. Seed executado duas vezes. Duas unidades disponíveis. |
| Iniciar API e consultar documentação | Readiness 200. Swagger renderizado em Chrome. Especificação HTTP idêntica ao JSON versionado, com 27 caminhos e 32 operações. |
| Testar autenticação, caminho crítico e indicadores | 74 requisições HTTP e 151 verificações Newman, sem falhas. Repetidas com o Postman CLI 1.104.0 em um novo banco e Python 3.13.18, com o mesmo resultado. O fluxo confirmou entrega. A consulta da matriz agregou duas entregas e oito tentativas. [Evidências por cenário](evidencias-finais.md). |
| Executar toda a regressão | 60 testes Pytest aprovados tanto no Python 3.13.1 já instalado quanto no 3.13.18 em ambiente virtual separado, sem pulos. Um aviso de depreciação do adaptador de testes. Ruff, formatação e `git diff --check` aprovados. |

Pytest aceita `--junitxml=pytest.xml`. No Postman CLI, acrescente `--output ./output/postman` para exportar o resumo e as execuções em YAML. Preserve os relatórios HTTP completos em pasta local: podem registrar senhas ou tokens de demonstração.

## Verificação do contrato e da coleção

A revisão dos exemplos do OpenAPI validou 13 corpos de requisição e 32 respostas de sucesso contra os respectivos schemas JSON. O teste `test_openapi_documents_json_examples_and_matches_export` confere a presença dos exemplos e compara o OpenAPI servido pela API com o [arquivo versionado](openapi.json).

A regressão dessa revisão passou com 61 testes em Python 3.13.18 e PostgreSQL 17.12 isolado. A coleção foi repetida em um banco recém-migrado com o seed e completou 74 requisições e 151 verificações no Postman CLI, sem falhas. O aviso de depreciação do adaptador de testes da Starlette permaneceu.

## Ensaio de latência local

Leituras HTTP do cardápio de Recife com `disponivel=true&limit=20`. Cliente httpx 0.29.0 em loopback, conexão reutilizada, Uvicorn com um processo, PostgreSQL 17.12 no mesmo computador Windows 11 com Intel Core i5-12450H e cerca de 16 GiB de RAM. Vinte requisições sequenciais de aquecimento antecederam dois lotes de 200. Tempo medido no cliente da chamada até a resposta, com timeout de 5 s. O p95 é o valor na posição `ceil(0,95 × N)` da amostra ordenada.

| Concorrência | Requisições | Mediana | p95 | Máxima | Erros |
| --- | --- | --- | --- | --- | --- |
| 1 | 200 | 4,92 ms | 5,67 ms | 8,84 ms | 0 |
| 8 | 200 | 31,64 ms | 66,49 ms | 167,04 ms | 0 |

O resultado abrange uma leitura com seed e um único ensaio. Carga de escrita, escala multiunidade e disponibilidade em pico exigiriam avaliações próprias.

## Docker Compose

No Windows, verifique `wsl --version` e execute `wsl --update` se necessário. Instale o Docker Desktop para Windows, escolha o backend WSL 2, abra o aplicativo, aceite os termos e espere o motor ficar disponível. Confirme `docker version` (cliente e servidor) e `docker compose version` em um novo PowerShell. [Instalação oficial do Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/).

Na raiz do clone, use um `.env` de demonstração. Escolha uma porta livre em `POSTGRES_PORT` e use a mesma porta em `DATABASE_URL`. Com o PostgreSQL nativo em 55432, por exemplo, pode usar 55434 para o Compose. O volume inicial é criado para o nome de projeto escolhido.

```powershell
docker compose -p raizes-avaliacao config --quiet
docker compose -p raizes-avaliacao up -d --wait db
docker compose -p raizes-avaliacao ps
docker compose -p raizes-avaliacao exec db pg_isready
```

Execute as migrations, o seed e o Uvicorn no host com a URL desse banco e confira `/health/ready`, `/docs`, o login e a execução da coleção. Ao encerrar, `docker compose -p raizes-avaliacao down` remove a instância de execução e conserva o volume. Escolha um nome de projeto novo para reproduzir com volume vazio e preservar o anterior.

O arquivo `compose.yaml` passou por `config --quiet` com Compose v2.39.4. O teste de acesso a contêiner retornou erro de conexão com o daemon, e o ambiente também não tinha o aplicativo Docker Desktop nem o socket no Ubuntu do WSL. A execução em contêiner está pendente. O procedimento nativo do README é a alternativa validada.

<a id="links-para-o-relatório"></a>

## Links de acesso

| Entregável | Endereço |
| --- | --- |
| Repositório e execução | [GitHub](https://github.com/samuellibrelon/raizes-do-nordeste-backend) · [README](../README.md#ambiente-de-desenvolvimento) |
| Coleção | [Arquivo JSON no repositório](../postman/raizes-do-nordeste.postman_collection.json) |
| Contrato da API | [OpenAPI JSON no repositório](openapi.json) |
| Swagger | [Interface local](http://127.0.0.1:8000/docs), após iniciar a API pelo README |
| Evidências | [Índice técnico](README.md) |

Após a publicação, foram verificados sem autenticação o acesso ao Git, à coleção, ao OpenAPI, aos seis diagramas e à documentação. A coleção e a especificação foram conferidas como JSON. Na execução local, o readiness respondeu com HTTP 200, o Swagger abriu no navegador e o OpenAPI servido correspondeu ao versionado.

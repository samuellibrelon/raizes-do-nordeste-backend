# Revisão técnica

Registro da revisão de 28/12/2026. O [ensaio em clone novo](reproducao.md#ensaio-em-clone-novo) validou as migrations, o seed e o fluxo de pedido, pagamento e entrega em PostgreSQL nativo. A [coleção](../postman/raizes-do-nordeste.postman_collection.json) executou 74 requisições e 151 verificações sem falhas. Os resultados por cenário estão nas [evidências](evidencias-finais.md).

## Revisão técnica e prioridades

| Severidade / prioridade | Situação encontrada | Tratamento | Verificação |
| --- | --- | --- | --- |
| Média / alta | Respostas autenticadas com identificadores e dados de operação só tinham proteção explícita contra cache no login. | `Cache-Control: no-store` nas respostas da API versionada, inclusive falhas. | Regressão de login, perfil e autenticação; confirmação HTTP. |
| Média / alta | Texto com caractere nulo podia passar na validação e provocar erro na interface PostgreSQL. | Validação de entrada em nome, região e filtro de ação de auditoria, com envelope 422. | Regressão HTTP exercita escrita e filtros. |
| Baixa / média | Ajuste de entrada podia exceder o limite inteiro do saldo físico em banco. | Validar sob a trava existente e responder 409. | Regressão confirma saldo e movimentos inalterados no limite. |
| Baixa / média | Primeiro ensaio da coleção com a asserção reforçada de login revelou erro de sintaxe no teste, impedindo que os tokens fossem encadeados. | Corrigida a expressão no gerador e regenerado o JSON. | Reexecução integral da coleção em novo banco de demonstração. |
| Baixa / média | As instruções de criação do banco e dos testes de integração estavam incompletas. | Documentar o provisionamento nativo e a variável dos testes de integração. | Clone limpo, PostgreSQL 17.12, migrations e seed. |
| Baixa / média | A checagem do banco pelo Compose usava socket, que pode responder durante a inicialização interna da imagem. | Usar o endpoint TCP no healthcheck. | Validação estática concluída; comportamento em contêiner aguarda daemon. |
| Baixa / posterior | Starlette emite aviso de depreciação no adaptador de testes baseado em httpx. | Mantida a combinação de dependências usada na regressão. | Pytest e `pip check` passaram. |
| Alta / alta na ferramenta de teste | A auditoria npm do Newman indicou dependências transitivas com alertas, inclusive um crítico, nas versões 6.2.1 e 6.2.3. | O README usa o Postman CLI oficial. O Newman anterior permanece registrado como evidência histórica da rodada de teste. | A mesma coleção passou no Postman CLI 1.104.0, com 74 requisições e 151 verificações. |
| Média / alta para novas instalações | O Python 3.13.1 instalado antecede correções de segurança da série. | A orientação de instalação aponta para a série 3.13 atualizada. A máquina de desenvolvimento foi preservada e o 3.13.18 foi provisionado em pasta isolada. | A suíte completa e a coleção passaram no ambiente isolado atualizado. [Notas do Python 3.13.18](https://www.python.org/downloads/release/python-31318/). |

Ao revisar transações, foram conferidas a ordem das travas de estoque, a restrição de tentativa aberta, a finalização de pagamento com movimento e auditoria, a chave idempotente por operação e o ledger serializado por titular. O domínio mantém regras independentes do framework, enquanto a camada de aplicação usa tipos do ORM em alguns casos. A dependência está documentada no diagrama e foi mantida para evitar uma migração estrutural sem benefício para o fluxo. Testes concorrentes e `alembic check` verificam o esquema e os invariantes exercitados.

`pip-audit` consultou a base de avisos do PyPI para as versões de `constraints.txt` e retornou zero avisos conhecidos na execução. `pip check` aprovou a instalação. `.env.example`, seeds e contas de demonstração usam valores sintéticos. A auditoria de dependências cobriu os pacotes Python e o grafo npm do Newman.

<a id="checklist-para-envio"></a>

## Verificações de publicação

- Acesso público ao repositório, ao OpenAPI, à coleção e aos diagramas verificado sem autenticação.
- Especificação OpenAPI servida pela API local conferida com o arquivo versionado.
- Configuração do Compose validada estaticamente. A execução em contêiner aguarda um daemon Docker.

import os
from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from raizes.config import Settings
from raizes.infrastructure.database import build_engine


@pytest.fixture(scope="module")
def database():
    url = os.environ.get("RAIZES_TEST_DATABASE_URL")
    if not url:
        pytest.skip(
            "Configure RAIZES_TEST_DATABASE_URL para executar os testes PostgreSQL."
        )
    schema = f"raizes_test_{uuid4().hex}"
    settings = Settings(
        _env_file=None,
        database_url=url,
        jwt_secret="segredo-sintetico-local-isolado-da-suite-de-integracao",
    )
    admin_engine = build_engine(settings.database_url)
    with admin_engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    isolated_url = make_url(url).update_query_dict(
        {"options": f"-csearch_path={schema}"}
    )
    engine = build_engine(SecretStr(isolated_url.render_as_string(hide_password=False)))
    try:
        yield engine, settings, schema
    finally:
        engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin_engine.dispose()

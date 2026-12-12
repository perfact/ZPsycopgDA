"""Run the tests against a temporary PostgreSQL server.

pytest-postgresql starts a server (the binaries have to be installed, it finds
pg_ctl through pg_config or the PATH, or use --postgresql-exec) and creates a
fresh database for every test. The tests read the connection string from
testconfig.dsn, so it is set here.
"""
import pytest

import testconfig


@pytest.fixture(autouse=True)
def database(postgresql):
    previous = testconfig.dsn
    testconfig.dsn = postgresql.info.dsn
    yield postgresql
    testconfig.dsn = previous

import os
import tempfile

import pytest

_tmp = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
_tmp.close()
os.environ['DATABASE_URL'] = f'sqlite:///{_tmp.name}'
os.environ['SEED_DEMO'] = 'false'
os.environ['REDIS_URL'] = 'redis://localhost:6399/0'

from fastapi.testclient import TestClient  # noqa: E402

from migrations.bootstrap import bootstrap  # noqa: E402
from src.config.database import Session  # noqa: E402
from src.constants.workflow import Role  # noqa: E402
from src.main import app  # noqa: E402
from src.models.account import Account  # noqa: E402
from src.utils.security import hash_password, token_for  # noqa: E402

bootstrap()


@pytest.fixture(scope='session')
def client():
    with TestClient(app) as test_client:
        yield test_client


def _ensure_accounts():
    with Session.begin() as session:
        ids = {}
        for role in Role:
            email = f'{role.value}@rig.test'
            account = session.query(Account).filter_by(email=email).first()
            if account is None:
                account = Account(email=email, role=role, password_hash=hash_password('pw123456'))
                session.add(account)
                session.flush()
            ids[role.value] = account.id
    return ids


@pytest.fixture
def tokens():
    ids = _ensure_accounts()
    return {role: token_for(account_id) for role, account_id in ids.items()}


@pytest.fixture
def auth_headers(tokens):
    return {role: {'Authorization': f'Bearer {token}'} for role, token in tokens.items()}

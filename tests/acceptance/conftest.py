import pytest


@pytest.fixture(autouse=True)
def skip_db_access():
    """
    Acceptance tests are black-box and should not access the DB directly.
    """
    pass

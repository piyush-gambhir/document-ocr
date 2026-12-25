"""Status polls must never read the stored upload, whatever state the job is in."""
from contextlib import contextmanager
import sqlite3

from cryptography.fernet import Fernet
import pytest

from core.jobs import JobStore


@pytest.fixture
def store(tmp_path):
    return JobStore(tmp_path, Fernet.generate_key().decode())


def poll(store, identifier):
    """Run get() and return its result with the jobs columns SQLite had to read."""
    columns = set()
    connection = store.connection

    def authorize(action, table, column, *_):
        if action == sqlite3.SQLITE_READ and table == 'jobs':
            columns.add(column)
        return sqlite3.SQLITE_OK

    @contextmanager
    def recorded():
        with connection() as db:
            db.set_authorizer(authorize)
            yield db

    store.connection = recorded
    try:
        result = store.get(identifier)
    finally:
        store.connection = connection
    assert 'id' in columns
    assert 'payload' not in columns
    return result


def expected(job, status, attempts, **extra):
    return {'id': job['id'], 'status': status, 'createdAt': job['createdAt'],
            'expiresAt': job['expiresAt'], 'attempts': attempts, 'error': None, **extra}


def test_poll_of_queued_and_running_job(store):
    job = store.enqueue([b'image'], {})
    assert poll(store, job['id']) == expected(job, 'queued', 0)
    assert store.claim()
    assert poll(store, job['id']) == expected(job, 'running', 1)


def test_poll_of_succeeded_job_returns_decrypted_result(store):
    job = store.enqueue([b'image'], {})
    assert store.run_once(lambda *_a, **_k: {'pages': [1]})
    assert poll(store, job['id']) == expected(job, 'succeeded', 1, result={'pages': [1]})


def test_poll_of_failed_job_returns_error(store):
    def fail(*_args, **_kwargs):
        raise RuntimeError

    job = store.enqueue([b'image'], {})
    assert store.run_once(fail)
    assert poll(store, job['id']) == expected(job, 'failed', 1, error='JOB_PROCESSING_FAILED')


def test_poll_of_expired_job_returns_none(store):
    job = store.enqueue([b'image'], {})
    with store.connection() as db:
        db.execute('UPDATE jobs SET expires=0')
    assert poll(store, job['id']) is None

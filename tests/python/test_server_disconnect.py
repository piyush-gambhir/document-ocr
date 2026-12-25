"""A queued request whose client has left must not be scanned."""

import asyncio

import pytest

from deploy.docker import server
from core.pipeline import DocumentScanResult

BOUNDARY = 'boundary'
ENDPOINTS = [
    ('/scan', 'scan', 'image', DocumentScanResult('success', 'passport', 'passport_biodata', 0.9)),
    ('/scan/batch', 'scan_batch', 'images', {'results': []}),
    ('/scan/document', 'scan_document', 'images', {'results': []}),
    ('/preview', 'render_preview', 'image', b'png'),
    ('/redact', 'redact', 'image', b'png'),
]


class Client:
    """One ASGI request through the whole app, middleware included, that can hang up."""

    def __init__(self, path, field):
        body = (
            f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="{field}"; filename="a.png"\r\n'
            f'Content-Type: image/png\r\n\r\nsynthetic\r\n'
            f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="boxes"\r\n\r\n[]\r\n--{BOUNDARY}--\r\n'
        ).encode()
        self.messages = [{'type': 'http.request', 'body': body, 'more_body': False}]
        self.status = None
        self.gone = asyncio.Event()
        scope = {
            'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'method': 'POST',
            'scheme': 'http', 'path': path, 'raw_path': path.encode(), 'root_path': '', 'query_string': b'',
            'headers': [(b'content-type', f'multipart/form-data; boundary={BOUNDARY}'.encode())],
            'client': ('test', 1), 'server': ('test', 80),
        }
        self.task = asyncio.create_task(server.app(scope, self.receive, self.send))

    async def receive(self):
        if self.messages:
            return self.messages.pop()
        await self.gone.wait()
        return {'type': 'http.disconnect'}

    async def send(self, message):
        if message['type'] == 'http.response.start':
            self.status = message['status']


@pytest.fixture
def slot(monkeypatch):
    semaphore = asyncio.Semaphore(1)
    monkeypatch.setattr(server, '_ocr_semaphore', semaphore)
    monkeypatch.setattr(server, 'API_TOKEN', None)
    return semaphore


async def until(condition):
    async with asyncio.timeout(5):
        while not condition():
            await asyncio.sleep(0.001)


def queued(slot, count):
    return lambda: len(slot._waiters or ()) == count


@pytest.mark.parametrize('path,name,field,result', ENDPOINTS)
async def test_only_live_queued_clients_are_processed(slot, monkeypatch, path, name, field, result):
    calls = []
    monkeypatch.setattr(server, name, lambda *args, **kwargs: calls.append(name) or result)
    await slot.acquire()
    clients = []
    for index in range(4):
        clients.append(Client(path, field))
        await until(queued(slot, index + 1))
    for dead in clients[:3]:
        dead.gone.set()
    await asyncio.sleep(0.01)
    slot.release()
    await asyncio.wait_for(asyncio.gather(*(client.task for client in clients)), 5)
    assert calls == [name]
    assert [client.status for client in clients] == [499, 499, 499, 200]
    assert slot._value == 1


async def test_a_failing_receive_channel_does_not_skip_the_scan(slot):
    class Request:
        async def receive(self):
            raise RuntimeError('unexpected message')

    await slot.acquire()
    task = asyncio.create_task(server._execute(lambda: 'scanned', request=Request()))
    await until(queued(slot, 1))
    slot.release()
    assert await asyncio.wait_for(task, 5) == 'scanned'
    await until(lambda: slot._value == 1)


async def test_cancelling_a_queued_request_keeps_the_slot_count(slot):
    await slot.acquire()
    client = Client('/scan', 'image')
    await until(queued(slot, 1))
    client.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await client.task
    assert slot._value == 0
    slot.release()
    assert slot._value == 1


async def test_executor_failure_releases_the_slot_once(slot, monkeypatch):
    def refuse(*_args):
        raise RuntimeError('executor is shut down')

    monkeypatch.setattr(asyncio.get_running_loop(), 'run_in_executor', refuse)
    response = await server._execute(lambda: None)
    assert response.status_code == 500
    assert slot._value == 1


async def test_enqueued_job_survives_a_disconnect(slot, monkeypatch):
    stored = []

    class Store:
        def enqueue(self, data, options, **kwargs):
            stored.append(data)
            return {'id': 'job'}

    monkeypatch.setattr(server, 'configured_store', Store)
    client = Client('/jobs', 'images')
    client.gone.set()
    await asyncio.wait_for(client.task, 5)
    assert stored == [[b'synthetic']]

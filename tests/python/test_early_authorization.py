"""A request with a wrong token is refused before its upload is read."""

import pytest

import deploy.docker.server as server


BODY = (
    b'--b\r\nContent-Disposition: form-data; name="image"; filename="d.png"\r\n'
    b'Content-Type: image/png\r\n\r\nx\r\n--b--\r\n'
)
UPLOAD_PATHS = ['/scan', '/scan/batch', '/scan/document', '/preview', '/redact', '/jobs']


async def _request(path, *tokens, method='POST', extra=(), http_version='1.1'):
    """Call the ASGI app; return (status, headers, body, number of body reads)."""
    reads, sent = 0, []

    async def receive():
        nonlocal reads
        reads += 1
        return {'type': 'http.request', 'body': BODY, 'more_body': False}

    async def send(message):
        sent.append(message)

    headers = [(b'content-type', b'multipart/form-data; boundary=b')]
    headers += [(b'authorization', token) for token in tokens]
    headers += extra
    await server.app({
        'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': http_version, 'method': method,
        'scheme': 'http', 'path': path, 'raw_path': path.encode(), 'root_path': '',
        'query_string': b'', 'headers': headers, 'client': ('test', 1), 'server': ('test', 80),
    }, receive, send)
    body = b''.join(message.get('body', b'') for message in sent[1:])
    return sent[0]['status'], dict(sent[0]['headers']), body, reads


@pytest.fixture(autouse=True)
def token(monkeypatch):
    monkeypatch.setattr(server, 'API_TOKEN', 'good')


@pytest.mark.parametrize('path', UPLOAD_PATHS)
@pytest.mark.parametrize('tokens', [(), (b'Bearer bad',), (b'Bearer bad', b'Bearer good')])
async def test_wrong_token_is_refused_without_reading_the_upload(path, tokens):
    status, headers, body, reads = await _request(path, *tokens)
    assert reads == 0
    assert status == 401
    assert body == b'{"detail":"UNAUTHORIZED"}'
    assert headers == {
        b'www-authenticate': b'Bearer', b'content-length': b'25', b'content-type': b'application/json',
        b'cache-control': b'no-store', b'x-content-type-options': b'nosniff',
    }


@pytest.mark.parametrize('request_options', [
    {'extra': [(b'connection', b'close')]},
    {'extra': [(b'x-forwarded-for', b'203.0.113.1')]},
    {'http_version': '1.0'},
])
async def test_upload_is_dropped_unparsed_when_an_early_answer_could_be_lost(monkeypatch, request_options):
    def parse(*args, **kwargs):
        raise AssertionError('the upload must not be parsed or spooled')

    monkeypatch.setattr('starlette.requests.Request.form', parse)
    status, _, body, reads = await _request('/scan', b'Bearer bad', **request_options)
    assert (status, body) == (401, b'{"detail":"UNAUTHORIZED"}')
    assert reads == 1


def test_every_route_taking_a_body_checks_the_token_early():
    uploads = {route.path for route in server.app.routes if getattr(route, 'body_field', None)}
    assert uploads == set(UPLOAD_PATHS)


async def test_endpoint_check_remains_the_authority(monkeypatch):
    calls = []

    def refuse_second_call(authorization):
        calls.append(authorization)
        if len(calls) == 2:
            raise server.HTTPException(status_code=401, detail='UNAUTHORIZED')

    monkeypatch.setattr(server, '_authorize', refuse_second_call)
    status, _, _, reads = await _request('/scan', b'Bearer good')
    assert (status, calls) == (401, ['Bearer good', 'Bearer good'])
    assert reads > 0


@pytest.mark.parametrize('path', ['/health', '/review', '/docs', '/openapi.json'])
async def test_open_routes_stay_open(path):
    assert (await _request(path, method='GET'))[0] == 200


async def test_upload_is_read_when_no_token_is_configured(monkeypatch):
    monkeypatch.setattr(server, 'API_TOKEN', None)
    monkeypatch.setattr(server, 'render_preview', lambda data: data)
    status, _, body, reads = await _request('/preview')
    assert (status, body) == (200, b'x')
    assert reads > 0

"""Tests for the AWS Lambda handler (deploy/lambda/handler.py).

`deploy/lambda` cannot be imported as a dotted module because `lambda` is a
Python keyword, so the handler module is loaded from its file path. The OCR
pipeline (`scan`) is stubbed — these tests cover request parsing, base64
decoding, response wrapping, and error mapping, not real OCR.
"""

import base64
import importlib.util
import json
from pathlib import Path

import pytest

from core.ocr_engine import OCRModelInitError
from core.preprocessor import ImageQualityError

_HANDLER_PATH = Path(__file__).resolve().parents[2] / "deploy" / "lambda" / "handler.py"


@pytest.fixture
def mod():
    spec = importlib.util.spec_from_file_location("lambda_handler_under_test", _HANDLER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeResult:
    def __init__(self, payload):
        self._payload = payload

    def to_dict(self):
        return self._payload


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


class TestSuccess:
    def test_direct_invoke_returns_raw_result(self, mod, monkeypatch):
        payload = {"status": "success", "documentType": "passport", "pageType": "passport_biodata"}
        monkeypatch.setattr(mod, "scan", lambda data: _FakeResult(payload))

        result = mod.handler({"image_base64": _b64(b"fake-image-bytes")})

        assert result == payload
        assert "statusCode" not in result

    def test_failure_result_is_still_returned_raw(self, mod, monkeypatch):
        payload = {"status": "failure", "documentType": "passport", "errors": ["LOW_CONFIDENCE_EXTRACTION"]}
        monkeypatch.setattr(mod, "scan", lambda data: _FakeResult(payload))

        result = mod.handler({"image_base64": _b64(b"img")})

        assert result["status"] == "failure"

    def test_passes_decoded_bytes_to_scan(self, mod, monkeypatch):
        captured = {}

        def fake_scan(data):
            captured["data"] = data
            return _FakeResult({"status": "success"})

        monkeypatch.setattr(mod, "scan", fake_scan)
        mod.handler({"image_base64": _b64(b"\x89PNG\r\n")})

        assert captured["data"] == b"\x89PNG\r\n"

    def test_api_gateway_event_shape(self, mod, monkeypatch):
        monkeypatch.setattr(mod, "scan", lambda data: _FakeResult({"status": "success"}))
        event = {"body": json.dumps({"image_base64": _b64(b"img")})}

        result = mod.handler(event)

        assert result["statusCode"] == 200
        assert json.loads(result["body"])["status"] == "success"


class TestInputErrors:
    def test_missing_image_returns_400(self, mod):
        resp = mod.handler({})
        assert resp["statusCode"] == 400
        assert json.loads(resp["body"])["error"] == "MISSING_IMAGE"

    def test_invalid_base64_returns_400(self, mod):
        resp = mod.handler({"image_base64": "!!! not base64 !!!"})
        assert resp["statusCode"] == 400
        assert json.loads(resp["body"])["error"] == "INVALID_BASE64"

    def test_file_too_large_returns_400(self, mod, monkeypatch):

        monkeypatch.setattr(mod, "scan", lambda data: pytest.fail("scan should not run"))
        big = _b64(b"\x00" * (10 * 1024 * 1024 + 1))
        resp = mod.handler({"image_base64": big})
        assert resp["statusCode"] == 400
        assert json.loads(resp["body"])["error"] == "FILE_TOO_LARGE"


@pytest.mark.parametrize("error, status, code", [
    (OCRModelInitError("MODEL_INIT_FAILED: disk full"), 503, "MODEL_INIT_FAILED"),
    (ImageQualityError("IMAGE_TOO_BLURRY"), 400, "IMAGE_TOO_BLURRY"),
    (ValueError("kaboom"), 500, "INTERNAL_ERROR"),
])
def test_pipeline_errors(mod, monkeypatch, error, status, code):
    def boom(data):
        raise error

    monkeypatch.setattr(mod, "scan", boom)
    resp = mod.handler({"image_base64": _b64(b"img")})
    assert resp["statusCode"] == status
    assert json.loads(resp["body"])["error"] == code


def test_s3_reference_is_allowlisted_and_stream_is_bounded_closed(mod,monkeypatch):
    import io
    import sys
    from types import SimpleNamespace
    calls=[]
    stream=io.BytesIO(b'object-image')
    def get_object(**kwargs):
        calls.append(kwargs)
        return {'ContentLength':12,'Body':stream}
    monkeypatch.setitem(sys.modules,'boto3',SimpleNamespace(client=lambda service:SimpleNamespace(get_object=get_object)))
    monkeypatch.setenv('DOCUMENT_OCR_S3_BUCKET','documents-test')
    monkeypatch.setenv('DOCUMENT_OCR_S3_PREFIX','incoming/')
    monkeypatch.setattr(mod,'scan',lambda data,**options:_FakeResult({'status':'success','bytes':len(data),'options':options}))
    denied=mod.handler({'s3':{'bucket':'other-bucket','key':'incoming/id.png'}})
    assert denied['statusCode']==400
    assert calls==[]
    output=mod.handler({'s3':{'bucket':'documents-test','key':'incoming/id.png','version_id':'v1'},'country':'US','include_evidence':True})
    assert output['status']=='success'
    assert output['options']=={'country':'US','include_evidence':True}
    assert calls==[{'Bucket':'documents-test','Key':'incoming/id.png','VersionId':'v1'}]
    assert stream.closed


def test_gateway_base64_encoded_json_and_failure_status(mod,monkeypatch):
    monkeypatch.setattr(mod,'scan',lambda data:_FakeResult({'status':'failure','errors':['LOW_CONFIDENCE_EXTRACTION']}))
    event={'body':_b64(json.dumps({'image_base64':_b64(b'image')}).encode()),'isBase64Encoded':True}
    response=mod.handler(event)
    assert response['statusCode']==422
    assert json.loads(response['body'])['status']=='failure'


def test_ambiguous_image_source_does_not_fetch_s3(mod,monkeypatch):
    monkeypatch.setattr(mod,'_read_s3',lambda _:pytest.fail('must reject before fetching'))
    response=mod.handler({'image_base64':_b64(b'image'),'s3':{'bucket':'b','key':'k'}})
    assert json.loads(response['body'])['error']=='AMBIGUOUS_IMAGE_SOURCE'

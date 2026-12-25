"""Image-build bytecode step: complete, safe when sources change, and never fatal."""
import importlib.util
import os
from pathlib import Path
import sys

import pytest

from core import model_setup


@pytest.fixture
def trees(tmp_path, monkeypatch):
    stdlib, core = tmp_path / 'stdlib', tmp_path / 'test' / 'core'
    for name in ('json/decoder.py', 'test/test_json.py', 'site-packages/dep.py', 'broken.py'):
        (stdlib / name).parent.mkdir(parents=True, exist_ok=True)
        (stdlib / name).write_text('VALUE = 1\n')
    (stdlib / 'broken.py').write_text('def (\n')
    core.mkdir(parents=True)
    (core / 'model_setup.py').write_text('VALUE = 1\n')
    monkeypatch.setattr(model_setup.sysconfig, 'get_path', lambda name: str(stdlib))
    monkeypatch.setattr(model_setup, '__file__', str(core / 'model_setup.py'))
    monkeypatch.setattr(sys, 'pycache_prefix', None)
    # The images set PYTHONDONTWRITEBYTECODE; the step must still write.
    monkeypatch.setattr(sys, 'dont_write_bytecode', True)
    return stdlib, core


def bytecode(source):
    return Path(importlib.util.cache_from_source(str(source)))


def test_compiles_stdlib_and_core_quietly_without_tests_or_dependencies(trees, capfd):
    stdlib, core = trees
    model_setup.precompile_bytecode()
    written = {path.name.split('.')[0] for path in stdlib.parent.rglob('*.pyc')}
    assert written == {'decoder', 'model_setup'}
    assert capfd.readouterr() == ('', '')


def test_bytecode_records_source_time_and_is_refreshed_after_an_edit(trees):
    source = trees[1] / 'model_setup.py'
    model_setup.precompile_bytecode()
    first = bytecode(source).read_bytes()
    assert first[4:8] == bytes(4)  # timestamp mode, which Python checks on import
    assert int.from_bytes(first[8:12], 'little') == int(source.stat().st_mtime)
    source.write_text('VALUE = 22\n')
    os.utime(source, (1, 1))
    model_setup.precompile_bytecode()
    assert int.from_bytes(bytecode(source).read_bytes()[8:12], 'little') == 1


def test_failure_in_one_tree_does_not_stop_the_build(trees, monkeypatch):
    compile_dir, seen = model_setup.compileall.compile_dir, []

    def fail_first(directory, **options):
        seen.append(directory)
        if len(seen) == 1:
            raise RuntimeError('disk trouble')
        return compile_dir(directory, **options)

    monkeypatch.setattr(model_setup.compileall, 'compile_dir', fail_first)
    model_setup.precompile_bytecode()
    assert len(seen) == 2 and bytecode(trees[1] / 'model_setup.py').exists()


def test_unwritable_directories_are_not_compiled(trees, monkeypatch):
    monkeypatch.setattr(model_setup.os, 'access', lambda path, mode: False)
    monkeypatch.setattr(model_setup.compileall, 'compile_dir', lambda *a, **k: pytest.fail('compiled'))
    model_setup.precompile_bytecode()


def test_runtime_warm_up_does_not_compile(monkeypatch):
    loaded = []
    monkeypatch.setattr(model_setup, '_get_ocr', lambda language, band=False: loaded.append(language))
    monkeypatch.setattr(model_setup, 'precompile_bytecode', lambda: pytest.fail('compiled'))
    model_setup.warm_up()
    assert loaded

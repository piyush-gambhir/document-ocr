"""CPU quota detection and the OCR thread count derived from it."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from core import ocr_engine
from core.ocr_engine import _physical_cores, cpu_quota, quota_threads

THREADS_KEY = 'EngineConfig.onnxruntime.intra_op_num_threads'


def _write(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


@pytest.mark.parametrize('listed, files, expected', [
    # v2 inside a container: the group is the mount root.
    ('0::/\n', {'cpu.max': '200000 100000\n'}, 2.0),
    ('0::/\n', {'cpu.max': '50000 100000\n'}, 0.5),
    ('0::/\n', {'cpu.max': 'max 100000\n'}, None),
    # v2 on a host: the tightest of the group and its ancestors.
    ('0::/a/b\n', {'a/b/cpu.max': 'max 100000\n', 'a/cpu.max': '150000 100000\n'}, 1.5),
    ('0::/a/b\n', {'a/b/cpu.max': '400000 100000\n', 'a/cpu.max': '100000 100000\n'}, 1.0),
    ('0::/a\n', {'a/cpu.max': 'max 100000\n', 'other/cpu.max': '100000 100000\n'}, None),
    ('0::/../other\n', {'cpu.max': '300000 100000\n'}, 3.0),
    # v1, by either mount name; Docker lists a host path missing from its mount.
    ('4:cpu,cpuacct:/docker/x\n1:name=systemd:/docker/x\n',
     {'cpu,cpuacct/cpu.cfs_quota_us': '250000\n', 'cpu,cpuacct/cpu.cfs_period_us': '100000\n'}, 2.5),
    ('4:cpu:/a\n0::/\n', {'cpu/a/cpu.cfs_quota_us': '100000\n', 'cpu/a/cpu.cfs_period_us': '50000\n'}, 2.0),
    ('4:cpu:/\n', {'cpu/cpu.cfs_quota_us': '-1\n', 'cpu/cpu.cfs_period_us': '100000\n'}, None),
    ('4:cpuset:/\n', {'cpu/cpu.cfs_quota_us': '100000\n', 'cpu/cpu.cfs_period_us': '100000\n'}, None),
    # Missing or malformed files mean no quota.
    ('0::/\n', {}, None),
    ('', {'cpu.max': '100000 100000\n'}, None),
    ('garbage\n', {'cpu.max': '100000 100000\n'}, None),
    *(('0::/\n', {'cpu.max': text}, None) for text in
      ('', '100000\n', 'fast 100000\n', '100000 0\n', '0 100000\n', '1 2 3\n', '\u00b2 100000\n')),
])
def test_cpu_quota(tmp_path, listed, files, expected):
    root = tmp_path / 'cgroup'
    root.mkdir()
    _write(root, files)
    (tmp_path / 'self').write_text(listed)
    assert cpu_quota(tmp_path / 'self', root) == expected


def test_cpu_quota_relative_to_mount_root(tmp_path):
    root = tmp_path / 'cgroup'
    _write(root, {'cpu/worker/cpu.cfs_quota_us': '100000', 'cpu/worker/cpu.cfs_period_us': '100000'})
    (tmp_path / 'cgroup.list').write_text('4:cpu:/docker/x/worker\n')
    (tmp_path / 'mountinfo').write_text(f'12 5 0:4 /docker/x {root}/cpu rw - cgroup cgroup rw,cpu\n')
    assert cpu_quota(tmp_path / 'cgroup.list', root) == 1.0


def test_no_cgroup_files_means_no_quota(tmp_path):
    """macOS and Windows have neither path; an unreadable one behaves the same."""
    assert cpu_quota(tmp_path / 'missing', tmp_path / 'missing') is None
    (tmp_path / 'self').write_text('0::/\n')
    (tmp_path / 'cpu.max').mkdir()
    assert cpu_quota(tmp_path / 'self', tmp_path) is None


def test_physical_cores_counts_sibling_groups(tmp_path):
    _write(tmp_path, {f'cpu{n}/topology/thread_siblings_list': f'{n % 4},{n % 4 + 4}\n' for n in range(8)})
    assert _physical_cores(tmp_path) == 4
    assert _physical_cores(tmp_path / 'missing') == 0


@pytest.mark.parametrize('quota, visible, cores, expected', [
    (None, 8, 4, None),
    (2.0, 8, 4, 2), (1.5, 8, 4, 1), (1.0, 8, 4, 1), (0.5, 8, 4, 1),
    (2.0, 1, 4, 1),     # pinned to one CPU
    (4.0, 8, 4, None),  # not below ONNX Runtime's own default
    (16.0, 8, 4, None),
    (16.0, 2, 8, None),
    (2.0, 8, 0, None),  # default unknown, so never risk raising it
])
def test_quota_threads(monkeypatch, quota, visible, cores, expected):
    monkeypatch.setattr(ocr_engine, 'cpu_quota', lambda: quota)
    monkeypatch.setattr(ocr_engine, '_physical_cores', lambda: cores)
    monkeypatch.setattr(ocr_engine.os, 'process_cpu_count', lambda: visible)
    assert quota_threads() == expected


@pytest.mark.parametrize('threads', [None, 2])
def test_reader_gets_thread_count_only_with_a_quota(monkeypatch, threads):
    built = []
    monkeypatch.setattr(ocr_engine, '_ocr_instances', {})
    monkeypatch.setattr(ocr_engine, 'quota_threads', lambda: threads)
    monkeypatch.setattr('rapidocr.RapidOCR', lambda params: built.append(params) or object())
    ocr_engine._get_ocr('en')
    ocr_engine._get_ocr('en', band=True)
    assert len(built) == 2
    for params in built:
        assert params.get(THREADS_KEY) == threads
        assert (THREADS_KEY in params) is (threads is not None)


def test_model_setup_needs_only_the_reader_modules(tmp_path):
    """Image builds may copy just these files to cache the model download layer."""
    names = ['__init__.py', 'kyc_ocr.py', 'model_setup.py', 'ocr_engine.py']
    (tmp_path / 'core').mkdir()
    for name in names:
        shutil.copy(Path(ocr_engine.__file__).with_name(name), tmp_path / 'core' / name)
    env = {key: value for key, value in os.environ.items() if key != 'PYTHONSAFEPATH'}
    result = subprocess.run([sys.executable, '-c', 'import core.model_setup as m; print(m.__file__)'],
                            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip()).resolve() == (tmp_path / 'core' / 'model_setup.py').resolve()

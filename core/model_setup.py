"""Fetch configured models at image build time or warm them before serving."""
import compileall
import os
from pathlib import Path
import py_compile
import re
import sys
import sysconfig

from .kyc_ocr import configured_kyc_languages
from .ocr_engine import _get_ocr

# Never imported by the service, or (site-packages) already compiled by pip.
_SKIP_STDLIB = re.compile(r'[/\\](?:tests?|idle_test|idlelib|turtledemo|ensurepip|site-packages|dist-packages)[/\\]')


def warm_up() -> None:
    for language in dict.fromkeys(("en", *configured_kyc_languages())):
        _get_ocr(language)
    _get_ocr("en", band=True)


def precompile_bytecode() -> None:
    """Store bytecode for the standard library and core/ so cold starts skip compiling.

    python:3.14-slim ships no standard library .pyc files, and the images set
    PYTHONDONTWRITEBYTECODE, so each new container would compile them again.
    Best effort: only missing or outdated files are written, and nothing here
    may fail an image build.
    """
    for directory, skip in ((sysconfig.get_path('stdlib'), _SKIP_STDLIB), (Path(__file__).parent, None)):
        try:
            if sys.pycache_prefix is None and not os.access(directory, os.W_OK):
                continue
            # Timestamp mode, so Python ignores the bytecode if its source changes.
            compileall.compile_dir(directory, quiet=2, rx=skip,
                                   invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
        except Exception as error:
            print(f'Skipped bytecode for {directory}: {type(error).__name__}', file=sys.stderr)


if __name__ == "__main__":
    warm_up()
    precompile_bytecode()

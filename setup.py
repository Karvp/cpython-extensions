"""Setuptools bridge for the optional CPython 3.13 live-switch accelerator.

The extension intentionally suppresses compiler debug-path metadata on POSIX.
The tagged Linux release gate builds the repaired manylinux wheel twice from the
exact canonical sdist and requires byte-identical wheel output. CPython's default
Unix compiler flags include ``-g``, which can record source/build paths in DWARF
even when ``SOURCE_DATE_EPOCH`` is fixed, so release extension builds suppress it.
"""
from __future__ import annotations

import os

from setuptools import Extension, setup


extra_compile_args = [] if os.name == "nt" else ["-g0"]

setup(
    ext_modules=[
        Extension(
            "python_extensions._livegate",
            sources=["src/python_extensions/_livegate.c"],
            optional=True,
            extra_compile_args=extra_compile_args,
        )
    ]
)

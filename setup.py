"""Сборка Cython-расширения app.geo_fast."""

from setuptools import Extension, setup
from Cython.Build import cythonize
import numpy as np

extensions = [
    Extension(
        name="app.geo_fast",
        sources=["app/geo_fast.pyx"],
        include_dirs=[np.get_include()],
    )
]

setup(
    name="geodata_ml_fast",
    ext_modules=cythonize(extensions, compiler_directives={"language_level": "3"}),
)

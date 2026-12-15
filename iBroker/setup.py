#!/usr/bin/env python
import os
from codecs import open  # pylint: disable=unused-import
import codecs
import os.path

from setuptools import find_packages, setup


def read(rel_path):
    here = os.path.abspath(os.path.dirname(__file__))
    with codecs.open(os.path.join(here, rel_path), 'r') as fp:
        return fp.read()


def get_version(rel_path):
    for line in read(rel_path).splitlines():
        if line.startswith('__version__'):
            delim = '"' if '"' in line else "'"
            return line.split(delim)[1]
    else:
        raise RuntimeError("Unable to find version string.")


version = get_version("iBroker/__init__.py")
print('version:%s' % version)

setup(
    name='iBroker',
    version=version,
    description='iBroker server platform',
    long_description='readme',
    author='',
    url='',
    packages=find_packages(),
    python_requires='>=3.10,<3.12',
    install_requires=[
        "eventlet>=0.41.2",
        "kombu>=4.2.0,<5",
        "mock>=1.2",
        "path.py>=6.2",
        "pyyaml>=6.0.3",
        "requests>=2.34.2",
        "six>=1.9.0",
        "werkzeug>=3.1.9",
        "wrapt>=1.0.0",
        "logzero>=1.5.0",
        "DBUtils==1.3"
    ],
    extras_require={
    },
    entry_points={
        'console_scripts': [
            'iBroker-service=iBroker.run_service:main'
        ]
    },
    zip_safe=True,
    classifiers=[
        "Programming Language :: Python",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11"
    ]
)

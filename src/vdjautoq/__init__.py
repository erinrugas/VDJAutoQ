from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import tomllib

try:
    __version__ = version('vdjautoq')
except PackageNotFoundError:
    with (Path(__file__).resolve().parents[2]/'pyproject.toml').open('rb') as stream:
        __version__ = tomllib.load(stream)['project']['version']

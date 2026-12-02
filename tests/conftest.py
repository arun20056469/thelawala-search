from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from thelawala_search.catalog import build_vocabulary
from thelawala_search.config import load_config
from thelawala_search.data_loader import load_catalog
from thelawala_search.engine import SearchEngine
from thelawala_search.query_parser import QueryParser
from thelawala_search.service import SearchService
from thelawala_search.synonym_manager import SynonymManager


@pytest.fixture(scope="session")
def project_root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def config():
    return load_config(project_root=ROOT)


@pytest.fixture(scope="session")
def catalog(config):
    return load_catalog(config["data_dir_path"], config)


@pytest.fixture(scope="session")
def synonyms(catalog, config):
    return SynonymManager(
        catalog.products,
        catalog.brands,
        catalog.categories,
        ROOT / "configs" / "synonyms.yaml",
        build_vocabulary(catalog.products),
    )


@pytest.fixture(scope="session")
def parser(synonyms):
    return QueryParser(synonyms)


@pytest.fixture(scope="session")
def engine(config):
    return SearchEngine.from_config(project_root=ROOT, semantic=False)


@pytest.fixture(scope="session")
def service(engine):
    return SearchService(engine)

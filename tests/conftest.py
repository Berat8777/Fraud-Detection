import importlib.util
import os
import sys
from pathlib import Path

import fakeredis
import pytest

BACKEND = Path(__file__).parent.parent / "backend"

for name in ("API_KEY", "MCP_TOKEN", "POSTGRES_PASSWORD", "RABBITMQ_PASSWORD", "REDIS_PASSWORD"):
    os.environ[name] = "test-only"

sys.path.insert(0, str(BACKEND / "worker"))


def load(service):
    """Üç serviste de dosyanın adı main.py olduğu için her biri ayrı bir adla yüklenir."""
    spec = importlib.util.spec_from_file_location(f"{service}_main", BACKEND / service / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def redis():
    return fakeredis.FakeRedis(decode_responses=True)

"""Shared fixtures. MCP teardown noise is not a test failure."""

import logging

import pytest
from fastapi.testclient import TestClient

from connectorforge.app import create_app
from connectorforge.store import Store

logging.getLogger("mcp").setLevel(logging.CRITICAL)


@pytest.fixture
def store():
    item = Store()
    yield item
    item.close()


@pytest.fixture
def client(store):
    return TestClient(create_app(store))


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}

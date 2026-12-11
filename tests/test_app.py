import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import app as shop_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test.db"

    monkeypatch.setattr(shop_app, "DATABASE", str(test_db))

    shop_app.init_db()

    shop_app.app.config["TESTING"] = True
    shop_app.app.config["SECRET_KEY"] = "test-secret"

    with shop_app.app.test_client() as client:
        yield client


def test_homepage(client):
    response = client.get("/")
    assert response.status_code == 200


def test_product_page(client):
    response = client.get("/product/1")
    assert response.status_code == 200


def test_register_page(client):
    response = client.get("/register")
    assert response.status_code == 200


def test_login_page(client):
    response = client.get("/login")
    assert response.status_code == 200


def test_cart_page(client):
    response = client.get("/cart")
    assert response.status_code == 200


def test_my_orders_requires_login(client):
    response = client.get("/my-orders")
    assert response.status_code in (302, 401)

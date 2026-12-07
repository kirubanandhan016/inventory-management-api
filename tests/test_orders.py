import os
from concurrent.futures import ThreadPoolExecutor

import pytest

def test_order_places_deducts_stock_and_cancellation_restores_it(client, auth_headers):
    product = client.post(
        "/products",
        json={"sku": "ORDER-1", "name": "Order item", "price": "3.50", "quantity": 8},
        headers=auth_headers,
    ).json()

    created = client.post(
        "/orders",
        json={"items": [{"product_id": product["id"], "quantity": 2}]},
        headers=auth_headers,
    )
    assert created.status_code == 201
    assert created.json()["total"] == "7.00"
    assert client.get(f"/products/{product['id']}").json()["quantity"] == 6

    order_id = created.json()["id"]
    cancelled = client.post(f"/orders/{order_id}/cancel", headers=auth_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert client.get(f"/products/{product['id']}").json()["quantity"] == 8
    assert client.post(f"/orders/{order_id}/cancel", headers=auth_headers).status_code == 409


def test_order_rejects_insufficient_stock_without_creating_order(client, auth_headers):
    product = client.post(
        "/products",
        json={"sku": "ORDER-2", "name": "Order item", "price": "3.50", "quantity": 1},
        headers=auth_headers,
    ).json()

    response = client.post(
        "/orders",
        json={"items": [{"product_id": product["id"], "quantity": 2}]},
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert client.get("/orders", headers=auth_headers).json() == []


def test_duplicate_order_lines_are_aggregated_before_stock_deduction(client, auth_headers):
    product = client.post(
        "/products",
        json={"sku": "ORDER-DUP", "name": "Duplicate line item", "price": "3.50", "quantity": 5},
        headers=auth_headers,
    ).json()

    response = client.post(
        "/orders",
        json={
            "items": [
                {"product_id": product["id"], "quantity": 1},
                {"product_id": product["id"], "quantity": 2},
            ]
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["total"] == "10.50"
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 3
    assert client.get(f"/products/{product['id']}").json()["quantity"] == 2



def test_multi_product_order_uses_stable_product_order(client, auth_headers):
    first = client.post(
        "/products",
        json={"sku": "ORDER-SORT-A", "name": "First item", "price": "2.00", "quantity": 5},
        headers=auth_headers,
    ).json()
    second = client.post(
        "/products",
        json={"sku": "ORDER-SORT-B", "name": "Second item", "price": "3.00", "quantity": 5},
        headers=auth_headers,
    ).json()

    response = client.post(
        "/orders",
        json={"items": [
            {"product_id": second["id"], "quantity": 1},
            {"product_id": first["id"], "quantity": 1},
        ]},
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert [item["product_id"] for item in response.json()["items"]] == sorted(
        [first["id"], second["id"]]
    )


def test_order_is_not_visible_to_a_different_account(client, auth_headers):
    product = client.post(
        "/products",
        json={"sku": "ORDER-PRIVATE", "name": "Private order item", "price": "5.00", "quantity": 4},
        headers=auth_headers,
    ).json()
    created = client.post(
        "/orders",
        json={"items": [{"product_id": product["id"], "quantity": 1}]},
        headers=auth_headers,
    )
    assert created.status_code == 201

    registration = client.post(
        "/auth/register",
        json={
            "email": "another-owner@example.com",
            "full_name": "Another Owner",
            "password": "another-strong-password",
        },
    )
    assert registration.status_code == 201
    login = client.post(
        "/auth/login",
        data={"username": "another-owner@example.com", "password": "another-strong-password"},
    )
    assert login.status_code == 200
    other_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    order_id = created.json()["id"]
    assert client.get(f"/orders/{order_id}", headers=other_headers).status_code == 404
    assert client.get("/orders", headers=other_headers).json() == []


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="Concurrent row-lock behavior is verified against PostgreSQL in CI.",
)
def test_concurrent_orders_cannot_oversell_last_unit(client, auth_headers):
    product = client.post(
        "/products",
        json={"sku": "ORDER-RACE", "name": "Last unit", "price": "8.00", "quantity": 1},
        headers=auth_headers,
    ).json()
    payload = {"items": [{"product_id": product["id"], "quantity": 1}]}

    def place_order():
        return client.post("/orders", json=payload, headers=auth_headers).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda _: place_order(), range(2)))

    assert sorted(statuses) == [201, 409]
    assert client.get(f"/products/{product['id']}").json()["quantity"] == 0


@pytest.mark.skipif(
    not os.getenv("TEST_DATABASE_URL"),
    reason="Concurrent row-lock behavior is verified against PostgreSQL in CI.",
)
def test_concurrent_cancellations_restore_stock_only_once(client, auth_headers):
    product = client.post(
        "/products",
        json={"sku": "ORDER-CANCEL-RACE", "name": "Cancel race", "price": "8.00", "quantity": 3},
        headers=auth_headers,
    ).json()
    created = client.post(
        "/orders",
        json={"items": [{"product_id": product["id"], "quantity": 2}]},
        headers=auth_headers,
    )
    assert created.status_code == 201
    order_id = created.json()["id"]

    def cancel_order():
        return client.post(f"/orders/{order_id}/cancel", headers=auth_headers).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(lambda _: cancel_order(), range(2)))

    assert sorted(statuses) == [200, 409]
    assert client.get(f"/products/{product['id']}").json()["quantity"] == 3

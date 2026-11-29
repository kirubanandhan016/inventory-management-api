def test_public_registration_cannot_assign_privileged_role(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "role-escalation@example.com",
            "full_name": "Role Escalation",
            "password": "strong-password",
            "role": "admin",
        },
    )

    assert response.status_code == 201
    assert response.json()["role"] == "customer"


def test_customer_cannot_manage_catalog_or_inventory(client, customer_headers):
    product = client.post(
        "/products",
        json={"sku": "CUSTOMER-1", "name": "Customer item", "price": "2.00", "quantity": 3},
        headers=customer_headers,
    )
    assert product.status_code == 403

    category = client.post(
        "/categories",
        json={"name": "Customer category"},
        headers=customer_headers,
    )
    assert category.status_code == 403

    adjustment = client.post(
        "/inventory/1/adjust",
        json={"change": 5, "reason": "restock"},
        headers=customer_headers,
    )
    assert adjustment.status_code == 403

    transactions = client.get("/inventory/transactions", headers=customer_headers)
    assert transactions.status_code == 403


def test_staff_can_manage_catalog_and_inventory(client, auth_headers):
    product = client.post(
        "/products",
        json={"sku": "STAFF-1", "name": "Staff item", "price": "4.00", "quantity": 3},
        headers=auth_headers,
    )
    assert product.status_code == 201

    category = client.post(
        "/categories",
        json={"name": "Staff category"},
        headers=auth_headers,
    )
    assert category.status_code == 201

    adjustment = client.post(
        f"/inventory/{product.json()['id']}/adjust",
        json={"change": 2, "reason": "restock"},
        headers=auth_headers,
    )
    assert adjustment.status_code == 200

    transactions = client.get("/inventory/transactions", headers=auth_headers)
    assert transactions.status_code == 200
    assert len(transactions.json()) == 1

    delete_product = client.delete(
        f"/products/{product.json()['id']}", headers=auth_headers
    )
    assert delete_product.status_code == 403


def test_admin_can_delete_catalog_entries(client, admin_headers):
    product = client.post(
        "/products",
        json={"sku": "ADMIN-1", "name": "Admin item", "price": "4.00", "quantity": 1},
        headers=admin_headers,
    )
    assert product.status_code == 201
    category = client.post(
        "/categories", json={"name": "Admin category"}, headers=admin_headers
    )
    assert category.status_code == 201

    assert client.delete(
        f"/products/{product.json()['id']}", headers=admin_headers
    ).status_code == 204
    assert client.delete(
        f"/categories/{category.json()['id']}", headers=admin_headers
    ).status_code == 204

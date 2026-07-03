from app.core.security import hash_password
from app.domains.roles.models import Role
from app.domains.users.models import User


async def test_login_and_me_flow(client, admin_user):
    resp = await client.post("/auth/login", json={"email": admin_user.email, "password": "AdminPass1!"})
    assert resp.status_code == 200
    access = resp.json()["access_token"]

    me_resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == admin_user.email


async def test_login_wrong_password_returns_401(client, admin_user):
    resp = await client.post("/auth/login", json={"email": admin_user.email, "password": "wrong"})
    assert resp.status_code == 401


async def test_no_token_is_rejected(client):
    resp = await client.get("/admin/departments")
    assert resp.status_code in (401, 403)


async def test_admin_endpoint_requires_admin_role(client, db_session, department):
    role = Role(name="employee")
    db_session.add(role)
    await db_session.commit()
    await db_session.refresh(role)

    user = User(
        email="plain@example.com",
        full_name="Plain",
        hashed_password=hash_password("Plain1!"),
        department_id=department.id,
        must_change_password=False,
        roles=[role],
    )
    db_session.add(user)
    await db_session.commit()

    login = await client.post("/auth/login", json={"email": "plain@example.com", "password": "Plain1!"})
    access = login.json()["access_token"]

    resp = await client.get("/admin/departments", headers={"Authorization": f"Bearer {access}"})
    assert resp.status_code == 403


async def test_must_change_password_gate_blocks_admin_routes_but_allows_me(client, db_session, department, admin_role):
    user = User(
        email="fresh@example.com",
        full_name="Fresh",
        hashed_password=hash_password("pass"),
        department_id=department.id,
        must_change_password=True,
        roles=[admin_role],
    )
    db_session.add(user)
    await db_session.commit()

    login = await client.post("/auth/login", json={"email": "fresh@example.com", "password": "pass"})
    access = login.json()["access_token"]

    admin_resp = await client.get("/admin/departments", headers={"Authorization": f"Bearer {access}"})
    assert admin_resp.status_code == 403

    me_resp = await client.get("/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me_resp.status_code == 200


async def test_change_password_then_admin_route_succeeds(client, db_session, department, admin_role):
    user = User(
        email="fresh2@example.com",
        full_name="Fresh2",
        hashed_password=hash_password("pass"),
        department_id=department.id,
        must_change_password=True,
        roles=[admin_role],
    )
    db_session.add(user)
    await db_session.commit()

    login = await client.post("/auth/login", json={"email": "fresh2@example.com", "password": "pass"})
    access = login.json()["access_token"]

    change = await client.post(
        "/auth/change-password",
        json={"current_password": "pass", "new_password": "NewPass1!"},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert change.status_code == 204

    relogin = await client.post("/auth/login", json={"email": "fresh2@example.com", "password": "NewPass1!"})
    new_access = relogin.json()["access_token"]

    resp = await client.get("/admin/departments", headers={"Authorization": f"Bearer {new_access}"})
    assert resp.status_code == 200


async def test_admin_can_create_department_and_user(client, admin_user):
    login = await client.post("/auth/login", json={"email": admin_user.email, "password": "AdminPass1!"})
    access = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {access}"}

    dept_resp = await client.post("/admin/departments", json={"name": "Support"}, headers=headers)
    assert dept_resp.status_code == 201
    dept_id = dept_resp.json()["id"]

    role_resp = await client.post("/admin/roles", json={"name": "agent"}, headers=headers)
    assert role_resp.status_code == 201
    role_id = role_resp.json()["id"]

    user_resp = await client.post(
        "/admin/users",
        json={"email": "agent@example.com", "full_name": "Agent Smith", "department_id": dept_id, "role_ids": [role_id]},
        headers=headers,
    )
    assert user_resp.status_code == 201
    body = user_resp.json()
    assert body["must_change_password"] is True
    assert body["department"]["id"] == dept_id

from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.core.security import DEMO_PASSWORD

EMPLOYEE_EMAILS = {
    1: "system@company.com",
    101: "e101@company.com",
    102: "e102@company.com",
    103: "e103@company.com",
    104: "e104@company.com",
    105: "e105@company.com",
    106: "e106@company.com",
    107: "e107@company.com",
    108: "e108@company.com",
    109: "e109@company.com",
    110: "e110@company.com",
    111: "e111@company.com",
    112: "e112@company.com",
    113: "e113@company.com",
    114: "e114@company.com",
    115: "e115@company.com",
    116: "e116@company.com",
    117: "e117@company.com",
    201: "e201@company.com",
    202: "e202@company.com",
    203: "e203@company.com",
    204: "e204@company.com",
    205: "e205@company.com",
    301: "e301@company.com",
    302: "e302@company.com",
    401: "e401@company.com",
    501: "e501@company.com",
    502: "e502@company.com",
    503: "e503@company.com",
}

_ORIGINAL_REQUEST = TestClient.request


def _login_headers(client: TestClient, employee_id: int) -> dict[str, str] | None:
    email = EMPLOYEE_EMAILS.get(employee_id)
    if email is None or employee_id == 1:
        return None
    cache = getattr(client, "_auth_header_cache", None)
    if cache is None:
        cache = {}
        setattr(client, "_auth_header_cache", cache)
    if employee_id in cache:
        return cache[employee_id]
    response = _ORIGINAL_REQUEST(
        client,
        "POST",
        "/api/auth/login",
        json={"email": email, "password": DEMO_PASSWORD},
    )
    if response.status_code != 200:
        return None
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    cache[employee_id] = headers
    return headers


def _infer_actor_id(url: str, kwargs: dict) -> int | None:
    params = kwargs.get("params") or {}
    if isinstance(params, dict):
        for key in ("viewer_id", "manager_id", "finance_id", "employee_id"):
            if params.get(key) is not None:
                try:
                    return int(params[key])
                except (TypeError, ValueError):
                    return None
    parsed = urlparse(str(url))
    query = parse_qs(parsed.query)
    for key in ("viewer_id", "manager_id", "finance_id", "employee_id"):
        if query.get(key):
            try:
                return int(query[key][0])
            except (TypeError, ValueError):
                return None
    payload = kwargs.get("json")
    if isinstance(payload, dict):
        for key in ("manager_id", "finance_id", "employee_id", "viewer_id"):
            if payload.get(key) is not None:
                try:
                    return int(payload[key])
                except (TypeError, ValueError):
                    return None
    data = kwargs.get("data")
    if isinstance(data, dict) and data.get("employee_id") is not None:
        try:
            return int(data["employee_id"])
        except (TypeError, ValueError):
            return None
    return None


def _request_with_auth(self: TestClient, method: str, url: str, **kwargs):
    path = urlparse(str(url)).path
    headers = dict(kwargs.get("headers") or {})
    has_auth = any(key.lower() == "authorization" for key in headers)
    if (
        path.startswith("/api/")
        and path not in {"/api/auth/login"}
        and not has_auth
        and not getattr(self, "_skip_test_auth", False)
    ):
        actor_id = _infer_actor_id(str(url), kwargs)
        if actor_id is not None:
            auth_headers = _login_headers(self, actor_id)
            if auth_headers:
                headers.update(auth_headers)
                kwargs["headers"] = headers
    return _ORIGINAL_REQUEST(self, method, url, **kwargs)


TestClient.request = _request_with_auth

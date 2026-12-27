from fastapi import HTTPException, status

from app.domain.enums import Role

KNOWN_ROLES = {item.value for item in Role}


def roles_of(employee: object) -> set[str]:
    codes: set[str] = set()
    links = getattr(employee, "role_links", None)
    if links:
        for link in links:
            role = getattr(link, "role", None)
            code = getattr(role, "code", None)
            if code:
                codes.add(str(code).strip().upper())
    raw_roles = getattr(employee, "roles", None)
    if not codes and isinstance(raw_roles, (list, set, tuple)):
        codes = {str(item).strip().upper() for item in raw_roles if str(item).strip()}
    legacy_role = getattr(employee, "role", None)
    if not codes and isinstance(legacy_role, str) and legacy_role.strip():
        codes = {legacy_role.strip().upper()}
    if not codes or not codes.issubset(KNOWN_ROLES):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid employee role configuration",
        )
    return codes


def has_role(employee: object, role: str | Role) -> bool:
    expected = role.value if isinstance(role, Role) else str(role).strip().upper()
    return expected in roles_of(employee)

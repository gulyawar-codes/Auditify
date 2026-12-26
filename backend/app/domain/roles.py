from fastapi import HTTPException, status

from app.domain.enums import Role


def role_of(employee: object) -> str:
    role = str(getattr(employee, "role", "") or "").strip().upper()
    if role not in {item.value for item in Role}:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invalid employee role configuration",
        )
    return role

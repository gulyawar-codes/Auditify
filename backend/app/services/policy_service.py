from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import not_found_exception
from app.domain.enums import Role
from app.domain.roles import role_of
from app.models.employee import Employee
from app.models.policy_limit import PolicyLimit
from app.models.policy_limit_change import PolicyLimitChange
from app.repositories.employee_repository import EmployeeRepository
from app.repositories.policy_repository import PolicyRepository
from app.schemas.policy import (
    PolicyLimitChangeResponse,
    PolicyLimitResponse,
    PolicyLimitUpdateRequest,
)

SYSTEM_ACTOR_ID = 1


class PolicyService:
    def __init__(
        self,
        session: Session,
        employee_repo: EmployeeRepository,
        policy_repo: PolicyRepository,
    ) -> None:
        self.session = session
        self.employee_repo = employee_repo
        self.policy_repo = policy_repo

    def list_policies(self, viewer_id: int) -> list[PolicyLimitResponse]:
        self._require_manager(viewer_id)
        try:
            rows = self.policy_repo.list_all()
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return [self._to_policy_response(row) for row in rows]

    def list_changes(
        self,
        viewer_id: int,
        limit: int = 50,
    ) -> list[PolicyLimitChangeResponse]:
        self._require_manager(viewer_id)
        if limit < 1 or limit > 100:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="limit must be between 1 and 100",
            )
        try:
            rows = self.policy_repo.list_changes(limit=limit)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return [
            PolicyLimitChangeResponse(
                id=change.id,
                policy_limit_id=change.policy_limit_id,
                grade=policy.grade,
                category=policy.category,
                actor_id=change.actor_id,
                actor_name=actor.name,
                old_max_amount=change.old_max_amount,
                new_max_amount=change.new_max_amount,
                old_allow_weekend=change.old_allow_weekend,
                new_allow_weekend=change.new_allow_weekend,
                reason=change.reason,
                created_at=change.created_at,
            )
            for change, policy, actor in rows
        ]

    def update_policy(
        self,
        policy_id: int,
        payload: PolicyLimitUpdateRequest,
    ) -> PolicyLimitResponse:
        if payload.manager_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing token",
            )
        self._require_manager(payload.manager_id)
        try:
            policy = self.policy_repo.get_by_id_for_update(policy_id)
            if policy is None:
                raise not_found_exception("Policy limit not found")

            current_amount = Decimal(str(policy.max_amount)).quantize(Decimal("0.01"))
            current_weekend = bool(policy.allow_weekend)

            if (
                current_amount != payload.expected_max_amount
                or current_weekend != payload.expected_allow_weekend
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Policy limit was updated by someone else. Reload and try again.",
                )

            if (
                current_amount == payload.max_amount
                and current_weekend == payload.allow_weekend
            ):
                self.session.rollback()
                return self._to_policy_response(policy)

            change = PolicyLimitChange(
                policy_limit_id=policy.id,
                actor_id=payload.manager_id,
                old_max_amount=current_amount,
                new_max_amount=payload.max_amount,
                old_allow_weekend=current_weekend,
                new_allow_weekend=payload.allow_weekend,
                reason=payload.reason,
            )
            policy.max_amount = payload.max_amount
            policy.allow_weekend = payload.allow_weekend
            self.policy_repo.add_change(change)
            self.session.commit()
            self.session.refresh(policy)
        except HTTPException:
            self.session.rollback()
            raise
        except SQLAlchemyError as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        except Exception as exc:
            self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        return self._to_policy_response(policy)

    def _require_manager(self, actor_id: int) -> Employee:
        try:
            actor = self.employee_repo.get_by_id(actor_id)
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error",
            ) from exc
        if actor is None:
            raise not_found_exception("Employee not found")
        if actor.id == SYSTEM_ACTOR_ID or role_of(actor) != Role.MANAGER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a manager can access policy settings",
            )
        return actor

    def _to_policy_response(self, policy: PolicyLimit) -> PolicyLimitResponse:
        return PolicyLimitResponse(
            id=policy.id,
            grade=policy.grade,
            category=policy.category,
            max_amount=policy.max_amount,
            allow_weekend=policy.allow_weekend,
        )

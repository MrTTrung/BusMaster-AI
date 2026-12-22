from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status as http_status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.price_rule import PriceRule
from app.models.user import User
from app.services import audit
from app.repositories.price_rule import price_rule_repo
from app.schemas.price_rule import PriceRuleCreate, PriceRuleUpdate

VIEW_ROLES = frozenset({"ADMIN", "STAFF"})
MANAGE_ROLES = frozenset({"ADMIN"})


class PriceRuleService:
    def get_multi(
        self,
        db: Session,
        current_user: User,
        skip: int = 0,
        limit: int = 100,
        vehicle_type: Optional[str] = None,
        seat_capacity: Optional[int] = None,
        is_active: Optional[bool] = None,
    ):
        self._ensure_can_view(current_user)
        items = price_rule_repo.get_multi(
            db,
            skip=skip,
            limit=limit,
            vehicle_type=vehicle_type,
            seat_capacity=seat_capacity,
            is_active=is_active,
        )
        total = price_rule_repo.count(
            db,
            vehicle_type=vehicle_type,
            seat_capacity=seat_capacity,
            is_active=is_active,
        )
        return {"items": items, "total": total, "skip": skip, "limit": limit}

    def get(
        self, db: Session, price_rule_id: UUID, current_user: User
    ) -> PriceRule:
        self._ensure_can_view(current_user)
        price_rule = price_rule_repo.get(db, price_rule_id)
        if not price_rule:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Price rule not found",
            )
        return price_rule

    def create(
        self, db: Session, rule_in: PriceRuleCreate, current_user: User
    ) -> PriceRule:
        self._ensure_can_manage(current_user)
        # No duplicate or overlap check is performed. The rule precedence,
        # uniqueness and conflict policy are not confirmed (Q5); enforcing an
        # invented rule would be guessing.
        try:
            audit.stage(
                db, current_user, "price_rule.create", new_of=PriceRule,
                after=rule_in.model_dump(),
            )
            return price_rule_repo.create(db, rule_in.model_dump())
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update(
        self,
        db: Session,
        price_rule_id: UUID,
        rule_in: PriceRuleUpdate,
        current_user: User,
    ) -> PriceRule:
        self._ensure_can_manage(current_user)

        price_rule = price_rule_repo.get(db, price_rule_id)
        if not price_rule:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Price rule not found",
            )

        changes = rule_in.model_dump(exclude_unset=True)
        self._validate_merged_selector(price_rule, changes)
        self._validate_merged_window(price_rule, changes)

        try:
            audit.stage(
                db, current_user, "price_rule.update", target=price_rule,
                before=audit.snapshot(price_rule, changes.keys()), after=changes,
            )
            return price_rule_repo.update(db, price_rule, changes)
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    def update_status(
        self,
        db: Session,
        price_rule_id: UUID,
        is_active: bool,
        current_user: User,
    ) -> PriceRule:
        self._ensure_can_manage(current_user)

        price_rule = price_rule_repo.get(db, price_rule_id)
        if not price_rule:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail="Price rule not found",
            )

        audit.stage(
            db, current_user, "price_rule.status_change", target=price_rule,
            before={"is_active": price_rule.is_active}, after={"is_active": is_active},
        )
        try:
            return price_rule_repo.update(
                db, price_rule, {"is_active": is_active}
            )
        except IntegrityError as exc:
            raise self._integrity_error(exc) from exc

    @staticmethod
    def _validate_merged_selector(
        price_rule: PriceRule, changes: dict
    ) -> None:
        vehicle_type = changes.get(
            "vehicle_type", price_rule.vehicle_type
        )
        seat_capacity = changes.get(
            "seat_capacity", price_rule.seat_capacity
        )
        if (vehicle_type is None) == (seat_capacity is None):
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Exactly one of vehicle_type or seat_capacity is required"
                ),
            )

    @staticmethod
    def _validate_merged_window(
        price_rule: PriceRule, changes: dict
    ) -> None:
        effective_from = changes.get(
            "effective_from", price_rule.effective_from
        )
        effective_to = changes.get("effective_to", price_rule.effective_to)
        if (
            effective_from is not None
            and effective_to is not None
            and effective_to < effective_from
        ):
            raise HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "effective_to must not be earlier than effective_from"
                ),
            )

    @staticmethod
    def _ensure_can_view(current_user: User) -> None:
        if current_user.role not in VIEW_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _ensure_can_manage(current_user: User) -> None:
        if current_user.role not in MANAGE_ROLES:
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

    @staticmethod
    def _integrity_error(exc: IntegrityError) -> HTTPException:
        message = str(exc.orig).lower()
        if "ck_price_rules_single_selector" in message:
            return HTTPException(
                status_code=http_status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Exactly one of vehicle_type or seat_capacity is required"
                ),
            )
        return HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="Price rule data conflicts with existing data",
        )


price_rule_service = PriceRuleService()

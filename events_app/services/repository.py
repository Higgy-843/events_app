"""Repository helpers for Launch and Event entities.

Centralises CRUD operations so the GUI does not call the ORM directly
and audit recording happens in exactly one place.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypeVar

from events_app.audit import AuditAction, audit
from events_app.logging_setup import get_app_logger
from events_app.models.event import Event
from events_app.models.launch import Launch

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

T = TypeVar("T", Launch, Event)
_log = get_app_logger()


def _entity_name(model_cls: type) -> str:
    """Return ``"launch"`` or ``"event"``, used for audit and logging."""
    if model_cls is Launch:
        return "launch"
    if model_cls is Event:
        return "event"
    raise ValueError(f"Unknown model class: {model_cls!r}")


def list_all(session: Session, model_cls: type[T], *, descending: bool = True) -> list[T]:
    """Return all rows of ``model_cls`` ordered by id."""
    order = model_cls.id.desc() if descending else model_cls.id.asc()
    return list(session.query(model_cls).order_by(order).all())


def create(session: Session, model_cls: type[T], **values: Any) -> T:
    """Create and persist a new entity, recording an audit event.

    Args:
        session: Active session.
        model_cls: ``Launch`` or ``Event``.
        **values: Initial column values.

    Returns:
        The persisted instance.
    """
    obj = model_cls(**values)
    session.add(obj)
    session.commit()
    session.refresh(obj)
    audit(
        AuditAction.ENTRY_CREATED,
        entity_type=_entity_name(model_cls),
        entity_id=obj.id,
        ref=getattr(obj, "ref", None),
    )
    _log.info(
        "entity.created",
        extra={"entity_type": _entity_name(model_cls), "entity_id": obj.id},
    )
    return obj


def update(
    session: Session,
    model_cls: type[T],
    entity_id: int,
    values: dict[str, Any],
    *,
    blank_unspecified: bool = False,
    blankable_attrs: set[str] | None = None,
) -> T | None:
    """Update an existing entity and record an audit event.

    Args:
        session: Active session.
        model_cls: ``Launch`` or ``Event``.
        entity_id: Primary key of the entity to update.
        values: Column values to assign.
        blank_unspecified: If True, attributes in ``blankable_attrs`` that
            are not present in ``values`` are set to None. This matches the
            HTML tool's "form is the source of truth" behaviour.
        blankable_attrs: Attributes eligible for blanking.

    Returns:
        The updated instance, or None if the entity was not found.
    """
    target = session.get(model_cls, entity_id)
    if target is None:
        return None

    before = {k: getattr(target, k, None) for k in values}
    for attr, val in values.items():
        setattr(target, attr, val)

    if blank_unspecified and blankable_attrs:
        for attr in blankable_attrs:
            if attr in {"id", "created_at", "updated_at"}:
                continue
            if attr not in values:
                setattr(target, attr, None)

    session.commit()
    session.refresh(target)
    audit(
        AuditAction.ENTRY_UPDATED,
        entity_type=_entity_name(model_cls),
        entity_id=entity_id,
        changed=list(values.keys()),
        before={k: (str(v) if v is not None else None) for k, v in before.items()},
    )
    _log.info(
        "entity.updated",
        extra={
            "entity_type": _entity_name(model_cls),
            "entity_id": entity_id,
            "changed": list(values.keys()),
        },
    )
    return target


def delete(session: Session, model_cls: type[T], entity_id: int) -> bool:
    """Delete an entity, recording an audit event.

    Returns:
        True if a row was deleted, False if it didn't exist.
    """
    target = session.get(model_cls, entity_id)
    if target is None:
        return False
    ref = getattr(target, "ref", None)
    session.delete(target)
    session.commit()
    audit(
        AuditAction.ENTRY_DELETED,
        entity_type=_entity_name(model_cls),
        entity_id=entity_id,
        ref=ref,
    )
    _log.info(
        "entity.deleted",
        extra={"entity_type": _entity_name(model_cls), "entity_id": entity_id},
    )
    return True

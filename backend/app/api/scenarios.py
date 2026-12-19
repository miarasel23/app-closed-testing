"""Test Scenario Builder CRUD endpoints."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.application import Application
from app.models.testing import TestScenario, TestStep
from app.models.user import User
from app.schemas.testing import TestScenarioCreate, TestScenarioResponse, TestScenarioUpdate

router = APIRouter(prefix="/scenarios", tags=["Test Scenarios"])


@router.post("", response_model=TestScenarioResponse, status_code=status.HTTP_201_CREATED)
def create_scenario(
    payload: TestScenarioCreate,
    current_user: User = Depends(require_roles("developer", "admin")),
    db: Session = Depends(get_db),
):
    app = (
        db.query(Application)
        .filter(Application.id == payload.application_id, Application.deleted_at.is_(None))
        .first()
    )
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")

    scenario = TestScenario(
        application_id=app.id,
        created_by=current_user.id,
        name=payload.name,
        description=payload.description,
        starting_screen=payload.starting_screen,
        expected_result=payload.expected_result,
        success_conditions=payload.success_conditions,
        failure_conditions=payload.failure_conditions,
    )
    db.add(scenario)
    db.flush()

    for step in payload.steps:
        db.add(TestStep(scenario_id=scenario.id, **step.model_dump()))

    db.commit()
    return (
        db.query(TestScenario)
        .options(joinedload(TestScenario.steps))
        .filter(TestScenario.id == scenario.id)
        .first()
    )


@router.get("", response_model=List[TestScenarioResponse])
def list_scenarios(
    application_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(TestScenario)
        .options(joinedload(TestScenario.steps))
        .filter(TestScenario.deleted_at.is_(None))
    )
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}):
        q = q.filter(TestScenario.created_by == current_user.id)
    if application_id:
        q = q.filter(TestScenario.application_id == application_id)
    return q.order_by(TestScenario.created_at.desc()).all()


@router.put("/{scenario_id}", response_model=TestScenarioResponse)
def update_scenario(
    scenario_id: int,
    payload: TestScenarioUpdate,
    current_user: User = Depends(require_roles("developer", "admin")),
    db: Session = Depends(get_db),
):
    scenario = (
        db.query(TestScenario)
        .filter(TestScenario.id == scenario_id, TestScenario.deleted_at.is_(None))
        .first()
    )
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found.")

    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and scenario.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")

    data = payload.model_dump(exclude_unset=True, exclude={"steps"})
    for k, v in data.items():
        setattr(scenario, k, v)

    if payload.steps is not None:
        db.query(TestStep).filter(TestStep.scenario_id == scenario.id).delete()
        for step in payload.steps:
            db.add(TestStep(scenario_id=scenario.id, **step.model_dump()))

    db.commit()
    return (
        db.query(TestScenario)
        .options(joinedload(TestScenario.steps))
        .filter(TestScenario.id == scenario.id)
        .first()
    )


@router.delete("/{scenario_id}")
def delete_scenario(
    scenario_id: int,
    current_user: User = Depends(require_roles("developer", "admin")),
    db: Session = Depends(get_db),
):
    scenario = (
        db.query(TestScenario)
        .filter(TestScenario.id == scenario_id, TestScenario.deleted_at.is_(None))
        .first()
    )
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found.")
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and scenario.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")

    scenario.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Scenario deleted."}

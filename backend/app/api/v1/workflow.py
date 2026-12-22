"""API routes for Phase 8: Centralized Case Dashboard, Lifecycle, Hearings, Deadlines, Tasks, Timeline, Clients & Notifications."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.case import CaseResponse
from app.schemas.workflow import (
    AIWorkflowAssistantResponse,
    CaseActivityResponse,
    CaseClientLinkRequest,
    CaseClientLinkResponse,
    CaseLifecycleActionRequest,
    CaseStatusHistoryResponse,
    CaseTransitionRequest,
    ClientCreateRequest,
    ClientResponse,
    ConfirmSuggestedTaskRequest,
    DashboardSummaryResponse,
    DeadlineCreateRequest,
    DeadlineResponse,
    DeadlineUpdateRequest,
    HearingCreateRequest,
    HearingResponse,
    HearingUpdateRequest,
    NotificationPreferenceResponse,
    NotificationPreferenceUpdateRequest,
    NotificationResponse,
    TaskCommentCreateRequest,
    TaskCommentResponse,
    TaskCreateRequest,
    TaskResponse,
    TaskReviewRequest,
    TaskUpdateRequest,
)
from app.services.case_lifecycle_service import (
    get_case_dashboard,
    get_case_status_history,
    list_case_timeline,
    transition_case_status,
)
from app.services.case_service import to_case_response
from app.services.client_workflow_ai_service import (
    confirm_suggested_task,
    create_client_profile,
    link_client_to_case,
    list_accessible_clients,
    list_client_cases,
    run_ai_case_workflow_assistant,
)
from app.services.hearing_deadline_task_service import (
    add_task_comment,
    confirm_deadline,
    confirm_hearing_date,
    create_deadline,
    create_hearing,
    create_task,
    dispatch_due_reminders,
    get_junior_progress_summary,
    list_calendar_hearings,
    list_case_deadlines,
    list_case_hearings,
    list_case_tasks,
    list_task_comments,
    review_task,
    to_hearing_response,
    to_task_response,
    update_deadline,
    update_hearing,
    update_task,
)
from app.services.notification_service import (
    get_or_create_preferences,
    list_user_notifications,
    mark_notification_read,
    update_preferences,
)

router = APIRouter(prefix="/workflow", tags=["Phase 8: Case Management & Workflow Automation"])


# --- Centralized Dashboard ---
@router.get("/dashboard", response_model=DashboardSummaryResponse)
def case_dashboard(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    court: str | None = Query(default=None),
    assigned_lawyer_id: int | None = Query(default=None),
    client_name: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    data = get_case_dashboard(
        db,
        user=current_user,
        status_filter=status_filter,
        category=category,
        court=court,
        assigned_lawyer_id=assigned_lawyer_id,
        client_name=client_name,
        priority=priority,
        date_from=date_from,
        date_to=date_to,
    )
    data["upcoming_hearings"] = [to_hearing_response(h) for h in data["upcoming_hearings"]]
    data["overdue_tasks"] = [to_task_response(t) for t in data["overdue_tasks"]]
    return data


# --- Case Lifecycle ---
@router.post("/cases/{case_id}/status", response_model=CaseResponse)
def change_case_status(
    case_id: int,
    payload: CaseTransitionRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = transition_case_status(
        db, case_id=case_id, actor=current_user, to_status=payload.to_status, reason=payload.reason, request=request
    )
    return to_case_response(case)


@router.get("/cases/{case_id}/status-history", response_model=list[CaseStatusHistoryResponse])
def status_history(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return get_case_status_history(db, case_id=case_id, user=current_user)


@router.post("/cases/{case_id}/close", response_model=CaseResponse)
def close_case_endpoint(
    case_id: int,
    payload: CaseLifecycleActionRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = transition_case_status(
        db, case_id=case_id, actor=current_user, to_status="closed", reason=payload.reason, request=request
    )
    return to_case_response(case)


@router.post("/cases/{case_id}/reopen", response_model=CaseResponse)
def reopen_case_endpoint(
    case_id: int,
    payload: CaseLifecycleActionRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = transition_case_status(
        db, case_id=case_id, actor=current_user, to_status="active", reason=payload.reason, request=request
    )
    return to_case_response(case)


@router.post("/cases/{case_id}/archive", response_model=CaseResponse)
def archive_case_endpoint(
    case_id: int,
    payload: CaseLifecycleActionRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    case = transition_case_status(
        db, case_id=case_id, actor=current_user, to_status="archived", reason=payload.reason, request=request
    )
    return to_case_response(case)


# --- Court Hearings ---
@router.post("/cases/{case_id}/hearings", response_model=HearingResponse, status_code=status.HTTP_201_CREATED)
def add_hearing(
    case_id: int,
    payload: HearingCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    h = create_hearing(db, case_id=case_id, actor=current_user, payload=payload, request=request)
    return to_hearing_response(h)


@router.get("/cases/{case_id}/hearings", response_model=list[HearingResponse])
def get_case_hearings(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return [to_hearing_response(h) for h in list_case_hearings(db, case_id=case_id, user=current_user)]


@router.get("/hearings/calendar", response_model=list[HearingResponse])
def get_hearing_calendar(
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return [to_hearing_response(h, case_title=title) for h, title in list_calendar_hearings(db, user=current_user)]


@router.patch("/hearings/{hearing_id}", response_model=HearingResponse)
def patch_hearing(
    hearing_id: int,
    payload: HearingUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    h = update_hearing(db, hearing_id=hearing_id, actor=current_user, payload=payload, request=request)
    return to_hearing_response(h)


@router.post("/hearings/{hearing_id}/confirm-date", response_model=HearingResponse)
def confirm_hearing(
    hearing_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    h = confirm_hearing_date(db, hearing_id=hearing_id, actor=current_user, request=request)
    return to_hearing_response(h)


# --- Deadlines & Reminders ---
@router.post("/cases/{case_id}/deadlines", response_model=DeadlineResponse, status_code=status.HTTP_201_CREATED)
def add_deadline(
    case_id: int,
    payload: DeadlineCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    dl = create_deadline(db, case_id=case_id, actor=current_user, payload=payload, request=request)
    return DeadlineResponse(
        **{
            **{k: getattr(dl, k) for k in DeadlineResponse.model_fields if k != "assigned_user_name"},
            "assigned_user_name": dl.assigned_user.name if dl.assigned_user else None,
        }
    )


@router.get("/cases/{case_id}/deadlines", response_model=list[DeadlineResponse])
def get_case_deadlines(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    rows = list_case_deadlines(db, case_id=case_id, user=current_user)
    return [
        DeadlineResponse(
            **{
                **{k: getattr(dl, k) for k in DeadlineResponse.model_fields if k != "assigned_user_name"},
                "assigned_user_name": dl.assigned_user.name if dl.assigned_user else None,
            }
        )
        for dl in rows
    ]


@router.patch("/deadlines/{deadline_id}", response_model=DeadlineResponse)
def patch_deadline(
    deadline_id: int,
    payload: DeadlineUpdateRequest,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    dl = update_deadline(db, deadline_id=deadline_id, actor=current_user, payload=payload)
    return DeadlineResponse(
        **{
            **{k: getattr(dl, k) for k in DeadlineResponse.model_fields if k != "assigned_user_name"},
            "assigned_user_name": dl.assigned_user.name if dl.assigned_user else None,
        }
    )


@router.post("/deadlines/{deadline_id}/confirm", response_model=DeadlineResponse)
def confirm_statutory_deadline(
    deadline_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    dl = confirm_deadline(db, deadline_id=deadline_id, actor=current_user, request=request)
    return DeadlineResponse(
        **{
            **{k: getattr(dl, k) for k in DeadlineResponse.model_fields if k != "assigned_user_name"},
            "assigned_user_name": dl.assigned_user.name if dl.assigned_user else None,
        }
    )


@router.post("/reminders/dispatch")
def trigger_reminders(
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return dispatch_due_reminders(db, actor=current_user, request=request)


# --- Task Assignment & Tracking ---
@router.post("/cases/{case_id}/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def add_task(
    case_id: int,
    payload: TaskCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return to_task_response(create_task(db, case_id=case_id, actor=current_user, payload=payload, request=request))


@router.get("/cases/{case_id}/tasks", response_model=list[TaskResponse])
def get_tasks(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return [to_task_response(t) for t in list_case_tasks(db, case_id=case_id, user=current_user)]


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
def patch_task(
    task_id: int,
    payload: TaskUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return to_task_response(update_task(db, task_id=task_id, actor=current_user, payload=payload, request=request))


@router.post("/tasks/{task_id}/review", response_model=TaskResponse)
def review_case_task(
    task_id: int,
    payload: TaskReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return to_task_response(review_task(db, task_id=task_id, reviewer=current_user, payload=payload, request=request))


@router.post("/tasks/{task_id}/comments", response_model=TaskCommentResponse, status_code=status.HTTP_201_CREATED)
def post_task_comment(
    task_id: int,
    payload: TaskCommentCreateRequest,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return add_task_comment(db, task_id=task_id, actor=current_user, payload=payload)


@router.get("/tasks/{task_id}/comments", response_model=list[TaskCommentResponse])
def get_task_comments(
    task_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list_task_comments(db, task_id=task_id, user=current_user)


@router.get("/cases/{case_id}/junior-progress")
def junior_progress(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return get_junior_progress_summary(db, case_id=case_id, user=current_user)


# --- Activity Timeline ---
@router.get("/cases/{case_id}/timeline", response_model=list[CaseActivityResponse])
def get_timeline(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list_case_timeline(db, case_id=case_id, user=current_user)


# --- Client CRM ---
@router.post("/clients", response_model=ClientResponse, status_code=status.HTTP_201_CREATED)
def create_client(
    payload: ClientCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return create_client_profile(db, owner=current_user, payload=payload, request=request)


@router.get("/clients", response_model=list[ClientResponse])
def get_clients(
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list_accessible_clients(db, user=current_user)


@router.post("/cases/{case_id}/client-link", response_model=CaseClientLinkResponse, status_code=status.HTTP_201_CREATED)
def link_client(
    case_id: int,
    payload: CaseClientLinkRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return link_client_to_case(db, case_id=case_id, actor=current_user, payload=payload, request=request)


@router.get("/clients/{client_id}/cases")
def get_client_cases_endpoint(
    client_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list_client_cases(db, client_id=client_id, user=current_user)


# --- Notifications ---
@router.get("/notifications", response_model=list[NotificationResponse])
def get_notifications(
    unread_only: bool = Query(default=False),
    current_user: User = Depends(require_roles(Role.PUBLIC_USER, Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list_user_notifications(db, user_id=current_user.user_id, unread_only=unread_only)


@router.post("/notifications/{notification_id}/read", response_model=NotificationResponse)
def read_notification(
    notification_id: int,
    current_user: User = Depends(require_roles(Role.PUBLIC_USER, Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return mark_notification_read(db, notification_id=notification_id, user_id=current_user.user_id)


@router.get("/notifications/preferences", response_model=NotificationPreferenceResponse)
def get_notif_prefs(
    current_user: User = Depends(require_roles(Role.PUBLIC_USER, Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    pref = get_or_create_preferences(db, user_id=current_user.user_id)
    return NotificationPreferenceResponse(
        user_id=pref.user_id,
        email_enabled=pref.email_enabled,
        in_app_enabled=pref.in_app_enabled,
        hearing_reminders=pref.hearing_reminders,
        deadline_reminders=pref.deadline_reminders,
        task_updates=pref.task_updates,
        approval_alerts=pref.approval_alerts,
    )


@router.put("/notifications/preferences", response_model=NotificationPreferenceResponse)
def put_notif_prefs(
    payload: NotificationPreferenceUpdateRequest,
    current_user: User = Depends(require_roles(Role.PUBLIC_USER, Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    pref = update_preferences(db, user_id=current_user.user_id, **payload.model_dump())
    return NotificationPreferenceResponse(
        user_id=pref.user_id,
        email_enabled=pref.email_enabled,
        in_app_enabled=pref.in_app_enabled,
        hearing_reminders=pref.hearing_reminders,
        deadline_reminders=pref.deadline_reminders,
        task_updates=pref.task_updates,
        approval_alerts=pref.approval_alerts,
    )


# --- AI-Assisted Case Workflow ---
@router.post("/cases/{case_id}/ai-assistant", response_model=AIWorkflowAssistantResponse)
def ai_case_assistant(
    case_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return run_ai_case_workflow_assistant(db, case_id=case_id, user=current_user, request=request)


@router.post("/cases/{case_id}/confirm-suggested-task", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def confirm_ai_task(
    case_id: int,
    payload: ConfirmSuggestedTaskRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return to_task_response(confirm_suggested_task(db, case_id=case_id, actor=current_user, payload=payload, request=request))

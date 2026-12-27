import json
import logging
from typing import Optional, List, Any
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime
from .models import (
    User,
    ProblemHistory,
    VideoGeneration,
    VideoJob,
    VideoLesson,
    VideoAsset,
    Notebook,
    CustomFormula,
    ChatSession,
    ChatMessage,
    PaymentInvoice,
    KnownDevice,
)

logger = logging.getLogger("math_web.repository")

# --- User Repository ---

def get_user_by_email(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(User.email == email.strip().lower()).first()

def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()

def get_user_by_token_hash(db: Session, token_hash: str) -> Optional[User]:
    if not token_hash:
        return None
    return db.query(User).filter(User.session_token == token_hash).first()

def create_user(
    db: Session,
    user_id: str,
    email: str,
    password_hash: str,
    session_token_hash: Optional[str] = None,
    session_expires_at: float = 0.0
) -> User:
    user = User(
        id=user_id,
        email=email.strip().lower(),
        password=password_hash,
        is_premium=False,
        session_token=session_token_hash,
        session_expires_at=session_expires_at
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def update_session(db: Session, user: User, token_hash: Optional[str], expires_at: float):
    user.session_token = token_hash
    user.session_expires_at = expires_at
    db.commit()
    db.refresh(user)
    return user

def revoke_session(db: Session, token_hash: str) -> bool:
    if not token_hash:
        return False
    user = db.query(User).filter(User.session_token == token_hash).first()
    if user:
        user.session_token = None
        user.session_expires_at = 0.0
        db.commit()
        return True
    return False

def set_premium_status(db: Session, user: User, is_premium: bool = True) -> User:
    user.is_premium = is_premium
    db.commit()
    db.refresh(user)
    return user

def create_oauth_user(
    db: Session,
    user_id: str,
    email: str,
    display_name: Optional[str] = None,
    avatar_url: Optional[str] = None,
    provider: str = "google",
    session_token_hash: Optional[str] = None,
    session_expires_at: float = 0.0
) -> User:
    user = User(
        id=user_id,
        email=email.strip().lower(),
        password=f"oauth:{provider}:{user_id}",
        display_name=display_name,
        avatar_url=avatar_url,
        provider=provider,
        is_premium=False,
        session_token=session_token_hash,
        session_expires_at=session_expires_at
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

def update_user_password(db: Session, user: User, new_password_hash: str) -> User:
    user.password = new_password_hash
    user.session_token = None
    user.session_expires_at = 0.0
    user.reset_token = None
    user.reset_token_expires_at = 0.0
    db.commit()
    db.refresh(user)
    return user

def update_user_profile(
    db: Session,
    user: User,
    display_name: Optional[str] = None,
    avatar_url: Optional[str] = None
) -> User:
    if display_name is not None:
        user.display_name = display_name.strip()
    if avatar_url is not None:
        user.avatar_url = avatar_url.strip()
    db.commit()
    db.refresh(user)
    return user

def set_reset_token(db: Session, user: User, token_hash: str, expires_at: float) -> User:
    user.reset_token = token_hash
    user.reset_token_expires_at = expires_at
    db.commit()
    db.refresh(user)
    return user


# --- Problem History Repository ---

def add_problem_history(
    db: Session,
    equation: str,
    problem_type: Optional[str] = "general",
    result_latex: Optional[str] = None,
    steps: Optional[Any] = None,
    user_id: Optional[str] = None,
    completed: bool = True
) -> ProblemHistory:
    steps_str = json.dumps(steps) if isinstance(steps, (list, dict)) else (str(steps) if steps else None)
    record = ProblemHistory(
        user_id=user_id,
        equation=equation,
        problem_type=problem_type,
        result_latex=result_latex,
        steps=steps_str,
        completed=completed
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

def get_user_history(db: Session, user_id: str, limit: int = 50) -> List[ProblemHistory]:
    return (
        db.query(ProblemHistory)
        .filter(ProblemHistory.user_id == user_id)
        .order_by(desc(ProblemHistory.created_at))
        .limit(limit)
        .all()
    )

def delete_history_item(db: Session, user_id: str, history_id: str) -> bool:
    item = (
        db.query(ProblemHistory)
        .filter(ProblemHistory.id == history_id, ProblemHistory.user_id == user_id)
        .first()
    )
    if item:
        db.delete(item)
        db.commit()
        return True
    return False

def clear_user_history(db: Session, user_id: str) -> int:
    deleted = (
        db.query(ProblemHistory)
        .filter(ProblemHistory.user_id == user_id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return deleted


# --- Video Generation Repository ---

def add_video_generation(
    db: Session,
    equation: str,
    video_filename: Optional[str] = None,
    video_url: Optional[str] = None,
    resolution: str = "720p",
    fps: int = 30,
    status: str = "completed",
    user_id: Optional[str] = None
) -> VideoGeneration:
    video = VideoGeneration(
        user_id=user_id,
        equation=equation,
        video_filename=video_filename,
        video_url=video_url,
        resolution=resolution,
        fps=fps,
        status=status
    )
    db.add(video)
    db.commit()
    db.refresh(video)
    return video

def get_user_videos(db: Session, user_id: str, limit: int = 50) -> List[VideoGeneration]:
    return (
        db.query(VideoGeneration)
        .filter(VideoGeneration.user_id == user_id)
        .order_by(desc(VideoGeneration.created_at))
        .limit(limit)
        .all()
    )


# --- Notebook Repository ---

def create_notebook(
    db: Session,
    user_id: str,
    title: str = "Untitled Notebook",
    content: str = "",
    tags: str = "",
    is_pinned: bool = False
) -> Notebook:
    notebook = Notebook(
        user_id=user_id,
        title=title.strip() if title else "Untitled Notebook",
        content=content,
        tags=tags,
        is_pinned=is_pinned
    )
    db.add(notebook)
    db.commit()
    db.refresh(notebook)
    return notebook

def get_notebook(db: Session, user_id: str, notebook_id: str) -> Optional[Notebook]:
    return (
        db.query(Notebook)
        .filter(Notebook.id == notebook_id, Notebook.user_id == user_id)
        .first()
    )

def list_notebooks(db: Session, user_id: str, limit: int = 50) -> List[Notebook]:
    return (
        db.query(Notebook)
        .filter(Notebook.user_id == user_id)
        .order_by(desc(Notebook.is_pinned), desc(Notebook.updated_at))
        .limit(limit)
        .all()
    )

def update_notebook(
    db: Session,
    user_id: str,
    notebook_id: str,
    title: Optional[str] = None,
    content: Optional[str] = None,
    tags: Optional[str] = None,
    is_pinned: Optional[bool] = None
) -> Optional[Notebook]:
    notebook = get_notebook(db, user_id, notebook_id)
    if not notebook:
        return None
    if title is not None:
        notebook.title = title.strip()
    if content is not None:
        notebook.content = content
    if tags is not None:
        notebook.tags = tags
    if is_pinned is not None:
        notebook.is_pinned = is_pinned
    db.commit()
    db.refresh(notebook)
    return notebook

def delete_notebook(db: Session, user_id: str, notebook_id: str) -> bool:
    notebook = get_notebook(db, user_id, notebook_id)
    if notebook:
        db.delete(notebook)
        db.commit()
        return True
    return False


# --- Custom Formulas Repository ---

def create_custom_formula(
    db: Session,
    user_id: str,
    name: str,
    latex: str,
    category: str = "general",
    expression: str = "",
    description: str = "",
    variables: str = "",
    is_favorite: bool = False
) -> CustomFormula:
    formula = CustomFormula(
        user_id=user_id,
        name=name.strip(),
        category=category.strip().lower(),
        latex=latex.strip(),
        expression=expression.strip(),
        description=description.strip(),
        variables=variables.strip(),
        is_favorite=is_favorite
    )
    db.add(formula)
    db.commit()
    db.refresh(formula)
    return formula

def get_custom_formula(db: Session, user_id: str, formula_id: str) -> Optional[CustomFormula]:
    return (
        db.query(CustomFormula)
        .filter(CustomFormula.id == formula_id, CustomFormula.user_id == user_id)
        .first()
    )

def list_custom_formulas(
    db: Session,
    user_id: str,
    category: Optional[str] = None,
    limit: int = 100
) -> List[CustomFormula]:
    query = db.query(CustomFormula).filter(CustomFormula.user_id == user_id)
    if category:
        query = query.filter(CustomFormula.category == category.strip().lower())
    return query.order_by(desc(CustomFormula.is_favorite), desc(CustomFormula.created_at)).limit(limit).all()

def toggle_formula_favorite(db: Session, user_id: str, formula_id: str) -> Optional[CustomFormula]:
    formula = get_custom_formula(db, user_id, formula_id)
    if not formula:
        return None
    formula.is_favorite = not formula.is_favorite
    db.commit()
    db.refresh(formula)
    return formula

def delete_custom_formula(db: Session, user_id: str, formula_id: str) -> bool:
    formula = get_custom_formula(db, user_id, formula_id)
    if formula:
        db.delete(formula)
        db.commit()
        return True
    return False


# --- AI Chat Sessions Repository ---

def create_chat_session(
    db: Session,
    user_id: str,
    title: str = "Math Discussion",
    subject: str = "General"
) -> ChatSession:
    session = ChatSession(
        user_id=user_id,
        title=title.strip() if title else "Math Discussion",
        subject=subject.strip() if subject else "General"
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session

def get_chat_session(db: Session, user_id: str, session_id: str) -> Optional[ChatSession]:
    return (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == user_id)
        .first()
    )

def list_chat_sessions(db: Session, user_id: str, limit: int = 50) -> List[ChatSession]:
    return (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user_id)
        .order_by(desc(ChatSession.updated_at))
        .limit(limit)
        .all()
    )

def add_chat_message(
    db: Session,
    session_id: str,
    role: str,
    content: str,
    latex: str = ""
) -> ChatMessage:
    msg = ChatMessage(
        session_id=session_id,
        role=role,
        content=content,
        latex=latex
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg

def get_session_messages(db: Session, session_id: str) -> List[ChatMessage]:
    return (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
        .all()
    )

def delete_chat_session(db: Session, user_id: str, session_id: str) -> bool:
    session = get_chat_session(db, user_id, session_id)
    if session:
        db.delete(session)
        db.commit()
        return True
    return False

# --- Payment & Invoice Repository ---

def create_payment_invoice(
    db: Session,
    user_id: str,
    invoice_number: str,
    amount: float,
    currency: str = "USD",
    plan_name: str = "Academy Fellow",
    billing_cycle: str = "monthly",
    status: str = "paid",
    payment_method: str = "Credit Card",
    card_last4: Optional[str] = None,
    card_brand: Optional[str] = None,
    discount_applied: float = 0.0,
    coupon_code: Optional[str] = None,
    receipt_url: Optional[str] = None,
    stripe_payment_intent_id: Optional[str] = None,
    stripe_invoice_id: Optional[str] = None
) -> PaymentInvoice:
    invoice = PaymentInvoice(
        user_id=user_id,
        invoice_number=invoice_number,
        amount=amount,
        currency=currency,
        plan_name=plan_name,
        billing_cycle=billing_cycle,
        status=status,
        payment_method=payment_method,
        card_last4=card_last4,
        card_brand=card_brand,
        discount_applied=discount_applied,
        coupon_code=coupon_code,
        receipt_url=receipt_url,
        stripe_payment_intent_id=stripe_payment_intent_id,
        stripe_invoice_id=stripe_invoice_id
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return invoice

def get_user_invoices(db: Session, user_id: str, limit: int = 50) -> List[PaymentInvoice]:
    return (
        db.query(PaymentInvoice)
        .filter(PaymentInvoice.user_id == user_id)
        .order_by(desc(PaymentInvoice.created_at))
        .limit(limit)
        .all()
    )

def get_invoice_by_number(db: Session, invoice_number: str) -> Optional[PaymentInvoice]:
    return db.query(PaymentInvoice).filter(PaymentInvoice.invoice_number == invoice_number).first()

def get_invoice_by_stripe_payment_intent(db: Session, payment_intent_id: str) -> Optional[PaymentInvoice]:
    if not payment_intent_id:
        return None
    return (db.query(PaymentInvoice)
            .filter(PaymentInvoice.stripe_payment_intent_id == payment_intent_id)
            .first())

def get_user_by_stripe_customer_id(db: Session, stripe_customer_id: str) -> Optional[User]:
    if not stripe_customer_id:
        return None
    return db.query(User).filter(User.stripe_customer_id == stripe_customer_id).first()

def update_user_subscription(
    db: Session,
    user: User,
    is_premium: bool = True,
    subscription_tier: str = "fellow",
    subscription_cycle: str = "monthly",
    subscription_status: str = "active",
    subscription_renews_at = None,
    payment_method_last4: Optional[str] = None,
    payment_method_brand: Optional[str] = None,
    stripe_customer_id: Optional[str] = None,
    stripe_subscription_id: Optional[str] = None
) -> User:
    user.is_premium = is_premium
    user.subscription_tier = subscription_tier
    user.subscription_cycle = subscription_cycle
    user.subscription_status = subscription_status
    if subscription_renews_at is not None:
        user.subscription_renews_at = subscription_renews_at
    if payment_method_last4:
        user.payment_method_last4 = payment_method_last4
    if payment_method_brand:
        user.payment_method_brand = payment_method_brand
    if stripe_customer_id:
        user.stripe_customer_id = stripe_customer_id
    if stripe_subscription_id:
        user.stripe_subscription_id = stripe_subscription_id
    db.commit()
    db.refresh(user)
    return user

def cancel_user_subscription(db: Session, user: User) -> User:
    user.subscription_status = "canceled"
    db.commit()
    db.refresh(user)
    return user

def reactivate_user_subscription(db: Session, user: User) -> User:
    user.subscription_status = "active"
    user.is_premium = True
    db.commit()
    db.refresh(user)
    return user


# --- Known Devices Repository ---

def upsert_known_device(
    db: Session,
    user_id: str,
    device_fingerprint: str,
    device_name: str,
    user_agent: str,
    tls_fingerprint: str,
    ip_address: str,
) -> tuple[KnownDevice, bool, int]:
    """
    Records or updates a user's known device.
    Returns (device, is_new_device_for_existing_user, total_user_devices).
    """
    existing_count = db.query(KnownDevice).filter(KnownDevice.user_id == user_id).count()
    device = (
        db.query(KnownDevice)
        .filter(
            KnownDevice.user_id == user_id,
            KnownDevice.device_fingerprint == device_fingerprint,
        )
        .first()
    )
    now = datetime.utcnow()
    if device:
        device.device_name = device_name or device.device_name
        device.user_agent = (user_agent or "")[:512]
        device.tls_fingerprint = (tls_fingerprint or "")[:128]
        device.ip_address = (ip_address or "127.0.0.1")[:64]
        device.login_count = int(device.login_count or 0) + 1
        device.last_seen_at = now
        db.commit()
        db.refresh(device)
        return device, False, existing_count

    device = KnownDevice(
        user_id=user_id,
        device_fingerprint=device_fingerprint[:128],
        device_name=(device_name or "Unknown Device")[:128],
        user_agent=(user_agent or "")[:512],
        tls_fingerprint=(tls_fingerprint or "")[:128],
        ip_address=(ip_address or "127.0.0.1")[:64],
        is_trusted=True,
        login_count=1,
        first_seen_at=now,
        last_seen_at=now,
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    is_new_alert = existing_count > 0
    return device, is_new_alert, existing_count + 1


def list_known_devices(db: Session, user_id: str) -> List[KnownDevice]:
    return (
        db.query(KnownDevice)
        .filter(KnownDevice.user_id == user_id)
        .order_by(desc(KnownDevice.last_seen_at))
        .all()
    )


def set_known_device_trust(db: Session, user_id: str, device_id: str, is_trusted: bool) -> Optional[KnownDevice]:
    device = (
        db.query(KnownDevice)
        .filter(KnownDevice.id == device_id, KnownDevice.user_id == user_id)
        .first()
    )
    if not device:
        return None
    device.is_trusted = bool(is_trusted)
    db.commit()
    db.refresh(device)
    return device


def revoke_known_device(db: Session, user_id: str, device_id: str) -> bool:
    device = (
        db.query(KnownDevice)
        .filter(KnownDevice.id == device_id, KnownDevice.user_id == user_id)
        .first()
    )
    if not device:
        return False
    db.delete(device)
    db.commit()
    return True


def get_known_devices_summary(db: Session, limit: int = 8) -> dict:
    total = db.query(KnownDevice).count()
    trusted = db.query(KnownDevice).filter(KnownDevice.is_trusted == True).count()
    recent = (
        db.query(KnownDevice)
        .order_by(desc(KnownDevice.last_seen_at))
        .limit(limit)
        .all()
    )
    return {
        "total_devices": total,
        "trusted_devices": trusted,
        "untrusted_devices": max(0, total - trusted),
        "recent_devices": [
            {
                "id": d.id,
                "device_name": d.device_name,
                "device_fingerprint": d.device_fingerprint[:14] + "...",
                "tls_fingerprint": d.tls_fingerprint,
                "ip_address": d.ip_address,
                "is_trusted": bool(d.is_trusted),
                "login_count": int(d.login_count or 1),
                "last_seen_at": d.last_seen_at.isoformat() if d.last_seen_at else None,
            }
            for d in recent
        ],
    }


# --- ThetaWise Video Engine Repository (VideoJobs / VideoLessons / VideoAssets) ---

def create_video_job(
    db: Session,
    user_id: str,
    request_json: str,
    job_id: Optional[str] = None,
) -> VideoJob:
    kwargs = {
        "user_id": user_id,
        "status": "queued",
        "progress": 0.0,
        "stage_message": "Queued for video generation",
        "request_json": request_json,
    }
    if job_id:
        kwargs["id"] = job_id
    job = VideoJob(**kwargs)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_video_job(db: Session, job_id: str, user_id: Optional[str] = None) -> Optional[VideoJob]:
    q = db.query(VideoJob).filter(VideoJob.id == job_id)
    if user_id is not None:
        q = q.filter(VideoJob.user_id == user_id)
    return q.first()


def list_user_video_jobs(db: Session, user_id: str, limit: int = 30) -> List[VideoJob]:
    return (
        db.query(VideoJob)
        .filter(VideoJob.user_id == user_id)
        .order_by(desc(VideoJob.created_at))
        .limit(limit)
        .all()
    )


def count_user_video_jobs_since(db: Session, user_id: str, since: datetime) -> int:
    return (
        db.query(VideoJob)
        .filter(VideoJob.user_id == user_id, VideoJob.created_at >= since)
        .count()
    )


def update_video_job(
    db: Session,
    job_id: str,
    status: Optional[str] = None,
    progress: Optional[float] = None,
    stage_message: Optional[str] = None,
    checkpoint_json: Optional[str] = None,
    error: Optional[str] = None,
    retry_count: Optional[int] = None,
    clear_error: bool = False,
) -> Optional[VideoJob]:
    job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
    if not job:
        return None
    if status is not None:
        job.status = status
    if progress is not None:
        job.progress = max(0.0, min(100.0, float(progress)))
    if stage_message is not None:
        job.stage_message = stage_message[:250]
    if checkpoint_json is not None:
        job.checkpoint_json = checkpoint_json
    if error is not None:
        job.error = error
    if clear_error:
        job.error = None
    if retry_count is not None:
        job.retry_count = int(retry_count)
    job.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(job)
    return job


def list_recoverable_video_jobs(db: Session) -> List[VideoJob]:
    active_states = ("queued", "solving", "planning", "rendering_math", "rendering_motion", "generating_audio", "synchronizing", "composing")
    return db.query(VideoJob).filter(VideoJob.status.in_(active_states)).order_by(VideoJob.created_at).all()


def delete_video_job(db: Session, job_id: str, user_id: str) -> bool:
    job = get_video_job(db, job_id, user_id=user_id)
    if not job:
        return False
    db.delete(job)
    db.commit()
    return True


def upsert_video_lesson(
    db: Session,
    job_id: str,
    language: str = "en",
    video_format: str = "landscape",
    explanation_level: str = "intermediate",
    solution_json: Optional[str] = None,
    lesson_json: Optional[str] = None,
    scene_script_json: Optional[str] = None,
    duration: float = 0.0,
) -> VideoLesson:
    lesson = db.query(VideoLesson).filter(VideoLesson.job_id == job_id).first()
    if lesson is None:
        lesson = VideoLesson(
            job_id=job_id,
            language=language,
            format=video_format,
            explanation_level=explanation_level,
            solution_json=solution_json,
            lesson_json=lesson_json,
            scene_script_json=scene_script_json,
            duration=duration,
        )
        db.add(lesson)
    else:
        lesson.language = language
        lesson.format = video_format
        lesson.explanation_level = explanation_level
        if solution_json is not None:
            lesson.solution_json = solution_json
        if lesson_json is not None:
            lesson.lesson_json = lesson_json
        if scene_script_json is not None:
            lesson.scene_script_json = scene_script_json
        if duration > 0:
            lesson.duration = duration
    db.commit()
    db.refresh(lesson)
    return lesson


def get_video_lesson_by_job_id(db: Session, job_id: str) -> Optional[VideoLesson]:
    return db.query(VideoLesson).filter(VideoLesson.job_id == job_id).first()


def add_video_asset(
    db: Session,
    lesson_id: str,
    asset_type: str,
    storage_path: str,
    duration: float = 0.0,
    file_size_bytes: int = 0,
) -> VideoAsset:
    # Replace existing asset of same type+path if re-running a stage
    existing = (
        db.query(VideoAsset)
        .filter(VideoAsset.lesson_id == lesson_id, VideoAsset.asset_type == asset_type, VideoAsset.storage_path == storage_path)
        .first()
    )
    if existing:
        existing.duration = duration
        existing.file_size_bytes = file_size_bytes
        db.commit()
        db.refresh(existing)
        return existing
    asset = VideoAsset(
        lesson_id=lesson_id,
        asset_type=asset_type,
        storage_path=storage_path,
        duration=duration,
        file_size_bytes=file_size_bytes,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


def list_lesson_assets(db: Session, lesson_id: str, asset_type: Optional[str] = None) -> List[VideoAsset]:
    q = db.query(VideoAsset).filter(VideoAsset.lesson_id == lesson_id)
    if asset_type:
        q = q.filter(VideoAsset.asset_type == asset_type)
    return q.order_by(VideoAsset.created_at).all()




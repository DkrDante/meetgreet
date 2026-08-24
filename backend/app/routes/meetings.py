from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Meeting
from app.schemas import MeetingListItem, MeetingDetail, UploadResponse
from app.storage import validate_upload, save_upload, UploadValidationError
from app.services.pipeline import run_pipeline

router = APIRouter(prefix="/meetings", tags=["meetings"])


@router.post("", response_model=UploadResponse, status_code=201)
async def upload_meeting(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    contents = await file.read()
    try:
        validate_upload(file.filename or "", len(contents))
    except UploadValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    meeting = Meeting(filename=file.filename or "unknown", audio_path="", status="uploaded")
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    import io

    audio_path = save_upload(io.BytesIO(contents), file.filename or "", meeting.id)
    meeting.audio_path = str(audio_path)
    db.commit()

    background_tasks.add_task(run_pipeline, meeting.id)
    return UploadResponse(id=meeting.id, status=meeting.status)


@router.get("", response_model=list[MeetingListItem])
def list_meetings(db: Session = Depends(get_db)):
    return db.query(Meeting).order_by(Meeting.created_at.desc()).all()


@router.get("/{meeting_id}", response_model=MeetingDetail)
def get_meeting(meeting_id: str, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@router.delete("/{meeting_id}", status_code=204)
def delete_meeting(meeting_id: str, db: Session = Depends(get_db)):
    meeting = db.get(Meeting, meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found")
    if meeting.audio_path:
        Path(meeting.audio_path).unlink(missing_ok=True)
    db.delete(meeting)
    db.commit()
    return None

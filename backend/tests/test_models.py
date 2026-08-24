from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models import Meeting


def test_meeting_round_trip(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    db = Session()
    meeting = Meeting(filename="standup.mp3", audio_path="/tmp/standup.mp3")
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    assert meeting.id
    assert meeting.status == "uploaded"
    assert meeting.created_at is not None

    fetched = db.get(Meeting, meeting.id)
    assert fetched.filename == "standup.mp3"
    db.close()

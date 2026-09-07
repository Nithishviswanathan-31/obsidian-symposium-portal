from datetime import datetime

from pydantic import StrictBool

from app.models.document import MutableDocument


class AttendanceDocument(MutableDocument):
    event_participation_id:str; participant_id:str; event_id:str; team_id:str|None=None
    checked_in:StrictBool=False; checked_in_at:datetime|None=None; checked_out:StrictBool=False; checked_out_at:datetime|None=None
class NotificationDocument(MutableDocument):
    notification_type:str; title:str; message:str; event_id:str|None=None
class NotificationRecipientDocument(MutableDocument):
    notification_id:str; user_id:str; read:StrictBool=False; read_at:datetime|None=None

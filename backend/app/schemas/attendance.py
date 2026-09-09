from datetime import datetime

from pydantic import BaseModel


class AttendanceResponse(BaseModel):
 id:str;event_participation_id:str;participant_id:str;event_id:str;event_code:str|None=None;event_name:str|None=None;team_id:str|None;team_name:str|None=None;checked_in:bool;checked_in_at:datetime|None;checked_out:bool;checked_out_at:datetime|None
class AttendanceActionInput(BaseModel): event_participation_id:str
class NotificationCreateInput(BaseModel): notification_type:str;title:str;message:str;recipient_user_ids:list[str];event_id:str|None=None;dedupe_key:str|None=None
class NotificationResponse(BaseModel): id:str;notification_type:str;title:str;message:str;event_id:str|None;event_name:str|None=None;read:bool;read_at:datetime|None;created_at:datetime

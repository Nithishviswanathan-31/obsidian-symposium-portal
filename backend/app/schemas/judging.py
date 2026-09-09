from datetime import datetime

from pydantic import BaseModel, Field

from app.models.judging import ScoreStatus


class JudgeProfileInput(BaseModel): display_name:str=Field(min_length=1,max_length=160); metadata:dict[str,str]={}
class JudgeProfileResponse(JudgeProfileInput): id:str; user_id:str; active:bool; created_at:datetime; updated_at:datetime; version:int
class AssignmentInput(BaseModel): judge_id:str; event_id:str
class AssignmentResponse(BaseModel): id:str; judge_id:str; event_id:str; event_code:str|None=None; event_name:str|None=None; is_active:bool; created_at:datetime; updated_at:datetime; version:int
class CriteriaInput(BaseModel): title:str; items:list[dict]=Field(min_length=1)
class CriteriaResponse(CriteriaInput): id:str; event_id:str; criteria_version:int; is_active:bool; created_at:datetime; updated_at:datetime; version:int
class ScoreInput(BaseModel): scores:dict[str,int]; notes:str|None=None
class ScoreResponse(BaseModel): id:str; judge_id:str; event_participation_id:str; event_id:str; criteria_version:int; scores:dict[str,int]; total_score:int; notes:str|None; status:ScoreStatus; submitted_at:datetime|None

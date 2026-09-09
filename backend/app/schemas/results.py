from datetime import datetime

from pydantic import BaseModel

from app.models.results import CertificateStatus, ResultStatus


class ResultResponse(BaseModel):
 id:str;event_id:str;event_code:str|None=None;event_name:str|None=None;event_participation_id:str;participant_id:str;team_id:str|None;team_name:str|None=None;score:int;rank:int;status:ResultStatus;finalized_at:datetime|None;published_at:datetime|None
class TieResponse(BaseModel): id:str;event_id:str;result_ids:list[str];tie_rank:int;state:str
class CertificateResponse(BaseModel):
 id:str;certificate_identifier:str;participant_id:str;event_id:str;event_code:str|None=None;event_name:str|None=None;result_id:str|None;certificate_type:str;rank:int|None;status:CertificateStatus;is_published:bool;issued_at:datetime
class CertificateCreateInput(BaseModel): result_id:str;certificate_type:str="WINNER"

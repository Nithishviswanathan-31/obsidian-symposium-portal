from datetime import datetime
from enum import StrEnum

from pydantic import Field, StrictBool, StrictInt

from app.models.document import MutableDocument


class ResultStatus(StrEnum): AGGREGATED="AGGREGATED"; FINALIZED="FINALIZED"; PUBLISHED="PUBLISHED"
class CertificateStatus(StrEnum): CREATED="CREATED"; PUBLISHED="PUBLISHED"
class ResultDocument(MutableDocument):
    event_id:str; event_participation_id:str; participant_id:str; team_id:str|None=None
    score:StrictInt=Field(ge=0); rank:StrictInt=Field(ge=1); status:ResultStatus=ResultStatus.AGGREGATED
    score_snapshot:dict[str,object]=Field(default_factory=dict); finalized_at:datetime|None=None; published_at:datetime|None=None
class ResultTieDocument(MutableDocument):
    event_id:str; result_ids:list[str]; tie_rank:StrictInt=Field(ge=1); state:str="ACTIVE"
class CertificateDocument(MutableDocument):
    certificate_identifier:str; participant_id:str; event_id:str; result_id:str|None=None
    certificate_type:str; rank:StrictInt|None=None; status:CertificateStatus=CertificateStatus.CREATED
    is_published:StrictBool=False; issued_at:datetime

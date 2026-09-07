from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class DashboardResponse(BaseModel): model_config={"extra":"allow"}
class AnnouncementInput(BaseModel): title:str;message:str;is_published:bool=False


class JudgeAccountInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=160)
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Full name is required")
        return value

from datetime import datetime

from pydantic import BaseModel, EmailStr


class MemberAdd(BaseModel):
    email: EmailStr


class MemberOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    member_since: datetime

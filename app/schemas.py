from pydantic import BaseModel
from typing import List, Optional

class RegisterRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    retrieved_docs: List[dict]
    chat_history_used: Optional[str]


class FeedbackRequest(BaseModel):
    question: str
    answer: str
    rating: float
    doc_ids: Optional[List[int]] = []

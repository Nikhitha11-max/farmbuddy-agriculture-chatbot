from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Content = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]

class HistoryMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: Content

class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: Literal["auto", "en", "te", "hi"] = "en"
    message: Question
    history: list[HistoryMessage] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_history(self):
        if len(self.history) % 2 or any(item.role != ("user" if i % 2 == 0 else "assistant") for i, item in enumerate(self.history)):
            raise ValueError("History must contain completed user and assistant pairs.")
        if sum(len(item.content) for item in self.history) > 24000:
            raise ValueError("History is too large.")
        return self

class ChatResponse(BaseModel):
    response: str
    language: Literal["en", "te", "hi"] = "en"

from datetime import datetime
from typing import Annotated, Callable, Literal, Protocol
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonBlank = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)]
Route = Literal["KNOWLEDGE", "SUPPORT", "HYBRID", "BLOCKED"]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: Annotated[NonBlank, Field(max_length=8000)]
    user_id: Annotated[NonBlank, Field(max_length=128)]


class Source(BaseModel):
    url: str
    title: str
    retrieved_at: datetime | None = None


class Evidence(BaseModel):
    text: str
    source: Source


class Handoff(BaseModel):
    required: bool = False
    reason: str | None = None
    next_step: str | None = None


class ChatResponse(BaseModel):
    request_id: str
    answer: str
    language: str
    route: Route
    sources: list[Source] = Field(default_factory=list)
    handoff: Handoff = Field(default_factory=Handoff)


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    request_id: str
    error: ErrorDetail
    language: str


class ProcessingUnavailable(Exception):
    """A required processing dependency did not complete safely."""


class Model(Protocol):
    def structured(self, instruction: str, payload: dict, schema: type[BaseModel]) -> BaseModel: ...
    def generate(self, instruction: str, payload: dict) -> str: ...


class Embeddings(Protocol):
    identity: str
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class Retriever(Protocol):
    def retrieve(self, query: str) -> list[Evidence]: ...


class Search(Protocol):
    def search(self, query: str) -> list[dict]: ...


Clock = Callable[[], datetime]


class ChatService(Protocol):
    def chat(self, request: ChatRequest, request_id: str) -> ChatResponse: ...

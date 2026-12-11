from contextlib import asynccontextmanager
import json
import logging
from time import monotonic
from uuid import uuid4
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.contracts import ChatRequest, ChatResponse, ChatService, ProcessingUnavailable, ErrorResponse
from app.language import detect_language, localized
from app.metrics import Metrics
from app.observability import configure_trace_logger

trace = configure_trace_logger()


def create_app(service: ChatService | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application):
        if service is None:
            from app.bootstrap import build_service
            application.state.service = build_service()
        else:
            application.state.service = service
        yield

    application = FastAPI(title="Getnet Multi-Agent Support", lifespan=lifespan)
    application.state.metrics = Metrics()
    configure_trace_logger()
    # Injected services are used by the in-process test harness, whose caplog
    # handler intentionally observes records through the logging hierarchy.
    # The production app (service=None) keeps propagation disabled.
    trace.propagate = service is not None
    trace.addHandler(application.state.metrics.handler)
    if service is not None:
        application.state.service = service

    @application.middleware("http")
    async def request_identifier(request: Request, call_next):
        request.state.request_id = str(uuid4())
        infrastructure_probe = request.url.path in {"/health", "/metrics"}
        if not infrastructure_probe:
            application.state.metrics.start_request(request.state.request_id)
        started = monotonic()
        response = None
        try:
            response = await call_next(request)
            return response
        finally:
            if response is not None:
                if not infrastructure_probe:
                    trace.info(json.dumps({
                        'event': 'request', 'request_id': request.state.request_id,
                        'route': getattr(request.state, 'route', 'UNKNOWN'),
                        'handoff': getattr(request.state, 'handoff', False),
                        'status_code': response.status_code,
                        'latency_ms': round((monotonic() - started) * 1000, 2),
                    }))
                response.headers["X-Request-ID"] = request.state.request_id

    def error(request, status, code, language):
        model = getattr(getattr(application.state, "service", None), "model", None)
        return JSONResponse(status_code=status, content={
            "request_id": request.state.request_id,
            "error": {"code": code, "message": localized(code, language, model)},
            "language": language,
        })

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc):
        body = exc.body if isinstance(exc.body, dict) else {}
        return error(request, 422, "invalid", detect_language(body.get("message", "")))

    @application.exception_handler(ProcessingUnavailable)
    async def unavailable(request: Request, exc):
        return error(request, 503, "unavailable", getattr(request.state, "language", "pt"))

    @application.get("/health")
    def health():
        return {"status": "ok"}

    @application.get("/metrics")
    def metrics():
        return application.state.metrics.snapshot()

    @application.post("/chat", response_model=ChatResponse,
                      responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
    def chat(body: ChatRequest, request: Request):
        request.state.language = detect_language(body.message)
        result = application.state.service.chat(body, request.state.request_id)
        request.state.route = result.route
        request.state.handoff = result.handoff.required
        return result

    return application


app = create_app()

from contextlib import asynccontextmanager
import json
import logging
from time import monotonic
from uuid import uuid4
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from app.contracts import ChatRequest, ChatResponse, ChatService, ProcessingUnavailable, ErrorResponse
from app.language import detect_language, localized
from app.metrics import Metrics
from app.observability import configure_trace_logger

trace = configure_trace_logger()

DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Getnet Observability</title>
  <style>
    :root { color-scheme: dark; --bg:#0b1020; --panel:#141b2d; --muted:#9aa8c7; --text:#edf2ff; --accent:#63d7c5; --track:#27324d; }
    * { box-sizing:border-box; }
    body { margin:0; min-height:100vh; background:radial-gradient(circle at top right,#1d2a4b 0,#0b1020 42%); color:var(--text); font:15px system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
    main { width:min(1100px,calc(100% - 32px)); margin:0 auto; padding:40px 0 56px; }
    header { display:flex; justify-content:space-between; align-items:end; gap:20px; margin-bottom:28px; }
    h1 { margin:0 0 6px; font-size:clamp(1.7rem,4vw,2.5rem); letter-spacing:-.04em; }
    p { margin:0; color:var(--muted); }
    #updated { font-size:.85rem; text-align:right; }
    .grid { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:14px; }
    .card, section { background:color-mix(in srgb,var(--panel) 92%,transparent); border:1px solid #263352; border-radius:14px; box-shadow:0 12px 35px #0002; }
    .card { padding:18px; min-height:112px; }
    .label { color:var(--muted); font-size:.78rem; text-transform:uppercase; letter-spacing:.08em; }
    .value { margin-top:12px; font-size:1.8rem; font-weight:700; letter-spacing:-.04em; }
    section { margin-top:18px; padding:22px; }
    h2 { font-size:1rem; margin:0 0 20px; }
    .route { display:grid; grid-template-columns:110px 1fr 48px; align-items:center; gap:14px; margin:16px 0; }
    .route-name { color:var(--muted); font-size:.9rem; }
    .track { height:10px; overflow:hidden; border-radius:999px; background:var(--track); }
    .bar { height:100%; width:0; border-radius:inherit; background:linear-gradient(90deg,var(--accent),#7295ff); transition:width .35s ease; }
    .count { text-align:right; font-variant-numeric:tabular-nums; }
    @media (max-width:760px) { .grid { grid-template-columns:repeat(2,minmax(0,1fr)); } header { align-items:start; flex-direction:column; } #updated { text-align:left; } }
    @media (max-width:430px) { .grid { grid-template-columns:1fr; } .route { grid-template-columns:90px 1fr 38px; gap:8px; } }
  </style>
</head>
<body>
  <main>
    <header><div><h1>Getnet observability</h1><p>Live service health, refreshed every 3 seconds.</p></div><div id="updated">Waiting for metrics…</div></header>
    <div class="grid">
      <div class="card"><div class="label">Total requests</div><div class="value" id="total">—</div></div>
      <div class="card"><div class="label">Handoff rate</div><div class="value" id="handoff">—</div></div>
      <div class="card"><div class="label">Avg latency ms</div><div class="value" id="average">—</div></div>
      <div class="card"><div class="label">P95 latency ms</div><div class="value" id="p95">—</div></div>
      <div class="card"><div class="label">HTTP errors</div><div class="value" id="errors">—</div></div>
    </div>
    <section><h2>Route distribution</h2>
      <div class="route"><div class="route-name">KNOWLEDGE</div><div class="track"><div class="bar" id="bar-KNOWLEDGE"></div></div><div class="count" id="count-KNOWLEDGE">0</div></div>
      <div class="route"><div class="route-name">SUPPORT</div><div class="track"><div class="bar" id="bar-SUPPORT"></div></div><div class="count" id="count-SUPPORT">0</div></div>
      <div class="route"><div class="route-name">HYBRID</div><div class="track"><div class="bar" id="bar-HYBRID"></div></div><div class="count" id="count-HYBRID">0</div></div>
      <div class="route"><div class="route-name">BLOCKED</div><div class="track"><div class="bar" id="bar-BLOCKED"></div></div><div class="count" id="count-BLOCKED">0</div></div>
    </section>
  </main>
  <script>
    const routes = ["KNOWLEDGE", "SUPPORT", "HYBRID", "BLOCKED"];
    const put = (id, value) => { document.getElementById(id).textContent = value; };
    async function refresh() {
      try {
        const data = await fetch("/metrics", { cache: "no-store" }).then(response => response.json());
        const total = Number(data.total_requests || 0);
        put("total", total);
        put("handoff", `${(Number(data.handoff_rate || 0) * 100).toFixed(1)}%`);
        put("average", Number(data.latency_ms?.average || 0).toFixed(2));
        put("p95", Number(data.latency_ms?.p95 || 0).toFixed(2));
        put("errors", Object.values(data.errors || {}).reduce((sum, value) => sum + Number(value), 0));
        routes.forEach(route => {
          const count = Number(data.routes?.[route] || 0);
          put(`count-${route}`, count);
          document.getElementById(`bar-${route}`).style.width = `${total ? (count / total) * 100 : 0}%`;
        });
        put("updated", `Updated ${new Date().toLocaleTimeString()}`);
      } catch (error) { put("updated", "Metrics unavailable — retrying…"); }
    }
    refresh();
    setInterval(refresh, 3000);
  </script>
</body>
</html>"""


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
        infrastructure_probe = request.url.path in {"/health", "/metrics", "/dashboard"}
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

    @application.get("/dashboard", response_class=HTMLResponse)
    def dashboard():
        return HTMLResponse(DASHBOARD_HTML)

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

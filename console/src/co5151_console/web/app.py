"""The FastAPI application: one HTML page per route, rendered with Jinja2 from `templates/`."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ..container import Container
from ..ports import BackendError
from ..services.traces import overview
from . import auth, evaluation, prompts, question_sets, sessions, students, traces
from .render import render

HERE = Path(__file__).parent
# The features: (path, name, icon, what it does). The sidebar and the cards of the home page list them.
FEATURES: list[tuple[str, str, str, str]] = [
    ("/sessions", "Sessions", "chat", "Các hội thoại; mở một session để xem các lượt hỏi–đáp và trace từng lượt."),
    ("/traces", "Traces", "flow",
     "Câu trả lời gần đây; mở một trace để xem graph đường đi qua Planner, MCP, Advisor, Verifier."),
    ("/prompts", "Prompts", "edit", "Sửa prompt của Advisor, Router, Verifier; lưu là lượt chat sau dùng ngay."),
    ("/eval", "Đánh giá", "check", "Chạy một bộ câu hỏi qua backend, chấm điểm từng câu và tổng, link sang trace."),
    ("/question-sets", "Bộ câu hỏi", "list", "Tạo, sửa bộ câu hỏi đánh giá; nhập bộ mặc định 24 câu."),
    ("/students", "Hồ sơ demo", "user",
     "Hồ sơ từng tài khoản demo (Student Record MCP trả về): xem câu hỏi test đang hỏi trên dữ liệu nào."),
]  # fmt: skip
NAV: list[tuple[str, str, str]] = [("/", "Tổng quan", "home")] + [(p, n, i) for p, n, i, _ in FEATURES]
RECENT = 100  # answers the home page summarises


def create_app(container: Container) -> FastAPI:
    app = FastAPI(title="CO5151 G3 console", docs_url=None, redoc_url=None, root_path=container.settings.root_path)
    app.state.container = container
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.globals.update(nav=NAV, base=container.settings.root_path)
    app.state.templates = templates
    auth.install(app, auth.Sessions(container.settings.username, container.settings.password))
    for module in (traces, sessions, prompts, question_sets, evaluation, students):
        app.include_router(module.router)

    @app.get("/")
    def home(request: Request):
        rows, error = [], None
        try:
            rows = container.traces.recent(None, RECENT)
        except BackendError as e:
            error = str(e)
        return render(request, "home.html", features=FEATURES, stats=overview(rows), recent=rows[:8], error=error)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app

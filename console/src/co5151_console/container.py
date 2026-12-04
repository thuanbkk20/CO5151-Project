"""Composition root: the only module that picks the adapters behind each port of the console."""

from dataclasses import dataclass

from co5151_eval.cli import git_commit

from .adapters.backend_agent import HttpAnswerAgent, HttpStudentRecords
from .adapters.backend_http import HttpBackendAdmin
from .adapters.sqlite_store import SqliteStore
from .config import Settings
from .ports import AnswerAgent, BackendAdmin, StudentRecords
from .services.evaluation import Evaluation
from .services.prompts import PromptEditor
from .services.question_sets import ConversationSets, QuestionSets
from .services.sessions import SessionBrowser
from .services.students import StudentProfiles
from .services.traces import TraceBrowser


@dataclass
class Container:
    settings: Settings
    traces: TraceBrowser
    sessions: SessionBrowser
    question_sets: QuestionSets
    conversation_sets: ConversationSets
    evaluation: Evaluation
    prompts: PromptEditor
    students: StudentProfiles


def build_container(
    settings: Settings,
    *,
    admin: BackendAdmin | None = None,
    agent: AnswerAgent | None = None,
    records: StudentRecords | None = None,
    background=None,
) -> Container:
    """`admin`, `agent`, `records`, `background`: for tests, instead of the backend over HTTP and a thread per run."""
    admin = admin or HttpBackendAdmin(settings.backend_url, settings.admin_token)
    agent = agent or HttpAnswerAgent(settings.backend_url, settings.eval_password)
    records = records or HttpStudentRecords(settings.backend_url, settings.eval_password)
    store = SqliteStore(settings.database)
    store.interrupt_running()  # a run cannot survive a restart of the console
    evaluation = Evaluation(store, store, agent, **({"background": background} if background else {}),
                            conversation_sets=store, agent_config={"backend_url": settings.backend_url},
                            code_version=git_commit)  # fmt: skip
    return Container(settings=settings, traces=TraceBrowser(admin), sessions=SessionBrowser(admin),
                     question_sets=QuestionSets(store), conversation_sets=ConversationSets(store),
                     evaluation=evaluation,
                     prompts=PromptEditor(admin), students=StudentProfiles(records, store))  # fmt: skip

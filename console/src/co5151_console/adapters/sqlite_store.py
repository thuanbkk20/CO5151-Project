"""The console's own data in one SQLite file (Python's sqlite3): question sets and their tasks, conversation sets,
evaluation runs and their results.

Tables are only ever added (CREATE TABLE IF NOT EXISTS), never altered: a deployed console keeps its file.

A connection per call: the pages run in FastAPI's thread pool and evaluation runs in a background thread.
"""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from co5151_eval.conversation_runner import TurnRecord
from co5151_eval.conversations import Conversation
from co5151_eval.runner import Record
from co5151_eval.tasks import Task

from ..models import (
    ConversationSet,
    ConversationSetSummary,
    InvalidInput,
    QuestionSet,
    QuestionSetSummary,
    Run,
    RunResult,
    TurnResult,
    TurnReview,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS question_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    set_id INTEGER NOT NULL REFERENCES question_sets(id) ON DELETE CASCADE,
    task_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    data TEXT NOT NULL,  -- the Task as JSON
    PRIMARY KEY (set_id, task_id)
);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    set_name TEXT NOT NULL,  -- copied: the set may be edited or deleted later
    status TEXT NOT NULL,
    total INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS run_results (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    task_id TEXT NOT NULL,
    question TEXT NOT NULL,
    trace_id TEXT,
    record TEXT NOT NULL,  -- the co5151_eval Record as JSON
    PRIMARY KEY (run_id, position)
);
CREATE TABLE IF NOT EXISTS conversation_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    set_id INTEGER NOT NULL REFERENCES conversation_sets(id) ON DELETE CASCADE,
    conversation_id TEXT NOT NULL,
    position INTEGER NOT NULL,
    data TEXT NOT NULL,  -- the co5151_eval Conversation as JSON
    PRIMARY KEY (set_id, conversation_id)
);
CREATE TABLE IF NOT EXISTS conversation_runs (  -- a run of a conversation set; its row in `runs` is the run
    run_id INTEGER PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
    repeats INTEGER NOT NULL,
    commit_sha TEXT
);
CREATE TABLE IF NOT EXISTS turn_results (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    question TEXT NOT NULL,
    trace_id TEXT,
    chat_id TEXT,  -- the backend conversation
    record TEXT NOT NULL,  -- the co5151_eval TurnRecord as JSON
    PRIMARY KEY (run_id, position)
);
CREATE TABLE IF NOT EXISTS rescored_runs (  -- a conversation run that graded the answers of another again
    run_id INTEGER PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
    source_run_id INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS turn_reviews (  -- a person's grade of one turn of a conversation run
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    verdict INTEGER,  -- 1 passed, 0 failed, NULL: the machine's verdict stands (a note only)
    note TEXT NOT NULL DEFAULT '',
    corrected_answer TEXT NOT NULL DEFAULT '',
    reviewer TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_id, position)
);
"""
RUN_COLUMNS = (
    "SELECT r.*, c.repeats, c.commit_sha, c.run_id IS NOT NULL AS conversational, s.source_run_id, "
    "(SELECT COUNT(*) FROM run_results x WHERE x.run_id = r.id) "
    "+ (SELECT COUNT(*) FROM turn_results t WHERE t.run_id = r.id) AS done "
    "FROM runs r LEFT JOIN conversation_runs c ON c.run_id = r.id LEFT JOIN rescored_runs s ON s.run_id = r.id"
)


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class SqliteStore:
    def __init__(self, path: Path):
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self._path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:  # commit, or roll back on an exception
                yield db
        finally:
            db.close()

    # Question sets -------------------------------------------------------------------------------------------

    def list_sets(self) -> list[QuestionSetSummary]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT s.id, s.name, s.created_at, COUNT(q.task_id) AS size FROM question_sets s "
                "LEFT JOIN questions q ON q.set_id = s.id GROUP BY s.id ORDER BY s.id DESC"
            ).fetchall()
        return [QuestionSetSummary(r["id"], r["name"], r["size"], r["created_at"]) for r in rows]

    def get_set(self, set_id: int) -> QuestionSet | None:
        with self._connect() as db:
            row = db.execute("SELECT id, name, created_at FROM question_sets WHERE id = ?", (set_id,)).fetchone()
            if row is None:
                return None
            data = db.execute("SELECT data FROM questions WHERE set_id = ? ORDER BY position", (set_id,)).fetchall()
        return QuestionSet(row["id"], row["name"], row["created_at"], [Task.model_validate_json(d[0]) for d in data])

    def create_set(self, name: str, tasks: list[Task] = ()) -> int:
        try:
            with self._connect() as db:
                set_id = db.execute("INSERT INTO question_sets (name, created_at) VALUES (?, ?)",
                                    (name, now())).lastrowid  # fmt: skip
                for position, task in enumerate(tasks):
                    db.execute("INSERT INTO questions VALUES (?, ?, ?, ?)",
                               (set_id, task.id, position, task.model_dump_json()))  # fmt: skip
        except sqlite3.IntegrityError as e:
            raise InvalidInput(f"Đã có bộ câu hỏi tên “{name}”.") from e
        return set_id

    def delete_set(self, set_id: int) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM question_sets WHERE id = ?", (set_id,))

    def save_task(self, set_id: int, task: Task) -> None:
        with self._connect() as db:
            row = db.execute("SELECT position FROM questions WHERE set_id = ? AND task_id = ?",
                             (set_id, task.id)).fetchone()  # fmt: skip
            if row is None:  # new: at the end
                position = db.execute("SELECT COALESCE(MAX(position) + 1, 0) FROM questions WHERE set_id = ?",
                                      (set_id,)).fetchone()[0]  # fmt: skip
            else:
                position = row[0]
            db.execute("INSERT OR REPLACE INTO questions VALUES (?, ?, ?, ?)",
                       (set_id, task.id, position, task.model_dump_json()))  # fmt: skip

    def delete_task(self, set_id: int, task_id: str) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM questions WHERE set_id = ? AND task_id = ?", (set_id, task_id))

    # Conversation sets ---------------------------------------------------------------------------------------

    def list_conversation_sets(self) -> list[ConversationSetSummary]:
        with self._connect() as db:
            sets = db.execute("SELECT id, name, created_at FROM conversation_sets ORDER BY id DESC").fetchall()
            out = []
            for r in sets:
                data = db.execute("SELECT data FROM conversations WHERE set_id = ?", (r["id"],)).fetchall()
                turns = sum(len(json.loads(d[0])["turns"]) for d in data)
                out.append(ConversationSetSummary(r["id"], r["name"], len(data), turns, r["created_at"]))
        return out

    def get_conversation_set(self, set_id: int) -> ConversationSet | None:
        with self._connect() as db:
            row = db.execute("SELECT id, name, created_at FROM conversation_sets WHERE id = ?", (set_id,)).fetchone()
            if row is None:
                return None
            data = db.execute("SELECT data FROM conversations WHERE set_id = ? ORDER BY position",
                              (set_id,)).fetchall()  # fmt: skip
        return ConversationSet(row["id"], row["name"], row["created_at"],
                               [Conversation.model_validate_json(d[0]) for d in data])  # fmt: skip

    def create_conversation_set(self, name: str, conversations: list[Conversation]) -> int:
        try:
            with self._connect() as db:
                set_id = db.execute("INSERT INTO conversation_sets (name, created_at) VALUES (?, ?)",
                                    (name, now())).lastrowid  # fmt: skip
                for position, conv in enumerate(conversations):
                    db.execute("INSERT INTO conversations VALUES (?, ?, ?, ?)",
                               (set_id, conv.id, position, conv.model_dump_json()))  # fmt: skip
        except sqlite3.IntegrityError as e:
            raise InvalidInput(f"Đã có bộ hội thoại tên “{name}”.") from e
        return set_id

    def delete_conversation_set(self, set_id: int) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM conversation_sets WHERE id = ?", (set_id,))

    def replace_conversations(self, set_id: int, conversations: list[Conversation]) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM conversations WHERE set_id = ?", (set_id,))
            for position, conv in enumerate(conversations):
                db.execute("INSERT INTO conversations VALUES (?, ?, ?, ?)",
                           (set_id, conv.id, position, conv.model_dump_json()))  # fmt: skip

    # Evaluation runs -----------------------------------------------------------------------------------------

    def create_run(self, set_name: str, total: int) -> int:
        with self._connect() as db:
            return db.execute("INSERT INTO runs (set_name, status, total, created_at) VALUES (?, 'running', ?, ?)",
                              (set_name, total, now())).lastrowid  # fmt: skip

    def add_result(self, run_id: int, task_id: str, question: str, trace_id: str | None, record: Record) -> None:
        with self._connect() as db:
            position = db.execute("SELECT COUNT(*) FROM run_results WHERE run_id = ?", (run_id,)).fetchone()[0]
            data = json.dumps(asdict(record), ensure_ascii=False)
            db.execute("INSERT INTO run_results VALUES (?, ?, ?, ?, ?, ?)",
                       (run_id, position, task_id, question, trace_id, data))  # fmt: skip

    def create_conversation_run(self, set_name: str, total: int, repeats: int, commit: str | None) -> int:
        with self._connect() as db:
            run_id = db.execute("INSERT INTO runs (set_name, status, total, created_at) VALUES (?, 'running', ?, ?)",
                                (set_name, total, now())).lastrowid  # fmt: skip
            db.execute("INSERT INTO conversation_runs VALUES (?, ?, ?)", (run_id, repeats, commit))
        return run_id

    def add_turn_result(self, run_id: int, result: TurnResult) -> None:
        with self._connect() as db:
            position = db.execute("SELECT COUNT(*) FROM turn_results WHERE run_id = ?", (run_id,)).fetchone()[0]
            _insert_turn(db, run_id, position, result)

    def turn_results(self, run_id: int) -> list[TurnResult]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM turn_results WHERE run_id = ? ORDER BY position", (run_id,)).fetchall()
        return [TurnResult(r["question"], r["trace_id"], r["chat_id"], TurnRecord(**json.loads(r["record"])),
                           r["position"]) for r in rows]  # fmt: skip

    def create_rescored_run(self, source: Run, results: list[TurnResult]) -> int:
        with self._connect() as db:
            run_id = db.execute(
                "INSERT INTO runs (set_name, status, total, created_at, finished_at) VALUES (?, 'done', ?, ?, ?)",
                (source.set_name, len(results), now(), now()),
            ).lastrowid
            db.execute("INSERT INTO conversation_runs VALUES (?, ?, ?)", (run_id, source.repeats, source.commit))
            db.execute("INSERT INTO rescored_runs VALUES (?, ?)", (run_id, source.id))
            for result in results:
                _insert_turn(db, run_id, result.position, result)
            db.execute("INSERT INTO turn_reviews SELECT ?, position, verdict, note, corrected_answer, reviewer, "
                       "updated_at FROM turn_reviews WHERE run_id = ?", (run_id, source.id))  # fmt: skip
        return run_id

    def reviews(self, run_id: int) -> dict[int, TurnReview]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM turn_reviews WHERE run_id = ?", (run_id,)).fetchall()
        return {r["position"]: _review(r) for r in rows}

    def save_review(self, review: TurnReview) -> None:
        verdict = None if review.verdict is None else int(review.verdict)
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO turn_reviews VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (review.run_id, review.position, verdict, review.note, review.corrected_answer,
                        review.reviewer, review.updated_at or now()))  # fmt: skip

    def delete_review(self, run_id: int, position: int) -> None:
        with self._connect() as db:
            db.execute("DELETE FROM turn_reviews WHERE run_id = ? AND position = ?", (run_id, position))

    def finish_run(self, run_id: int, status: str, error: str | None = None) -> None:
        with self._connect() as db:
            db.execute("UPDATE runs SET status = ?, error = ?, finished_at = ? WHERE id = ?",
                       (status, error, now(), run_id))  # fmt: skip

    def interrupt_running(self) -> None:
        with self._connect() as db:
            db.execute("UPDATE runs SET status = 'interrupted', finished_at = ? WHERE status = 'running'", (now(),))

    def list_runs(self) -> list[Run]:
        with self._connect() as db:
            return [_run(r) for r in db.execute(f"{RUN_COLUMNS} ORDER BY r.id DESC").fetchall()]

    def get_run(self, run_id: int) -> Run | None:
        with self._connect() as db:
            row = db.execute(f"{RUN_COLUMNS} WHERE r.id = ?", (run_id,)).fetchone()
        return _run(row) if row else None

    def results(self, run_id: int) -> list[RunResult]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM run_results WHERE run_id = ? ORDER BY position", (run_id,)).fetchall()
        return [RunResult(r["task_id"], r["question"], r["trace_id"], Record(**json.loads(r["record"]))) for r in rows]


def _insert_turn(db: sqlite3.Connection, run_id: int, position: int, result: TurnResult) -> None:
    data = json.dumps(asdict(result.record), ensure_ascii=False)
    db.execute("INSERT INTO turn_results VALUES (?, ?, ?, ?, ?, ?)",
               (run_id, position, result.question, result.trace_id, result.chat_id, data))  # fmt: skip


def _review(row: sqlite3.Row) -> TurnReview:
    verdict = None if row["verdict"] is None else bool(row["verdict"])
    return TurnReview(row["run_id"], row["position"], verdict, row["note"], row["corrected_answer"], row["reviewer"],
                      row["updated_at"])  # fmt: skip


def _run(row: sqlite3.Row) -> Run:
    return Run(id=row["id"], set_name=row["set_name"], status=row["status"], total=row["total"], done=row["done"],
               created_at=row["created_at"], finished_at=row["finished_at"], error=row["error"],
               kind="conversations" if row["conversational"] else "tasks", repeats=row["repeats"] or 1,
               commit=row["commit_sha"], rescored_from=row["source_run_id"])  # fmt: skip

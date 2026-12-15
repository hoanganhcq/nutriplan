"""Run one request at a time with durable, bounded local history."""

import json
import logging
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from threading import Event
from uuid import uuid4

from app.testing.execution import diagnostic, execute
from app.testing.registry import NODES, TARGETS

logger = logging.getLogger(__name__)
HISTORY_LIMIT = 30
STALE_SECONDS = 45
RUN_EVENTS = {
    "Đã nhận lượt kiểm thử.",
    "Lượt chạy bị gián đoạn trước khi có kết quả đầy đủ.",
    "Đã kết thúc lượt kiểm thử.",
}


class RunBusy(Exception):
    pass


def overall_status(results):
    statuses = {result["status"] for result in results}
    if "failed" in statuses:
        return "failed"
    if "running" in statuses:
        return "running"
    if statuses == {"passed"}:
        return "passed"
    if statuses & {"passed", "warning"}:
        return "warning"
    if "blocked" in statuses:
        return "blocked"
    if "skipped" in statuses:
        return "skipped"
    return "not_run"


def _visible_run(data):
    run = json.loads(data)
    if run["target"] not in TARGETS:
        return None
    if run["results"].keys() <= NODES.keys():
        return run
    results = {key: value for key, value in run["results"].items() if key in NODES}
    visible_events = RUN_EVENTS | {
        message
        for key, result in results.items()
        for message in (
            f"Đang chạy {NODES[key].title_vi}.",
            f"{NODES[key].title_vi} · {result['status']}.",
        )
    }
    status = run["status"]
    if status not in {"running", "cancelled"}:
        status = overall_status(results.values())
    return run | {
        "results": results,
        "log": [entry for entry in run["log"] if entry["message"] in visible_events],
        "status": status,
    }


class TestingRunner:
    def __init__(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "history.sqlite3"
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, created_at REAL NOT NULL, heartbeat REAL NOT NULL,
                active INTEGER NOT NULL, cancel INTEGER NOT NULL DEFAULT 0,
                data TEXT NOT NULL
            )""")
            db.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS one_active_run "
                "ON runs(active) WHERE active = 1"
            )
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="nutriplan-qa")
        self.stopping = Event()

    @contextmanager
    def _db(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    @staticmethod
    def _log(run, message):
        run["log"].append({"at": time.time(), "message": message})

    def _expire_orphans(self, db):
        row = db.execute(
            "SELECT id, data FROM runs WHERE active = 1 AND heartbeat < ?",
            (time.time() - STALE_SECONDS,),
        ).fetchone()
        if row is None:
            return
        run = json.loads(row["data"])
        run["status"] = "warning"
        run["finished_at"] = time.time()
        for result in run["results"].values():
            if result["status"] in {"not_run", "running"}:
                result.update(status="skipped", reason="Tiến trình kiểm thử đã dừng.")
        self._log(run, "Lượt chạy bị gián đoạn trước khi có kết quả đầy đủ.")
        db.execute(
            "UPDATE runs SET active = 0, data = ? WHERE id = ?",
            (json.dumps(run, ensure_ascii=False), row["id"]),
        )

    def _refresh_expired(self, db):
        if db.execute(
            "SELECT 1 FROM runs WHERE active = 1 AND heartbeat < ?",
            (time.time() - STALE_SECONDS,),
        ).fetchone():
            db.execute("BEGIN IMMEDIATE")
            self._expire_orphans(db)

    def start(self, target):
        nodes = TARGETS[target]
        run = {
            "run_id": uuid4().hex,
            "target": target,
            "status": "running",
            "started_at": time.time(),
            "finished_at": None,
            "results": {node: {"status": "not_run"} for node in nodes},
            "log": [],
        }
        self._log(run, "Đã nhận lượt kiểm thử.")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._expire_orphans(db)
            if db.execute("SELECT 1 FROM runs WHERE active = 1").fetchone():
                raise RunBusy
            db.execute(
                "INSERT INTO runs (id, created_at, heartbeat, active, data) "
                "VALUES (?, ?, ?, 1, ?)",
                (
                    run["run_id"],
                    run["started_at"],
                    time.time(),
                    json.dumps(run, ensure_ascii=False),
                ),
            )
            db.execute(
                "DELETE FROM runs WHERE id IN (SELECT id FROM runs "
                "ORDER BY created_at DESC LIMIT -1 OFFSET ?)",
                (HISTORY_LIMIT,),
            )
        self.pool.submit(self._run, run)
        return run["run_id"]

    def _save(self, run, active=True):
        with self._db() as db:
            db.execute(
                "UPDATE runs SET heartbeat = ?, active = ?, data = ? "
                "WHERE id = ? AND active = 1",
                (
                    time.time(),
                    int(active),
                    json.dumps(run, ensure_ascii=False),
                    run["run_id"],
                ),
            )

    def _cancelled(self, run_id):
        with self._db() as db:
            db.execute(
                "UPDATE runs SET heartbeat = ? WHERE id = ? AND active = 1",
                (time.time(), run_id),
            )
            row = db.execute(
                "SELECT active, cancel FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
        return (
            self.stopping.is_set()
            or not row
            or not row["active"]
            or bool(row["cancel"])
        )

    def _run(self, run):
        def cancelled():
            return self._cancelled(run["run_id"])

        try:
            for node_id in run["results"]:
                if cancelled():
                    break
                node = NODES[node_id]
                result = run["results"][node_id]
                result["status"] = "running"
                self._log(run, f"Đang chạy {node.title_vi}.")
                self._save(run)
                started = time.monotonic()
                try:
                    result.update(execute(node, cancelled))
                except PermissionError:
                    logger.warning(
                        "Testing command %s stopped: PermissionError", node_id
                    )
                    result.update(
                        status="failed",
                        **diagnostic(
                            "L2",
                            "Runner bị từ chối quyền (PermissionError).",
                            "Kiểm tra quyền ghi thư mục tạm và khởi chạy tiến trình.",
                        ),
                    )
                except Exception as exc:
                    logger.warning(
                        "Testing command %s stopped: %s", node_id, type(exc).__name__
                    )
                    result.update(
                        status="failed",
                        **diagnostic(
                            "L1",
                            f"Runner dừng với lỗi {type(exc).__name__}.",
                            "Kiểm tra dependency và lệnh đã đăng ký trong panel của ô.",
                        ),
                    )
                result["seconds"] = round(time.monotonic() - started, 3)
                self._log(run, f"{node.title_vi} · {result['status']}.")
                self._save(run)
        finally:
            was_cancelled = cancelled()
            for result in run["results"].values():
                if result["status"] in {"not_run", "running"}:
                    result.update(status="skipped", reason="Lượt kiểm thử đã dừng.")
            run["status"] = (
                "cancelled"
                if was_cancelled
                else overall_status(run["results"].values())
            )
            run["finished_at"] = time.time()
            self._log(run, "Đã kết thúc lượt kiểm thử.")
            self._save(run, active=False)

    def get(self, run_id):
        with self._db() as db:
            self._refresh_expired(db)
            row = db.execute(
                "SELECT data, cancel FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            if row is not None and (run := _visible_run(row["data"])) is not None:
                return run | {"cancel_requested": bool(row["cancel"])}
            return None

    def recent(self):
        with self._db() as db:
            self._refresh_expired(db)
            return [
                run
                for row in db.execute(
                    "SELECT data FROM runs ORDER BY created_at DESC LIMIT ?",
                    (HISTORY_LIMIT,),
                )
                if (run := _visible_run(row["data"])) is not None
            ]

    def cancel(self, run_id):
        with self._db() as db:
            return bool(
                db.execute(
                    "UPDATE runs SET cancel = 1 WHERE id = ? AND active = 1", (run_id,)
                ).rowcount
            )

    def close(self):
        self.stopping.set()
        self.pool.shutdown(wait=True)


def node_history(runs, node_id):
    return [
        run["results"][node_id]
        | {
            "run_id": run["run_id"],
            "started_at": run["started_at"],
            "target": run["target"],
        }
        for run in runs
        if node_id in run["results"] and run["results"][node_id]["status"] != "not_run"
    ]

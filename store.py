"""任务存储层：文件持久化（IaaS）与内存存储（PaaS 临时文件系统）双实现。"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any

from config import DATA_DIR, STORAGE

DEFAULT_TASKS: list[dict[str, Any]] = [
    {"id": "task-001", "title": "阅读 NIST SP 800-145，理解 IaaS / PaaS 定义", "done": True},
    {"id": "task-002", "title": "在本地运行 Web 应用并通过接口自测", "done": False},
    {"id": "task-003", "title": "在 IaaS（阿里云 ECS）上完成部署", "done": False},
    {"id": "task-004", "title": "在 PaaS（Render）上完成部署", "done": False},
]


def _clone(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [dict(task) for task in tasks]


def _normalize(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, list):
        return _clone(DEFAULT_TASKS)
    result = []
    for task in data:
        if isinstance(task, dict) and isinstance(task.get("id"), str) and isinstance(task.get("title"), str):
            result.append({"id": task["id"], "title": task["title"], "done": bool(task.get("done"))})
    return result


def _apply_patch(task: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    if isinstance(patch.get("title"), str):
        task["title"] = patch["title"]
    if isinstance(patch.get("done"), bool):
        task["done"] = patch["done"]
    return dict(task)


class MemoryStore:
    """适用于文件系统临时化的 PaaS 实例。"""

    def __init__(self) -> None:
        self._tasks = _clone(DEFAULT_TASKS)
        self._lock = threading.RLock()

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return _clone(self._tasks)

    def create(self, title: str) -> dict[str, Any]:
        task = {"id": f"task-{uuid.uuid4().hex[:8]}", "title": title, "done": False}
        with self._lock:
            self._tasks.append(task)
        return dict(task)

    def update(self, task_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            for task in self._tasks:
                if task["id"] == task_id:
                    return _apply_patch(task, patch)
        return None

    def remove(self, task_id: str) -> bool:
        with self._lock:
            for index, task in enumerate(self._tasks):
                if task["id"] == task_id:
                    self._tasks.pop(index)
                    return True
        return False


class FileStore:
    """适用于拥有持久化磁盘的 IaaS 虚拟机。"""

    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self._file = directory / "tasks.json"
        self._lock = threading.RLock()

    def _read(self) -> list[dict[str, Any]]:
        try:
            with self._file.open("r", encoding="utf-8") as handle:
                return _normalize(json.load(handle))
        except FileNotFoundError:
            return _clone(DEFAULT_TASKS)
        except (json.JSONDecodeError, OSError) as error:
            print(f"[store] failed to read tasks.json, using defaults: {error}")
            return _clone(DEFAULT_TASKS)

    def _write(self, tasks: list[dict[str, Any]]) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix="tasks-", suffix=".tmp", dir=self._directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(tasks, handle, ensure_ascii=False, indent=2)
            os.replace(temp_name, self._file)  # 原子替换
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return _clone(self._read())

    def create(self, title: str) -> dict[str, Any]:
        task = {"id": f"task-{uuid.uuid4().hex[:8]}", "title": title, "done": False}
        with self._lock:
            tasks = self._read()
            tasks.append(task)
            self._write(tasks)
        return dict(task)

    def update(self, task_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock:
            tasks = self._read()
            for task in tasks:
                if task["id"] == task_id:
                    updated = _apply_patch(task, patch)
                    self._write(tasks)
                    return updated
        return None

    def remove(self, task_id: str) -> bool:
        with self._lock:
            tasks = self._read()
            for index, task in enumerate(tasks):
                if task["id"] == task_id:
                    tasks.pop(index)
                    self._write(tasks)
                    return True
        return False


def create_store() -> MemoryStore | FileStore:
    return MemoryStore() if STORAGE == "memory" else FileStore(DATA_DIR)

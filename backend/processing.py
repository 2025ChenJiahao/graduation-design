"""Single-process job queue. Publish only complete, validated result directories."""
import logging
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, select, update

from .db import Case, Login, Setting, Store, User, audit, now, password_hash
from .schemas import Meta

logger = logging.getLogger("uvicorn.error")


def process(source, output, progress):
    from imaging import process as run
    return run(source, output, progress)


def predict(folder, weights):
    from research.inference import predict as run
    return run(folder, weights)


def check_files(folder: Path, depth: int):
    names = ["mesh.json", "cpr.png"]
    names.extend(f"{prefix}_{i}.png" for i in range(depth) for prefix in ("slice", "mask"))
    for name in names:
        path = folder / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError("影像输出不完整")


class Jobs:
    def __init__(self, store: Store):
        self.store = store
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="arterylab")

    def bootstrap(self):
        self.store.initialize()
        with self.store.session.begin() as db:
            if not db.get(Setting, "model"):
                db.add(Setting(key="model"))
            if not db.scalar(select(User.id).limit(1)):
                for role, default in [("doctor", "ArteryDemo1!"), ("admin", "ArteryAdmin1!")]:
                    prefix = f"ARTERYLAB_{role.upper()}"
                    name = os.getenv(prefix + "_USERNAME", role)
                    password = os.getenv(prefix + "_PASSWORD", default)
                    from .schemas import NewUser
                    NewUser(username=name, password=password, role=role)
                    db.add(User(username=name.strip(), password=password_hash(password), role=role))
                db.flush()
                if os.getenv("ARTERYLAB_SEED_DEMO", "1") != "0":
                    owner = db.scalar(select(User).where(User.role == "doctor"))
                    db.add(Setting(key="pending_demo", value=str(owner.id)))
            db.execute(delete(Login).where(Login.expires_at <= now()))
            interrupted = db.scalars(select(Case).where(Case.status.in_(["queued", "running"])))
            for item in interrupted:
                item.status = "failed"
                item.stage = "任务中断"
                item.error = "服务重启，分析已中断，请重试"
                audit(db, "system", "analysis.interrupted", item.id)
            pending = db.get(Setting, "pending_demo")
            if pending:
                doctor = db.get(User, int(pending.value))
        if pending:
            try:
                self.demo(doctor, seed=True)
            except Exception as exc:
                logger.warning("合成演示生成失败，下次启动重试 (%s)", type(exc).__name__)

    def demo(self, owner, seed=False):
        case_id = uuid4().hex
        folder = self.store.images / case_id
        output = folder / uuid4().hex
        folder.mkdir()
        try:
            raw = process(None, output, lambda *_: None)
            meta = Meta.model_validate({**raw, "evaluated": False, "model": None})
            if not any(b.slice == meta.center for b in meta.boxes):
                raise ValueError("缺少中心层演示框")
            check_files(output, meta.depth)
            with self.store.session.begin() as db:
                item = Case(id=case_id, owner=owner.id, name="合成演示 · 冠脉 CTA",
                            demo=True, result=output.name, status="done", progress=100,
                            stage="合成演示 · 示例标注，未进行模型评估",
                            meta=meta.model_dump(mode="json"))
                db.add(item)
                if seed:
                    db.delete(db.get(Setting, "pending_demo"))
                audit(db, owner.username, "demo.seed" if seed else "demo.create", case_id)
            return case_id
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def enqueue(self, case_id, username, model):
        try:
            self.pool.submit(self._analyze, case_id, username, model)
        except RuntimeError:
            self._failed(case_id, username, "任务队列不可用，请重试")
            raise

    def _failed(self, case_id, username, message):
        with self.store.session.begin() as db:
            item = db.get(Case, case_id)
            item.status, item.stage, item.error = "failed", "分析失败", message
            audit(db, username, "analysis.failed", f"{case_id} {message}")

    def _analyze(self, case_id, username, model):
        folder = self.store.images / case_id
        output = folder / uuid4().hex
        message = "影像处理失败，请检查原始影像和序列完整性后重试"
        last = 1

        def progress(percent, stage):
            nonlocal last
            last = max(last, min(94, int(percent * 0.94)))
            with self.store.session.begin() as db:
                db.execute(update(Case).where(Case.id == case_id)
                           .values(progress=last, stage=str(stage)[:256]))

        try:
            with self.store.session.begin() as db:
                item = db.get(Case, case_id)
                item.status, item.progress, item.stage = "running", 1, "读取影像"
                source = folder / item.source
            raw = process(source, output, progress)
            meta = Meta.model_validate({**raw, "boxes": [], "model": None, "evaluated": False})
            check_files(output, meta.depth)
            stage = "影像处理完成 · 未启用模型，未评估"
            if model:
                message = "模型推理失败，请检查已选择的本地权重后重试"
                with self.store.session.begin() as db:
                    db.execute(update(Case).where(Case.id == case_id)
                               .values(progress=95, stage="YOLO 斑块检测"))
                weights = self.store.models()[model]
                boxes = predict(output, weights)
                meta = Meta.model_validate({**raw, "boxes": boxes, "model": model, "evaluated": True})
                if any(b.label not in {"钙化", "脂化", "纤维化"} for b in meta.boxes):
                    raise ValueError("未知类别")
                stage = "影像处理与模型评估完成"
            with self.store.session.begin() as db:
                item = db.get(Case, case_id)
                item.result, item.meta = output.name, meta.model_dump(mode="json")
                item.status, item.progress, item.stage = "done", 100, stage
                audit(db, username, "analysis.done", f"{case_id} {model or '未评估'}")
        except Exception as exc:
            shutil.rmtree(output, ignore_errors=True)
            if type(exc) is ValueError and str(exc).startswith(
                ("DICOM", "NIfTI", "仅支持", "影像", "需单个", "轴位", "体素", "暂不")
            ):
                message = str(exc)[:256]
            logger.warning("分析失败 %s (%s)", case_id, type(exc).__name__)
            self._failed(case_id, username, message)

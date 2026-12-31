"""Single-process job queue. Publish only complete, validated result directories."""
import logging
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete, select, update

from .db import Case, Login, Setting, Store, User, audit, matches, now, password_hash
from .security import DEMO_PASSWORDS, automatic_demo_seed, bootstrap_account, production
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
                records = [(role, *bootstrap_account(role)) for role in ("doctor", "admin")]
                if production() and (records[0][1].casefold() == records[1][1].casefold()
                                     or records[0][2] == records[1][2]):
                    raise RuntimeError("生产医生与管理员必须使用不同账号与密码")
                for role, name, password in records:
                    db.add(User(username=name, password=password_hash(password), role=role))
                db.flush()
                if automatic_demo_seed():
                    owner = db.scalar(select(User).where(User.role == "doctor"))
                    db.add(Setting(key="pending_demo", value=str(owner.id)))
            elif production():
                # Never expose a migrated local database with historical public demo
                # passwords, even under a renamed/disabled account. No silent reset.
                for account in db.scalars(select(User)):
                    if any(matches(password, account.password) for password in DEMO_PASSWORDS):
                        raise RuntimeError("现有账户包含公开演示密码；请使用全新的生产运行卷，不能对外启动")
            db.execute(delete(Login).where(Login.expires_at <= now()))
            interrupted = db.scalars(select(Case).where(Case.status.in_(["queued", "running"])))
            for item in interrupted:
                item.status = "failed"
                item.stage = "任务中断"
                item.error = "服务重启，分析已中断，请重试"
                audit(db, "system", "analysis.interrupted", item.id)
            pending = db.get(Setting, "pending_demo") if automatic_demo_seed() else None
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
            stage = "影像处理与密度信号筛查完成 · 未启用模型，未评估"
            if model:
                message = "模型推理失败，请检查已选择的本地权重后重试"
                with self.store.session.begin() as db:
                    db.execute(update(Case).where(Case.id == case_id)
                               .values(progress=95, stage="斑块候选识别与分类"))
                weights = self.store.models()[model]
                boxes = predict(output, weights)
                pipeline = raw.get("pipeline")
                if pipeline:
                    pipeline = {**pipeline, "detection": "yolo", "classification": "yolo",
                                "exploratory_total": 0, "exploratory_truncated": False,
                                "exploratory_method": None}
                meta = Meta.model_validate({**raw, "boxes": boxes, "model": model, "evaluated": True,
                                            "pipeline": pipeline, "exploratory": []})
                if any(b.label not in {"钙化", "脂化", "纤维化"} for b in meta.boxes):
                    raise ValueError("未知类别")
                stage = "影像处理与三类模型推理完成 · 待独立验证"
            with self.store.session.begin() as db:
                item = db.get(Case, case_id)
                item.result, item.meta = output.name, meta.model_dump(mode="json")
                item.status, item.progress, item.stage = "done", 100, stage
                audit(db, username, "analysis.done", f"{case_id} {model or '未评估'}")
        except Exception as exc:
            shutil.rmtree(output, ignore_errors=True)
            if type(exc) is ValueError and str(exc).startswith(
                ("DICOM", "NIfTI", "仅支持", "影像", "需单个", "轴位", "体素", "暂不",
                 "请选择", "未能提取", "没有可重建", "高密度碎片过多", "前景过大", "中心线路径过短", "表面过于复杂")
            ):
                message = str(exc)[:256]
            logger.warning("分析失败 %s (%s)", case_id, type(exc).__name__)
            self._failed(case_id, username, message)

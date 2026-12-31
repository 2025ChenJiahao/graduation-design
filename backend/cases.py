import asyncio
import re
import shutil
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from .accounts import Actor, Database
from .db import Case, Report, Setting, audit, iso
from .schemas import ReportBody

router = APIRouter()
MAX_BYTES = 1 << 30
FILE = re.compile(r"(?:(?:slice|mask)_(0|[1-9][0-9]{0,3})\.png|mesh\.json|cpr\.png|reconstruction\.png)")


def serialize(item: Case):
    return dict(
        id=item.id, name=item.name, created_at=iso(item.created_at), demo=item.demo,
        status=item.status, progress=item.progress, stage=item.stage, error=item.error,
        meta=item.meta if item.status in {"done", "failed"} else None, reports=[
            dict(version=r.version, content=r.content, created_at=iso(r.created_at),
                 model=r.model, current=r.source_result == item.result)
            for r in item.reports
        ],
    )


def owned(db, case_id, user):
    item = db.scalar(select(Case).where(Case.id == case_id, Case.owner == user.id))
    if item is None:
        raise HTTPException(404, "病例不存在")
    return item


@router.get("/cases")
def cases(user: Actor, store: Database):
    with store.session() as db:
        query = (select(Case).where(Case.owner == user.id).options(selectinload(Case.reports))
                 .order_by(Case.created_at.desc(), Case.id))
        return [serialize(item) for item in db.scalars(query)]


@router.get("/cases/{case_id}")
def detail(case_id: str, user: Actor, store: Database):
    with store.session() as db:
        return serialize(owned(db, case_id, user))


@router.post("/demo")
async def demo(request: Request, user: Actor, store: Database):
    if user.role != "doctor":
        raise HTTPException(403, "仅医生可创建病例")
    jobs = request.app.state.jobs
    try:
        case_id = await asyncio.get_running_loop().run_in_executor(jobs.pool, jobs.demo, user)
    except Exception:
        raise HTTPException(500, "合成演示生成失败，请检查影像模块") from None
    return await run_in_threadpool(detail, case_id, user, store)


def save_upload(store, user, name, files):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 128 or "\x00" in name:
        raise HTTPException(422, "请输入 1 至 128 字的病例名称")
    if not files or not all(isinstance(f, UploadFile) and f.filename and f.size for f in files):
        raise HTTPException(422, "请选择非空的 NIfTI 文件或 DICOM 序列")
    if sum(f.size for f in files) > MAX_BYTES:
        raise HTTPException(413, "影像总大小不得超过 1 GiB")
    names = [f.filename.lower() for f in files]
    if any(n.endswith((".nii", ".nii.gz")) for n in names):
        if len(files) != 1:
            raise HTTPException(422, "NIfTI 请单独上传一个 .nii 或 .nii.gz 文件")
        source = "input.nii.gz" if names[0].endswith(".gz") else "input.nii"
    else:
        if not all(re.search(r"\.(?:dcm|dicom|ima|[0-9]+)$", n) or "." not in n for n in names):
            raise HTTPException(422, "请上传 NIfTI 或同一序列的 DICOM 文件")
        if len(files) < 2 or any(f.size > 16 << 20 for f in files):
            raise HTTPException(422, "DICOM 至少需要两层，每层不得超过 16 MiB")
        source = "dicom"

    case_id = uuid4().hex
    folder = store.images / case_id
    folder.mkdir()
    try:
        path = folder / source
        if source == "dicom":
            path.mkdir()
        for i, f in enumerate(files):
            target = path / f"{i:04d}.dcm" if source == "dicom" else path
            with target.open("xb") as dest:
                shutil.copyfileobj(f.file, dest, length=1 << 20)
        with store.session.begin() as db:
            item = Case(id=case_id, owner=user.id, name=name.strip(), source=source)
            db.add(item)
            audit(db, user.username, "case.upload", case_id)
            db.flush()
            return serialize(item)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise


@router.post("/cases", openapi_extra={"requestBody": {"required": True, "content": {
    "multipart/form-data": {"schema": {
        "type": "object", "required": ["name", "files"], "properties": {
            "name": {"type": "string"},
            "files": {"type": "array", "items": {"type": "string", "format": "binary"}}
        }
    }}
}}})
async def upload(request: Request, user: Actor, store: Database):
    if user.role != "doctor":
        raise HTTPException(403, "仅医生可导入影像")
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise HTTPException(415, "请使用 multipart/form-data 上传")
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            length = int(declared)
        except ValueError:
            raise HTTPException(400, "内容长度无效") from None
        if length < 0:
            raise HTTPException(400, "内容长度无效")
        if length > MAX_BYTES + (2 << 20):
            raise HTTPException(413, "上传内容过大")
    async def bounded():
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BYTES + (2 << 20):
                raise HTTPException(413, "上传内容过大")
            yield chunk

    lock = getattr(request.app.state, "upload_lock", None)
    if lock is not None:
        # Preserve disk and memory headroom on the small single-instance server.
        if lock.locked():
            raise HTTPException(429, "已有影像正在导入，请稍后再试")
        await lock.acquire()
    parser = MultiPartParser(request.headers, bounded(), max_files=1024, max_fields=1,
                             max_part_size=4096)
    parser.spool_max_size = 64 << 10
    form = None
    try:
        try:
            form = await parser.parse()
        except MultiPartException:
            raise HTTPException(400, "表单无效或超过 1024 个文件") from None
        return await run_in_threadpool(save_upload, store, user, form.get("name"), form.getlist("files"))
    finally:
        try:
            if form is not None:
                await form.close()
            else:
                # Starlette itself closes these on multipart parse violations;
                # also close on cap overflow/disconnect/cancellation.
                for temporary in getattr(parser, "_files_to_close_on_error", ()):
                    temporary.close()
        finally:
            if lock is not None:
                lock.release()



@router.post("/cases/{case_id}/analyze")
def analyze(case_id: str, request: Request, user: Actor, store: Database):
    with store.session.begin() as db:
        changed = db.execute(
            update(Case).where(Case.id == case_id, Case.owner == user.id, Case.demo.is_(False),
                               Case.status.in_(("ready", "done", "failed")))
            .values(status="queued", progress=0, stage="排队中", error=None)
        )
        item = owned(db, case_id, user)
        if not changed.rowcount:
            raise HTTPException(409, "合成演示无需分析" if item.demo else "任务已在队列或处理中")
        model = db.get(Setting, "model").value
        audit(db, user.username, "analysis.queued", f"{case_id} {model or '未启用模型'}")
        response = serialize(item)
    request.app.state.jobs.enqueue(case_id, user.username, model)
    return response


@router.post("/cases/{case_id}/reports")
def report(case_id: str, body: ReportBody, user: Actor, store: Database):
    if "\x00" in body.content:
        raise HTTPException(422, "报告含无效字符")
    with store.session.begin() as db:
        version = db.scalar(
            update(Case).where(Case.id == case_id, Case.owner == user.id)
            .values(report_count=Case.report_count + 1).returning(Case.report_count)
        )
        item = owned(db, case_id, user)
        if item.status != "done":
            raise HTTPException(409, "请等待影像处理完成后再复核")
        db.add(Report(case_id=case_id, version=version, content=body.content,
                      source_result=item.result, model=item.meta.get("model")))
        audit(db, user.username, "report.save", f"{case_id} v{version}")
        db.flush()
        return serialize(item)


@router.get("/cases/{case_id}/files/{filename}")
def file(case_id: str, filename: str, user: Actor, store: Database):
    with store.session() as db:
        item = owned(db, case_id, user)
        match = FILE.fullmatch(filename)
        if not match or item.status not in {"done", "failed"} or not item.result or (
            match[1] and int(match[1]) >= item.meta["depth"]
        ):
            raise HTTPException(404, "影像结果不存在")
        folder = store.images / item.id / item.result
        path = folder / filename
        if not path.is_file() or path.is_symlink() or path.resolve().parent != folder:
            raise HTTPException(404, "文件不存在")
        return FileResponse(path, media_type="application/json" if filename == "mesh.json" else "image/png")

@router.post("/cases/{case_id}/model")
def case_model(case_id: str, user: Actor, store: Database):
    from .blender_models import build
    with store.session() as db:
        item = owned(db, case_id, user)
        if item.status not in {"done", "failed"} or not item.result:
            raise HTTPException(409, "请先完成影像处理")
        folder = store.images / item.id / item.result
        if folder.is_symlink() or not folder.is_dir() or folder.resolve() != folder:
            raise HTTPException(404, "影像结果不存在")
    return FileResponse(build(folder), media_type="model/gltf-binary", filename="reconstruction.glb")


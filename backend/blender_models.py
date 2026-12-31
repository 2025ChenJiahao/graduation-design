"""Private, on-demand Blender conversion of an already reconstructed case mesh."""
import os
import shutil
import subprocess
from pathlib import Path
from threading import Lock
from uuid import uuid4

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1]
_guard = Lock()

def blender_path():
    configured = os.environ.get('ARTERYLAB_BLENDER')
    if configured:
        return configured if Path(configured).is_file() else None
    return shutil.which('blender') or next((str(p) for p in [
        Path(r'E:\Program Files\Blender Foundation\Blender 5.3\blender.exe'),
        Path(r'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe')
    ] if p.is_file()), None)

def build(folder: Path) -> Path:
    source = folder / 'mesh.json'
    target = folder / 'reconstruction.glb'
    poster = folder / 'reconstruction.png'
    def valid(path, signature):
        if not path.is_file() or path.is_symlink() or path.resolve().parent != folder or path.stat().st_size <= 20:
            return False
        with path.open('rb') as fp:
            return fp.read(len(signature)) == signature
    if not source.is_file() or source.is_symlink() or source.resolve().parent != folder:
        raise HTTPException(404, '重建网格不存在')
    with _guard:
        cached = valid(target, b'glTF')
        if cached and valid(poster, b'\x89PNG\r\n\x1a\n'):
            return target
        executable = blender_path()
        if not executable:
            if cached: return target
            raise HTTPException(503, '三维建模服务暂不可用，原始三维阅片仍可用')
        temporary = folder / (uuid4().hex + '.glb')
        temporary_poster = folder / (uuid4().hex + '.png')
        try:
            subprocess.run([executable, '--background', '--factory-startup', '--python-exit-code', '1',
                            '--python', str(ROOT/'art'/'case_model.py'), '--', str(source), str(temporary), str(temporary_poster)],
                           check=True, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            with temporary.open('rb') as fp:
                if fp.read(4) != b'glTF' or temporary.stat().st_size <= 20:
                    raise ValueError('Output is not a GLB')
            if not valid(temporary_poster, b'\x89PNG\r\n\x1a\n'):
                raise ValueError('Output is not a PNG')
            if not cached: temporary.replace(target)
            temporary_poster.replace(poster)
            return target
        except (OSError, subprocess.SubprocessError, ValueError):
            # A still-render problem must not take away a valid interactive model.
            if cached: return target
            if valid(temporary, b'glTF'):
                temporary.replace(target)
                return target
            raise HTTPException(503, '三维建模失败，原始三维阅片仍可用')
        finally:
            temporary.unlink(missing_ok=True)
            temporary_poster.unlink(missing_ok=True)


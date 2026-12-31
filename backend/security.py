"""Deployment guards. Local teaching workflow remains opt-in development mode."""
from __future__ import annotations

from collections import OrderedDict, deque
from threading import Lock
from time import monotonic
import os
from pathlib import Path

from fastapi import HTTPException

# Historical local teaching presets are deliberately invalid for production.
DEMO_PASSWORDS = ("ArteryDemo1!", "ArteryAdmin1!")


def production() -> bool:
    mode = os.getenv("ARTERYLAB_MODE", "development").strip().lower()
    if mode not in ("development", "production"):
        raise RuntimeError("ARTERYLAB_MODE 仅支持 development 或 production")
    return mode == "production"


def strong_password(password: str, username: str) -> bool:
    # This is a minimum guard; generate a unique random secret per account.
    return (len(password) >= 20 and len(set(password)) >= 10
            and password not in DEMO_PASSWORDS
            and username.casefold() not in password.casefold()
            and not password.lower().startswith(("replace-", "change-me", "your-password")))


def bootstrap_account(role: str) -> tuple[str, str]:
    from .schemas import NewUser

    prefix = f"ARTERYLAB_{role.upper()}"
    if production():
        name, password = os.getenv(prefix + "_USERNAME"), os.getenv(prefix + "_PASSWORD")
        if not name or not password or not strong_password(password, name.strip()):
            raise RuntimeError(f"生产首次初始化须显式提供 {prefix}_USERNAME 和 20 位以上随机 {prefix}_PASSWORD")
    else:
        default = "ArteryDemo1!" if role == "doctor" else "ArteryAdmin1!"
        name, password = os.getenv(prefix + "_USERNAME", role), os.getenv(prefix + "_PASSWORD", default)
    record = NewUser(username=name, password=password, role=role)
    return record.username, record.password


def automatic_demo_seed() -> bool:
    return os.getenv("ARTERYLAB_SEED_DEMO", "0" if production() else "1") == "1"


def custom_provider_enabled() -> bool:
    return os.getenv("ARTERYLAB_ENABLE_CUSTOM_PROVIDER", "0" if production() else "1") == "1"


class LoginThrottle:
    """Single worker, bounded fixed sliding login window; not a WAF substitute."""

    def __init__(self, per_ip=20, global_limit=120, window=300, capacity=4096, clock=monotonic):
        self.per_ip = per_ip
        self.global_limit = global_limit
        self.window = window
        self.capacity = capacity
        self.clock = clock
        self.lock = Lock()
        self.addresses: OrderedDict[str, deque] = OrderedDict()
        self.all_requests = deque()

    def acquire(self, address: str):
        now = self.clock()
        expired = now - self.window
        with self.lock:
            while self.all_requests and self.all_requests[0] <= expired:
                self.all_requests.popleft()
            if len(self.all_requests) >= self.global_limit:
                raise self._error()
            bucket = self.addresses.get(address)
            if bucket is None:
                if len(self.addresses) >= self.capacity:
                    self.addresses.popitem(last=False)
                bucket = self.addresses[address] = deque()
            self.addresses.move_to_end(address)
            while bucket and bucket[0] <= expired:
                bucket.popleft()
            if len(bucket) >= self.per_ip:
                raise self._error()
            bucket.append(now)
            self.all_requests.append(now)

    def _error(self):
        return HTTPException(429, "登录请求过于频繁，请稍后再试",
                             headers={"Retry-After": str(self.window)})


def claim_runtime(runtime: Path):
    """Hold a process-lifetime lock; reject a second worker on the same volume."""
    runtime.mkdir(parents=True, exist_ok=True)
    lease = (runtime / "service.lock").open("a+b")
    try:
        if os.name == "nt":
            import msvcrt
            if lease.tell() == 0:
                lease.write(b"0")
                lease.flush()
            lease.seek(0)
            msvcrt.locking(lease.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lease.close()
        raise RuntimeError("运行目录已被其他服务占用；生产仅允许单实例、单工作进程") from None
    return lease

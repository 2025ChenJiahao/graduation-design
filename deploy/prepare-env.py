"""Generate production bootstrap secrets on the intended host; never commit them."""
import argparse
import os
from pathlib import Path
import re
import secrets

p = argparse.ArgumentParser()
p.add_argument("domain", help="A public DNS hostname controlled by you")
p.add_argument("--admin", default="operator_admin")
p.add_argument("--doctor", default="reviewer")
args = p.parse_args()
hostname = args.domain.strip().lower()
if not re.fullmatch(r"(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", hostname):
    p.error("Provide a public DNS hostname, without scheme, path or port")
for name in (args.admin, args.doctor):
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", name):
        p.error("Use a 1–64 character ASCII account name")
if args.admin.casefold() == args.doctor.casefold():
    p.error("Account names must be different")
folder = Path(__file__).resolve().parent
target = folder / ".env"
lines = (
    f"ARTERYLAB_DOMAIN={hostname}",
    f"ARTERYLAB_ADMIN_USERNAME={args.admin}",
    f"ARTERYLAB_ADMIN_PASSWORD={secrets.token_urlsafe(32)}",
    f"ARTERYLAB_DOCTOR_USERNAME={args.doctor}",
    f"ARTERYLAB_DOCTOR_PASSWORD={secrets.token_urlsafe(32)}",
    "ARTERYLAB_WITH_YOLO=0",
    "ARTERYLAB_WITH_BLENDER=0",
    "ARTERYLAB_ENABLE_CUSTOM_PROVIDER=0",
)
try:
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    p.error(".env already exists; existing credentials were not changed")
with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
    file.write("\n".join(lines) + "\n")
(folder / "weights").mkdir(exist_ok=True)
print("Created deploy/.env with unique local bootstrap credentials and deploy/weights.")
print("Keep .env private (chmod 600 on Linux). The passwords are not printed.")

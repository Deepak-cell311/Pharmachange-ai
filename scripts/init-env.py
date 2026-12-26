"""Generate local-only settings without overwriting existing configuration."""
import secrets
from pathlib import Path
path=Path(".env")
if path.exists():
    raise SystemExit(".env already exists; no changes made.")
path.write_text("\n".join([
    "POSTGRES_PASSWORD="+secrets.token_hex(24),
    "SERVICE_SECRET="+secrets.token_hex(32),
    "NEXTAUTH_SECRET="+secrets.token_hex(32),
    "NEXTAUTH_URL=http://localhost:3000",
    "GOOGLE_CLIENT_ID=",
    "GOOGLE_CLIENT_SECRET=",
    "DEMO_MODE=true",
    "",
]))
path.chmod(0o600)
print("Local .env created. Do not commit it.")

"""Create local secrets once. Never prints credentials or overwrites an existing environment."""
from pathlib import Path
from secrets import token_urlsafe

root=Path(__file__).resolve().parent
target=root/".env"
if not target.exists():
    with target.open("x",encoding="utf-8") as f:
        for line in (root/".env.example").read_text().splitlines():
            if line in ("SECRET_KEY=","POSTGRES_PASSWORD="):
                line+=token_urlsafe(48)
            f.write(line+"\n")
    print("Created .env for local use.")
else:
    print("Kept existing .env.")

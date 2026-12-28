import os

import uvicorn


def main() -> None:
    host = os.environ.get("PLEXSTER_HOST", "0.0.0.0").strip() or "0.0.0.0"
    raw_port = os.environ.get("PLEXSTER_PORT", "8080").strip()
    try:
        port = int(raw_port)
    except ValueError:
        port = 8080

    uvicorn.run("web.app:app", host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()

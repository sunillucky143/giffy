"""Run the giffy web app:  python -m giffy.web  (or the `giffy-web` command)."""
import argparse


def main():
    ap = argparse.ArgumentParser(description="Run the giffy web app")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    try:
        import uvicorn
    except ImportError:
        raise SystemExit("Install web deps first:  pip install -e \".[web]\"")
    print(f"giffy web → http://{args.host}:{args.port}")
    uvicorn.run("giffy.web.app:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()

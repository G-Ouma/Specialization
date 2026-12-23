"""Research a topic and write a referenced brief.

python main.py                          asks for a topic
python main.py "Solar mini-grids in Kenya" --depth deep --format pdf word
python main.py --web                    opens the web page
"""
import argparse
import socket
import sys
import threading
import webbrowser

from app.config import DEPTHS, OUTPUT_DIR, BriefError
from app.export import FORMATS
from app.outline import check_summary, file_name
from app.pipeline import PERIODS, STEPS, Options, clean_sites, create_brief

PORT = 8010


def read_arguments(values=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Research a topic and write a referenced brief.")
    parser.add_argument("topic", nargs="?", help="what to research; leave it out to be asked")
    parser.add_argument("--depth", choices=DEPTHS, default="standard", help="how many searches and sources (default: standard)")
    parser.add_argument("--notes", default="", help="who the brief is for and what they need from it")
    parser.add_argument("--period", choices=PERIODS, default="any", help="only use pages published in the past month or year")
    parser.add_argument("--site", action="append", default=[], help="search only this website; repeat it for more")
    parser.add_argument("--format", nargs="+", choices=FORMATS, default=["pdf"], help="how to save it (default: pdf)")
    parser.add_argument("--refresh", action="store_true", help="search again instead of using saved results")
    parser.add_argument("--web", action="store_true", help="open the web page instead")
    return parser.parse_args(values)


def open_web_page() -> None:
    import uvicorn

    address = f"http://127.0.0.1:{PORT}"
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            print(f"It's already running. Opening {address}.")
            webbrowser.open(address)
            return
    print(f"Opening {address}. Press Ctrl+C here to stop.")
    threading.Timer(1.5, webbrowser.open, [address]).start()
    uvicorn.run("app.server:app", host="127.0.0.1", port=PORT, log_level="warning")


def main(values=None) -> int:
    arguments = read_arguments(values)
    if arguments.web:
        open_web_page()
        return 0

    try:
        topic = arguments.topic or input("Enter your research topic: ")
        options = Options(arguments.depth, arguments.notes, arguments.period, clean_sites(arguments.site), arguments.refresh)
        brief = create_brief(topic, options, lambda step, detail: print(f"{STEPS[step]}: {detail}"))
    except (BriefError, ValueError) as error:
        print(f"\n{error}", file=sys.stderr)
        return 1

    OUTPUT_DIR.mkdir(exist_ok=True)
    print(f"\n{check_summary(brief['checks'])}")
    for kind in arguments.format:
        extension, _, build = FORMATS[kind]
        path = OUTPUT_DIR / file_name(brief, extension)
        path.write_bytes(build(brief))
        print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

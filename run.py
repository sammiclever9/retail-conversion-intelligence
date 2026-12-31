"""One command: validate, fit, evaluate, export, and render."""
import argparse
from src.pipeline import run
from src.present import main as render
from src.monitor_present import main as render_monitor

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Fetch the original UCI CSV again and verify its hash.")
    result = run(parser.parse_args().refresh)
    render()
    render_monitor()
    print(f"Built three web pages, charts, and analytical marts from {result['rows']:,} verified sessions.")

"""One command: validate, fit, evaluate, export, and render."""
import argparse
from src.pipeline import run
from src.present import main as render

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Fetch the original UCI CSV again and verify its hash.")
    result = run(parser.parse_args().refresh)
    render()
    print(f"Built both web pages, chart, and analytical marts from {result['rows']:,} verified sessions.")

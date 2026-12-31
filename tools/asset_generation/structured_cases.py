"""Compile an explicit visual brief into the pinned CPU benchmark prompt format."""
import argparse
import json
from pathlib import Path

from tools.asset_generation import benchmark

FIELDS = ("subject", "style", "composition", "details", "palette", "lighting", "constraints")
CASE_FIELDS = {"id", "kind", "width", "height", "seed", "visual"}


def compile_cases(source, destination):
    source = Path(source)
    files = sorted(source.glob("*.json")) if source.is_dir() else [source]
    requests = []
    for path in files:
        batch = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(batch, list) or not 1 <= len(batch) <= 6:
            raise ValueError("Expected 1–6 structured requests per file")
        requests.extend(batch)
    if not 1 <= len(requests) <= 6:
        raise ValueError("Expected 1–6 structured requests per run")
    cases = []
    for request in requests:
        if not isinstance(request, dict) or set(request) != CASE_FIELDS:
            raise ValueError("Invalid structured request fields")
        visual = request["visual"]
        if not isinstance(visual, dict) or set(visual) != set(FIELDS):
            raise ValueError("Expected complete visual brief")
        if any(not isinstance(visual[key], str) or not 1 <= len(visual[key].strip()) <= 260
               for key in FIELDS):
            raise ValueError("Invalid visual brief value")
        cases.append({**{key: request[key] for key in ("id", "kind", "width", "height", "seed")},
                      "prompt": ". ".join(visual[key].strip().rstrip(".") for key in FIELDS)})
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Existing runtime validator also checks dimensions, seed, duplicate IDs, and prompt length.
    with destination.open("x", encoding="utf-8") as file:
        json.dump(cases, file, ensure_ascii=False, indent=2)
        file.write("\n")
    try:
        return benchmark.read_cases(destination)
    except (ValueError, TypeError):
        destination.unlink()
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    print(f"Compiled {len(compile_cases(args.source, args.destination))} structured draft requests")


if __name__ == "__main__":
    main()

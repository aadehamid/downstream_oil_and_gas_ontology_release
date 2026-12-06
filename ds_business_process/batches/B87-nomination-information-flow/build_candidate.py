"""Apply the reviewed nomination changes to the preceding Core graph."""

import argparse
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parent


def build(previous):
    graph = Graph().parse(previous, format="turtle")
    removed = Graph().parse(HERE / "remove.ttl", format="turtle")
    added = Graph().parse(HERE / "add.ttl", format="turtle")
    if removed - graph or added & graph:
        raise ValueError("The Core input does not match the expected nomination change")
    for triple in removed:
        graph.remove(triple)
    for triple in added:
        graph.add(triple)
    return graph


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    turtle = build(args.previous).serialize(format="turtle")
    args.out.write_text(turtle.rstrip() + "\n", encoding="utf-8", newline="\n")

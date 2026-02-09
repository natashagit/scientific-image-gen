"""CLI entry point for scigen."""

import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        prog="scigen",
        description="Generate scientific diagrams from text descriptions",
    )
    parser.add_argument("text", nargs="?", help="Scientific concept to visualize")
    parser.add_argument("-t", "--type", choices=["flowchart", "cycle", "pathway"],
                        dest="diagram_type", help="Diagram type (auto-detected if omitted)")
    parser.add_argument("-o", "--output", default="output.svg", help="Output SVG path")
    parser.add_argument("--json", action="store_true", help="Also save the intermediate JSON spec")
    parser.add_argument("--example", choices=["krebs", "dna", "mapk"],
                        help="Use a built-in example instead of custom text")
    parser.add_argument("--model", default="gpt-4o", help="OpenAI model (default: gpt-4o)")

    args = parser.parse_args()

    from .pipeline import generate, EXAMPLES

    if args.example:
        ex = EXAMPLES[args.example]
        text = ex["text"]
        dtype = args.diagram_type or ex["type"]
    elif args.text:
        text = args.text
        dtype = args.diagram_type
    else:
        parser.print_help()
        sys.exit(1)

    print(f"Generating {dtype or 'auto-detected'} diagram...")
    svg, spec = generate(text, diagram_type=dtype, output=args.output, model=args.model)

    print(f"SVG written to {args.output}")

    if args.json:
        json_path = Path(args.output).with_suffix(".json")
        json_path.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
        print(f"JSON spec written to {json_path}")


if __name__ == "__main__":
    main()

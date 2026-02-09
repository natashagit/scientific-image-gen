"""Main pipeline: text -> diagram spec -> SVG."""

from __future__ import annotations
from pathlib import Path
from .schemas import DiagramSpec
from .llm import parse_text
from .renderer import render


EXAMPLES = {
    "krebs": {
        "text": (
            "The citric acid cycle (Krebs cycle): Acetyl-CoA combines with "
            "oxaloacetate to form citrate, then isocitrate, alpha-ketoglutarate, "
            "succinyl-CoA, succinate, fumarate, malate, and back to oxaloacetate. "
            "Each step is catalyzed by a specific enzyme. NAD+ is reduced to NADH "
            "at multiple steps, FAD is reduced to FADH2, and one GTP is produced."
        ),
        "type": "cycle",
    },
    "dna": {
        "text": (
            "DNA replication in eukaryotes: origin recognition complex binds, "
            "helicase unwinds the double strand, primase synthesizes RNA primers, "
            "DNA polymerase III extends the leading strand continuously, the lagging "
            "strand is synthesized as Okazaki fragments, DNA polymerase I removes "
            "primers and fills gaps, DNA ligase seals the nicks."
        ),
        "type": "flowchart",
    },
    "mapk": {
        "text": (
            "MAPK/ERK signaling pathway: a growth factor binds a receptor tyrosine "
            "kinase at the cell surface, triggering autophosphorylation. GRB2 adaptor "
            "binds and recruits SOS, which activates RAS. RAS activates RAF (MAPKKK), "
            "RAF phosphorylates MEK (MAPKK), MEK phosphorylates ERK (MAPK). ERK "
            "translocates to the nucleus and activates transcription factors like Elk-1. "
            "Compartments: extracellular, cell membrane, cytoplasm, nucleus."
        ),
        "type": "pathway",
    },
}


def generate(
    text: str,
    diagram_type: str | None = None,
    output: str | None = None,
    api_key: str | None = None,
    model: str = "gpt-4o",
) -> tuple[str, DiagramSpec]:
    """Full pipeline: scientific text -> SVG string + spec.

    Returns (svg_string, diagram_spec).
    Optionally writes SVG to output path.
    """
    spec = parse_text(text, diagram_type=diagram_type, api_key=api_key, model=model)
    svg = render(spec)

    if output:
        Path(output).write_text(svg, encoding="utf-8")

    return svg, spec

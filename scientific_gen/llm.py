"""OpenAI integration for parsing scientific text into diagram specs."""

from __future__ import annotations
import os
from openai import OpenAI
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from dotenv import load_dotenv
from .schemas import DiagramSpec

load_dotenv()

CLASSIFY_PROMPT = """You are a scientific diagram classifier. Given a description of a
scientific process, decide the best diagram type. Reply with exactly one word:
flowchart, cycle, or pathway.

- flowchart: linear or branching step-by-step processes (DNA replication, protein synthesis)
- cycle: circular processes where the end feeds back to the start (Krebs cycle, Calvin cycle, cell cycle)
- pathway: signal cascades through compartments or layers (MAPK pathway, apoptosis signaling)"""

SYSTEM_PROMPTS = {
    "flowchart": """You are a scientific diagram architect. Given a description of a biological
process, produce a structured diagram specification.

Rules:
- Create nodes for each major step or component
- Connect them with edges showing the process flow
- Use concise labels (max 4 words per node label)
- Set node category to one of: enzyme, substrate, product, intermediate, signal, receptor, cofactor
- Edge labels should name the enzyme or mechanism driving each transition
- Keep it focused — 4 to 10 nodes is ideal""",

    "cycle": """You are a scientific diagram architect specializing in cyclic biochemical processes.

Rules:
- Identify the key molecular intermediates as nodes and list them in cycle_nodes in biological order
- Use edge labels for enzyme names catalyzing each step
- Include important inputs/outputs (NAD+, FADH2, CO2, ATP) as separate nodes with edges to/from the cycle
- Set category: "intermediate" for cycle metabolites, "enzyme" for catalysts, "cofactor" for energy carriers
- Keep labels concise (max 4 words)
- Typically 6-10 nodes in the ring, plus 3-6 side nodes""",

    "pathway": """You are a scientific diagram architect specializing in signaling pathways.

Rules:
- Group nodes into layers representing cellular compartments (extracellular, membrane, cytoplasm, nucleus)
- Populate the layers and layer_labels fields
- Use edge_type "activation" for activating signals, "inhibition" for inhibitory signals
- Set category: "receptor" for membrane receptors, "signal" for signaling molecules, "enzyme" for kinases
- Use dashed edge style for indirect or multi-step connections
- Keep labels concise (max 4 words)""",
}


def _get_client(api_key: str | None = None) -> OpenAI:
    key = api_key or os.getenv("OPENAI_API_KEY")
    if not key:
        raise ValueError("OPENAI_API_KEY not set. Pass it directly or put it in .env")
    return OpenAI(api_key=key)


@retry(
    wait=wait_exponential(min=1, max=30),
    stop=stop_after_attempt(3),
    retry=retry_if_exception_type(Exception),
)
def _call_structured(client: OpenAI, system: str, user: str, model: str) -> DiagramSpec:
    completion = client.beta.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format=DiagramSpec,
    )
    return completion.choices[0].message.parsed


def classify_type(text: str, client: OpenAI, model: str = "gpt-4o") -> str:
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": CLASSIFY_PROMPT},
            {"role": "user", "content": text},
        ],
        max_tokens=10,
    )
    answer = resp.choices[0].message.content.strip().lower()
    if answer in ("flowchart", "cycle", "pathway"):
        return answer
    return "flowchart"


def parse_text(
    text: str,
    diagram_type: str | None = None,
    api_key: str | None = None,
    model: str = "gpt-4o",
) -> DiagramSpec:
    """Parse a scientific text description into a DiagramSpec.

    If diagram_type is not given, auto-classifies first.
    """
    client = _get_client(api_key)

    if diagram_type is None:
        diagram_type = classify_type(text, client, model)

    system = SYSTEM_PROMPTS.get(diagram_type, SYSTEM_PROMPTS["flowchart"])
    user_msg = f"Create a {diagram_type} diagram for:\n\n{text}"

    spec = _call_structured(client, system, user_msg, model)
    spec.source_text = text
    return spec

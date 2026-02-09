# Text-to-Scientific-Figure Generator

Generate SVG diagrams of biological processes from natural language descriptions.

**Pipeline:** text → GPT-4o (structured output) → JSON intermediate spec → SVG rendering

Supports three diagram types:
- **Flowchart** — linear or branching processes (DNA replication, protein synthesis)
- **Cycle** — circular processes (Krebs cycle, Calvin cycle)
- **Pathway** — signal cascades through cellular compartments (MAPK, apoptosis)

Built with Python, OpenAI structured outputs, Pydantic, and raw SVG generation.

## Setup

```bash
pip install -e ".[dev]"
cp .env.example .env
# add your OpenAI API key to .env
```

## CLI Usage

```bash
# generate from text
scigen "The Krebs cycle and its key intermediates" -t cycle -o krebs.svg

# use a built-in example
scigen --example krebs -o krebs.svg

# auto-detect diagram type
scigen "DNA replication showing helicase, primase, and polymerase steps"

# also export the intermediate JSON spec
scigen --example mapk -o mapk.svg --json
```

## Web UI

```bash
streamlit run app.py
```

Enter your API key in the sidebar, pick an example or write your own description, and hit Generate.

## How it works

1. Text goes to GPT-4o via `client.beta.chat.completions.parse()` with a Pydantic schema as `response_format` — the LLM returns structured JSON matching the schema directly
2. The JSON spec captures nodes, edges, labels, categories, and layout hints (cycle ordering, compartment layers)
3. A pure-Python SVG renderer lays out the diagram using topology-specific algorithms:
   - Flowcharts: topological sort → vertical DAG
   - Cycles: trigonometric circular placement → arc paths
   - Pathways: horizontal compartment bands → cascading arrows
4. Output is a standalone SVG file — no external dependencies for rendering

## Project structure

```
scientific_gen/
├── schemas.py     # Pydantic models (Node, Edge, DiagramSpec)
├── llm.py         # OpenAI integration + prompts
├── renderer.py    # SVG generation (all diagram types)
├── pipeline.py    # Orchestrator + example prompts
└── cli.py         # CLI entry point
app.py             # Streamlit web UI
tests/test_core.py # Schema, renderer, and pipeline tests
```

## Tests

```bash
pytest tests/ -v
```

## Future directions

- PyTorch embedding similarity for finding similar pre-existing diagrams as few-shot examples
- Diagram editing: modify the JSON spec and re-render
- PNG/PDF export via CairoSVG
- SVG animation for pathway signal flow

from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator


class Node(BaseModel):
    id: str
    label: str
    description: Optional[str] = None
    category: Optional[str] = Field(
        default=None,
        description="Semantic type for color-coding: enzyme, substrate, product, signal, receptor, intermediate"
    )
    shape: Literal["rect", "rounded", "ellipse", "diamond", "circle"] = "rounded"


class Edge(BaseModel):
    source: str
    target: str
    label: Optional[str] = None
    edge_type: Literal["arrow", "inhibition", "activation", "bidirectional"] = "arrow"
    style: Literal["solid", "dashed"] = "solid"


class DiagramSpec(BaseModel):
    """The intermediate representation between LLM output and SVG rendering."""

    title: str
    diagram_type: Literal["flowchart", "cycle", "pathway"]
    nodes: list[Node] = Field(min_length=2)
    edges: list[Edge] = Field(min_length=1)

    # cycle-specific
    cycle_nodes: Optional[list[str]] = Field(
        default=None,
        description="Ordered node IDs forming the main cycle ring"
    )

    # pathway-specific
    layers: Optional[list[list[str]]] = Field(
        default=None,
        description="Node IDs grouped by compartment (e.g. membrane, cytoplasm, nucleus)"
    )
    layer_labels: Optional[list[str]] = Field(
        default=None,
        description="Labels for each compartment layer"
    )

    source_text: str = Field(description="Original user input")

    @model_validator(mode="after")
    def check_edge_refs(self):
        node_ids = {n.id for n in self.nodes}
        for e in self.edges:
            if e.source not in node_ids:
                raise ValueError(f"Edge source '{e.source}' not found in nodes")
            if e.target not in node_ids:
                raise ValueError(f"Edge target '{e.target}' not found in nodes")
        return self

    @model_validator(mode="after")
    def check_cycle_refs(self):
        if self.cycle_nodes:
            node_ids = {n.id for n in self.nodes}
            for nid in self.cycle_nodes:
                if nid not in node_ids:
                    raise ValueError(f"cycle_nodes ref '{nid}' not found in nodes")
        return self

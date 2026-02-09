"""Tests for schemas, renderer, and pipeline (mocked LLM)."""

import xml.etree.ElementTree as ET
import pytest
from unittest.mock import patch, MagicMock

from scientific_gen.schemas import DiagramSpec, Node, Edge
from scientific_gen.renderer import render, render_flowchart, render_cycle, render_pathway


# --- fixtures ---

@pytest.fixture
def flowchart_spec():
    return DiagramSpec(
        title="DNA Replication",
        diagram_type="flowchart",
        source_text="test",
        nodes=[
            Node(id="n1", label="Origin Recognition", category="enzyme"),
            Node(id="n2", label="Helicase Unwinding", category="enzyme"),
            Node(id="n3", label="Primer Synthesis", category="enzyme"),
            Node(id="n4", label="Leading Strand", category="product"),
        ],
        edges=[
            Edge(source="n1", target="n2", label="ATP"),
            Edge(source="n2", target="n3"),
            Edge(source="n3", target="n4", label="DNA Pol III"),
        ],
    )


@pytest.fixture
def cycle_spec():
    return DiagramSpec(
        title="Simplified Krebs Cycle",
        diagram_type="cycle",
        source_text="test",
        nodes=[
            Node(id="oaa", label="Oxaloacetate", category="intermediate"),
            Node(id="cit", label="Citrate", category="intermediate"),
            Node(id="akg", label="Alpha-ketoglutarate", category="intermediate"),
            Node(id="suc", label="Succinate", category="intermediate"),
            Node(id="acoa", label="Acetyl-CoA", category="cofactor"),
        ],
        edges=[
            Edge(source="oaa", target="cit", label="Citrate synthase"),
            Edge(source="cit", target="akg", label="Aconitase"),
            Edge(source="akg", target="suc", label="AKG dehydrogenase"),
            Edge(source="suc", target="oaa", label="Multiple steps"),
            Edge(source="acoa", target="oaa", label="Input"),
        ],
        cycle_nodes=["oaa", "cit", "akg", "suc"],
    )


@pytest.fixture
def pathway_spec():
    return DiagramSpec(
        title="MAPK Pathway",
        diagram_type="pathway",
        source_text="test",
        nodes=[
            Node(id="gf", label="Growth Factor", category="signal"),
            Node(id="rtk", label="RTK", category="receptor"),
            Node(id="ras", label="RAS", category="enzyme"),
            Node(id="erk", label="ERK", category="enzyme"),
        ],
        edges=[
            Edge(source="gf", target="rtk"),
            Edge(source="rtk", target="ras", edge_type="activation"),
            Edge(source="ras", target="erk", edge_type="activation"),
        ],
        layers=[["gf"], ["rtk"], ["ras"], ["erk"]],
        layer_labels=["Extracellular", "Membrane", "Cytoplasm", "Nucleus"],
    )


# --- schema tests ---

class TestSchemas:
    def test_basic_spec(self, flowchart_spec):
        assert flowchart_spec.title == "DNA Replication"
        assert len(flowchart_spec.nodes) == 4
        assert len(flowchart_spec.edges) == 3

    def test_roundtrip_json(self, flowchart_spec):
        json_str = flowchart_spec.model_dump_json()
        loaded = DiagramSpec.model_validate_json(json_str)
        assert loaded.title == flowchart_spec.title
        assert len(loaded.nodes) == len(flowchart_spec.nodes)

    def test_bad_edge_ref(self):
        with pytest.raises(ValueError, match="not found in nodes"):
            DiagramSpec(
                title="Bad",
                diagram_type="flowchart",
                source_text="test",
                nodes=[
                    Node(id="a", label="A"),
                    Node(id="b", label="B"),
                ],
                edges=[Edge(source="a", target="nonexistent")],
            )

    def test_bad_cycle_ref(self):
        with pytest.raises(ValueError, match="not found in nodes"):
            DiagramSpec(
                title="Bad Cycle",
                diagram_type="cycle",
                source_text="test",
                nodes=[
                    Node(id="a", label="A"),
                    Node(id="b", label="B"),
                ],
                edges=[Edge(source="a", target="b")],
                cycle_nodes=["a", "b", "ghost"],
            )

    def test_min_nodes(self):
        with pytest.raises(ValueError):
            DiagramSpec(
                title="Too Small",
                diagram_type="flowchart",
                source_text="test",
                nodes=[Node(id="a", label="A")],
                edges=[],
            )


# --- renderer tests ---

def _parse_svg(svg_string):
    """Parse SVG and return root element. Raises if malformed."""
    return ET.fromstring(svg_string)


class TestFlowchartRenderer:
    def test_produces_valid_svg(self, flowchart_spec):
        svg = render_flowchart(flowchart_spec)
        root = _parse_svg(svg)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"

    def test_contains_nodes(self, flowchart_spec):
        svg = render_flowchart(flowchart_spec)
        for node in flowchart_spec.nodes:
            assert node.label in svg

    def test_contains_title(self, flowchart_spec):
        svg = render_flowchart(flowchart_spec)
        assert flowchart_spec.title in svg


class TestCycleRenderer:
    def test_produces_valid_svg(self, cycle_spec):
        svg = render_cycle(cycle_spec)
        root = _parse_svg(svg)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"

    def test_contains_nodes(self, cycle_spec):
        svg = render_cycle(cycle_spec)
        for node in cycle_spec.nodes:
            assert node.label in svg

    def test_contains_arc_paths(self, cycle_spec):
        svg = render_cycle(cycle_spec)
        assert "<path" in svg  # arcs between cycle nodes


class TestPathwayRenderer:
    def test_produces_valid_svg(self, pathway_spec):
        svg = render_pathway(pathway_spec)
        root = _parse_svg(svg)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"

    def test_contains_layer_labels(self, pathway_spec):
        svg = render_pathway(pathway_spec)
        for label in pathway_spec.layer_labels:
            assert label in svg

    def test_contains_nodes(self, pathway_spec):
        svg = render_pathway(pathway_spec)
        for node in pathway_spec.nodes:
            assert node.label in svg


class TestRenderDispatcher:
    def test_dispatches_flowchart(self, flowchart_spec):
        svg = render(flowchart_spec)
        assert "<svg" in svg

    def test_dispatches_cycle(self, cycle_spec):
        svg = render(cycle_spec)
        assert "<svg" in svg

    def test_dispatches_pathway(self, pathway_spec):
        svg = render(pathway_spec)
        assert "<svg" in svg


# --- pipeline test (mocked LLM) ---

class TestPipeline:
    def test_generate_with_mock(self, flowchart_spec):
        with patch("scientific_gen.pipeline.parse_text") as mock_parse:
            mock_parse.return_value = flowchart_spec
            from scientific_gen.pipeline import generate
            svg, spec = generate("test input", diagram_type="flowchart")
            assert "<svg" in svg
            assert spec.title == "DNA Replication"
            mock_parse.assert_called_once()

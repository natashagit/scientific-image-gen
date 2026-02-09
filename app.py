"""Streamlit UI for the scientific figure generator."""

import streamlit as st
from scientific_gen.pipeline import generate, EXAMPLES
from scientific_gen.renderer import render
from scientific_gen.schemas import DiagramSpec

st.set_page_config(page_title="Scientific Figure Generator", layout="wide")
st.title("Text to Scientific Figure")
st.caption("Generate SVG diagrams from natural language descriptions of biological processes")

# --- sidebar ---
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input("OpenAI API Key", type="password",
                            help="Or set OPENAI_API_KEY in your environment")
    model = st.selectbox("Model", ["gpt-4o", "gpt-4o-mini"])
    diagram_type = st.selectbox("Diagram type", ["Auto-detect", "Flowchart", "Cycle", "Pathway"])
    st.divider()
    st.markdown("**How it works**")
    st.markdown(
        "1. Your text goes to GPT-4o\n"
        "2. LLM returns a structured JSON spec\n"
        "3. The spec is rendered to SVG"
    )

# --- main area ---
col_in, col_out = st.columns([1, 1], gap="large")

with col_in:
    st.subheader("Input")
    example_choice = st.selectbox(
        "Load an example",
        ["(custom input)"] + [k.upper() for k in EXAMPLES],
    )

    default_text = ""
    if example_choice != "(custom input)":
        key = example_choice.lower()
        default_text = EXAMPLES[key]["text"]

    text = st.text_area("Describe a scientific process", value=default_text, height=180,
                        placeholder="e.g., The Krebs cycle showing key intermediates...")

    go = st.button("Generate Diagram", type="primary", use_container_width=True)

with col_out:
    st.subheader("Output")

    if go and text.strip():
        dtype = None if diagram_type == "Auto-detect" else diagram_type.lower()
        key_arg = api_key if api_key else None

        with st.spinner("Calling LLM and rendering..."):
            try:
                svg, spec = generate(text, diagram_type=dtype, api_key=key_arg, model=model)
            except Exception as e:
                st.error(f"Generation failed: {e}")
                st.stop()

        st.components.v1.html(svg, height=600, scrolling=True)

        with st.expander("Diagram spec (JSON)"):
            st.json(spec.model_dump())

        c1, c2 = st.columns(2)
        with c1:
            st.download_button("Download SVG", svg, "diagram.svg", "image/svg+xml",
                               use_container_width=True)
        with c2:
            st.download_button("Download JSON", spec.model_dump_json(indent=2),
                               "diagram.json", "application/json",
                               use_container_width=True)

    elif go:
        st.warning("Enter a description first.")

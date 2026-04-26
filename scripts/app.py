import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
from adapters.llm.gemini_llm import GeminiLLMAdapter
from adapters.rag.pinecone_rag import PineconeRAGAdapter
from adapters.context.file_context import FileContextAdapter
from application.query_use_case import QueryUseCase

st.set_page_config(page_title="Horrocruxes", page_icon="🧙", layout="centered")
st.title("🧙 Horrocruxes")
st.caption("Ask anything about the Harry Potter saga")

@st.cache_resource
def get_handler():
    return QueryUseCase(
        llm=GeminiLLMAdapter(),
        rag=PineconeRAGAdapter(),
        context_store=FileContextAdapter(),
    )

EXAMPLES = [
    "What did Harry use to sneak around Hogwarts at night?",
    "What are all of Voldemort's Horcruxes and how was each destroyed?",
    "Compare the evolution of Snape and Draco Malfoy throughout the saga.",
    "What spells does Hermione use in Prisoner of Azkaban?",
    "Tell me everything about Hogwarts.",
]

query = st.text_input("Your question:", placeholder="Ask about Harry Potter...")

st.caption("Or try an example:")
cols = st.columns(len(EXAMPLES))
for i, (col, example) in enumerate(zip(cols, EXAMPLES)):
    if col.button(f"Q{i+1}", help=example):
        query = example

if query:
    with st.spinner("Searching the chronicles..."):
        result = get_handler().handle(query)

    st.markdown("### Answer")
    st.markdown(result.final_answer)

    with st.expander(f"📚 Books consulted: {result.books_consulted}"):
        for partial in result.partial_answers:
            if partial.answer and "no relevant" not in partial.answer.lower()[:50]:
                st.markdown(f"**{partial.book_title}**")
                st.markdown(partial.answer)
                st.divider()

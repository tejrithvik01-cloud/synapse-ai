import streamlit as st

# Page configuration
st.set_page_config(
    page_title="Synapse AI",
    page_icon="🧠",
    layout="wide"
)

# Main heading
st.title("🧠 Synapse AI")

st.subheader("Your personal AI study assistant")

st.write(
    "Upload your course materials and turn them "
    "into summaries, practice exams, and flashcards."
)

# Course material upload
st.header("Upload Course Materials")

uploaded_file = st.file_uploader(
    "Upload your lecture slides or notes",
    type=["pdf", "pptx", "txt"]
)

if uploaded_file:
    st.success(f"Successfully uploaded: {uploaded_file.name}")

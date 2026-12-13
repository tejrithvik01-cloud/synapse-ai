
import streamlit as st
import re
import random
import os
from collections import Counter
from pypdf import PdfReader
from io import BytesIO
from datetime import datetime


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Synapse AI",
    page_icon="🧠",
    layout="wide"
)


# ==================================================
# CUSTOM STYLING
# ==================================================

st.markdown("""
<style>

.stApp {
    background-color: #0B1120;
    color: #F1F5F9;
}

h1, h2, h3 {
    color: #F8FAFC !important;
    font-weight: 700 !important;
}

p, label {
    color: #CBD5E1;
}

[data-testid="stSidebar"] {
    background-color: #111827;
    border-right: 1px solid #263449;
}

[data-testid="stMetric"] {
    background-color: #172235;
    border: 1px solid #263449;
    padding: 20px;
    border-radius: 12px;
}

[data-testid="stMetricValue"] {
    color: #60A5FA;
    font-weight: 700;
}

.stButton > button {
    background-color: #2563EB;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 8px 18px;
    font-weight: 600;
    transition: 0.2s;
}

.stButton > button:hover {
    background-color: #1D4ED8;
    color: white;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    border-color: #263449;
    border-radius: 12px;
}

hr {
    border-color: #263449;
}

[data-testid="stExpander"] {
    background-color: #111C2E;
    border: 1px solid #263449;
    border-radius: 10px;
}

.synapse-subtitle {
    color: #94A3B8;
    font-size: 15px;
}

.synapse-card {
    background-color: #172235;
    border: 1px solid #263449;
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 12px;
}

.synapse-card h3 {
    margin-top: 0;
}

.synapse-card p {
    color: #94A3B8;
}

</style>
""", unsafe_allow_html=True)


# ==================================================
# SESSION STATE
# ==================================================

defaults = {
    "documents": {},
    "flashcards": [],
    "flashcard_index": 0,
    "flashcard_revealed": False,
    "known_cards": [],
    "flashcards_generated": False,
    "flashcards_generated_count": 0,
    "summaries": {},
    "exam_questions": [],
    "exam_answers": {},
    "exam_submitted": False,
    "exam_recorded": False,
    "exam_history": [],
    "activity_log": [],
    "exam_document": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def log_activity(message):
    timestamp = datetime.now().strftime("%b %d, %I:%M %p")

    st.session_state.activity_log.insert(
        0,
        {
            "message": message,
            "time": timestamp
        }
    )

    st.session_state.activity_log = (
        st.session_state.activity_log[:10]
    )


def clean_text(text):
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_text(text, chunk_size=12000):
    words = text.split()
    chunks = []

    for i in range(0, len(words), chunk_size):
        chunks.append(
            " ".join(words[i:i + chunk_size])
        )

    return chunks


STOP_WORDS = {
    "about", "above", "after", "again", "being", "below",
    "between", "could", "every", "first", "from", "their",
    "there", "these", "those", "through", "which", "would",
    "where", "while", "with", "this", "that", "they",
    "them", "then", "than", "when", "what", "were",
    "have", "will", "also", "into", "such", "some",
    "using", "used", "often", "known", "called", "because",
    "before", "under", "over", "very", "more", "most",
    "many", "much", "each", "other", "only", "same",
    "been", "does", "done", "make", "made", "your",
    "you", "whose", "than", "when", "while"
}


def get_keywords(text):
    words = re.findall(
        r"\b[a-zA-Z]{5,}\b",
        text.lower()
    )

    return [
        word for word in words
        if word not in STOP_WORDS
    ]


# ==================================================
# LOCAL SUMMARY GENERATION
# ==================================================

def generate_local_summary(text, length="Short"):

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text
    )

    sentences = [
        sentence.strip()
        for sentence in sentences
        if len(sentence.split()) >= 5
    ]

    if not sentences:
        return []

    words = get_keywords(text)
    word_frequencies = Counter(words)

    sentence_scores = {}

    for index, sentence in enumerate(sentences):

        sentence_words = get_keywords(sentence)

        score = sum(
            word_frequencies[word]
            for word in sentence_words
        )

        sentence_scores[index] = (
            score / max(len(sentence_words), 1)
        )

    summary_sizes = {
        "Short": 5,
        "Medium": 10,
        "Detailed": 20
    }

    number_of_sentences = min(
        summary_sizes[length],
        len(sentences)
    )

    top_indices = sorted(
        sentence_scores,
        key=sentence_scores.get,
        reverse=True
    )[:number_of_sentences]

    top_indices.sort()

    return [
        sentences[i]
        for i in top_indices
    ]


# ==================================================
# FLASHCARD GENERATION
# ==================================================

def generate_flashcards(text):

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text
    )

    keywords = get_keywords(text)
    frequencies = Counter(keywords)

    flashcards = []
    seen = set()

    patterns = [
        r"(.+?)\s+is defined as\s+(.+)",
        r"(.+?)\s+is the process of\s+(.+)",
        r"(.+?)\s+refers to\s+(.+)",
        r"(.+?)\s+is a type of\s+(.+)",
        r"(.+?)\s+are defined as\s+(.+)",
        r"(.+?)\s+is known as\s+(.+)"
    ]

    for sentence in sentences:

        sentence = sentence.strip()

        if len(sentence.split()) < 7:
            continue

        for pattern in patterns:

            match = re.search(
                pattern,
                sentence,
                re.IGNORECASE
            )

            if not match:
                continue

            term = match.group(1).strip(" ,:")
            definition = match.group(2).strip(" .")

            if len(term.split()) > 7:
                continue

            if len(definition.split()) < 3:
                continue

            if term.lower() in seen:
                continue

            seen.add(term.lower())

            flashcards.append({
                "question": f"What is {term}?",
                "answer": definition
            })

            break

    # Add fill-in-the-blank cards if needed.

    for sentence in sentences:

        sentence = sentence.strip()

        if len(sentence.split()) < 8:
            continue

        sentence_keywords = get_keywords(sentence)

        if not sentence_keywords:
            continue

        candidates = [
            word for word in sentence_keywords
            if frequencies[word] >= 1
        ]

        if not candidates:
            continue

        answer = max(
            candidates,
            key=lambda word: (
                frequencies[word],
                len(word)
            )
        )

        if answer in seen:
            continue

        question_text = re.sub(
            rf"\b{re.escape(answer)}\b",
            "________",
            sentence,
            count=1,
            flags=re.IGNORECASE
        )

        if question_text == sentence:
            continue

        seen.add(answer)

        flashcards.append({
            "question": (
                f"Complete the statement: {question_text}"
            ),
            "answer": answer
        })

        if len(flashcards) >= 30:
            break

    return flashcards[:30]


# ==================================================
# PRACTICE EXAM GENERATION
# ==================================================


def generate_local_questions(text, question_count=5):

    sentences = re.split(
        r"(?<=[.!?])\s+",
        clean_text(text)
    )

    all_keywords = get_keywords(text)
    keyword_frequency = Counter(all_keywords)

    if len(keyword_frequency) < 4:
        return []

    questions = []
    seen_sentences = set()

    for sentence in sentences:

        sentence = sentence.strip()
        words = sentence.split()

        if len(words) < 8 or len(words) > 45:
            continue

        sentence_key = sentence.lower()

        if sentence_key in seen_sentences:
            continue

        sentence_keywords = get_keywords(sentence)

        if not sentence_keywords:
            continue

        answer_candidates = [
            word for word in sentence_keywords
            if len(word) >= 4
        ]

        if not answer_candidates:
            continue

        answer = max(
            answer_candidates,
            key=lambda word: (
                keyword_frequency[word],
                len(word)
            )
        )

        if keyword_frequency[answer] < 2:
            continue

        question_text = re.sub(
            rf"\b{re.escape(answer)}\b",
            "________",
            sentence,
            count=1,
            flags=re.IGNORECASE
        )

        if question_text == sentence:
            continue

        distractors = [
            word for word in keyword_frequency
            if word != answer
            and len(word) >= 4
            and word.isalpha()
        ]

        if len(distractors) < 3:
            continue

        distractors.sort(
            key=lambda word: abs(
                keyword_frequency[word]
                - keyword_frequency[answer]
            )
        )

        candidate_pool = distractors[:min(12, len(distractors))]

        selected_distractors = random.sample(
            candidate_pool,
            3
        )

        options = selected_distractors + [answer]
        random.shuffle(options)

        questions.append({
            "question": question_text,
            "options": options,
            "answer": answer,
            "explanation": (
                f"The original sentence identifies "
                f"{answer} as the correct term."
            )
        })

        seen_sentences.add(sentence_key)

        if len(questions) >= question_count:
            break

    return questions


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

logo_path = "assets/synapse_logo.png"

if os.path.exists(logo_path):
    st.sidebar.image(
        logo_path,
        width=180
    )
else:
    st.sidebar.title("Synapse AI")

st.sidebar.caption(
    "YOUR PERSONAL AI STUDY ASSISTANT"
)

st.sidebar.divider()

page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Dashboard",
        "My Materials",
        "Summaries",
        "Flashcards",
        "Practice Exams"
    ]
)

st.sidebar.divider()

st.sidebar.caption(
    "Synapse AI | Study smarter."
)


# ==================================================
# DASHBOARD
# ==================================================

if page == "Dashboard":

    if os.path.exists(logo_path):

        col1, col2 = st.columns([1, 5])

        with col1:
            st.image(
                logo_path,
                width=110
            )

        with col2:
            st.title("Welcome to Synapse")
            st.markdown(
                '<p class="synapse-subtitle">'
                'Your personal learning workspace.'
                '</p>',
                unsafe_allow_html=True
            )

    else:
        st.title("Welcome to Synapse")
        st.caption(
            "Your personal learning workspace."
        )

    st.divider()

    st.subheader("Your Overview")

    total_documents = len(
        st.session_state.documents
    )

    total_flashcards = (
        st.session_state.flashcards_generated_count
    )

    total_exams = len(
        st.session_state.exam_history
    )

    if st.session_state.exam_history:

        average_score = sum(
            exam["score"]
            for exam in st.session_state.exam_history
        ) / total_exams

        average_score = f"{average_score:.1f}%"

    else:
        average_score = "N/A"

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Documents",
        total_documents,
        help="Total uploaded documents"
    )

    col2.metric(
        "Flashcards Generated",
        total_flashcards
    )

    col3.metric(
        "Exams Completed",
        total_exams
    )

    col4.metric(
        "Average Exam Score",
        average_score
    )

    st.divider()

    left_column, right_column = st.columns(2)

    with left_column:

        st.subheader("Recent Activity")

        if st.session_state.activity_log:

            for activity in st.session_state.activity_log:

                st.markdown(
                    f"""
                    <div class="synapse-card">
                        <strong>{activity["message"]}</strong>
                        <p>{activity["time"]}</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        else:
            st.info(
                "Your recent activity will appear here."
            )

    with right_column:

        st.subheader("Recent Exam Results")

        if st.session_state.exam_history:

            for exam in st.session_state.exam_history[-5:][::-1]:

                st.markdown(
                    f"""
                    <div class="synapse-card">
                        <strong>{exam["document"]}</strong>
                        <h3>{exam["score"]:.1f}%</h3>
                        <p>
                            {exam["correct"]} out of
                            {exam["total"]} correct
                        </p>
                        <p>{exam["date"]}</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

        else:
            st.info(
                "Complete a practice exam to see your results."
            )

    st.divider()

    st.subheader("Quick Access")

    quick1, quick2, quick3 = st.columns(3)

    with quick1:
        st.markdown(
            """
            <div class="synapse-card">
                <h3>📚 My Materials</h3>
                <p>Upload and organize your study documents.</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    with quick2:
        st.markdown(
            """
            <div class="synapse-card">
                <h3>📝 Summaries</h3>
                <p>Turn your materials into concise notes.</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    with quick3:
        st.markdown(
            """
            <div class="synapse-card">
                <h3>🧠 Flashcards</h3>
                <p>Review important concepts and definitions.</p>
            </div>
            """,
            unsafe_allow_html=True
        )


# ==================================================
# MY MATERIALS
# ==================================================

elif page == "My Materials":

    st.title("📚 My Materials")

    st.write(
        "Upload your study materials and organize your documents."
    )

    uploaded_file = st.file_uploader(
        "Upload a PDF document",
        type=["pdf"]
    )

    if uploaded_file is not None:

        file_name = uploaded_file.name

        if file_name not in st.session_state.documents:

            try:

                pdf = PdfReader(
                    BytesIO(uploaded_file.getvalue())
                )

                if pdf.is_encrypted:

                    st.error(
                        "This PDF is password protected."
                    )

                else:

                    pages = []
                    full_text = ""

                    for pdf_page in pdf.pages:

                        page_text = (
                            pdf_page.extract_text() or ""
                        )

                        page_text = clean_text(page_text)

                        pages.append(page_text)

                        full_text += page_text + "\n\n"

                    full_text = clean_text(full_text)

                    st.session_state.documents[file_name] = {
                        "pages": pages,
                        "text": full_text,
                        "words": len(full_text.split())
                    }

                    log_activity(
                        f"Uploaded {file_name}"
                    )

                    st.success(
                        f"{file_name} uploaded successfully!"
                    )

            except Exception as e:

                st.error(
                    f"Could not process PDF: {e}"
                )

    st.divider()

    st.subheader("Your Documents")

    if st.session_state.documents:

        for file_name, document in list(
            st.session_state.documents.items()
        ):

            with st.expander(f"📄 {file_name}"):

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Pages",
                    len(document["pages"])
                )

                col2.metric(
                    "Words",
                    document["words"]
                )

                col3.metric(
                    "Characters",
                    len(document["text"])
                )

                if st.button(
                    "Delete Document",
                    key=f"delete_{file_name}"
                ):

                    del st.session_state.documents[file_name]

                    st.session_state.summaries.pop(
                        file_name,
                        None
                    )

                    st.session_state.flashcards = []
                    st.session_state.flashcard_index = 0
                    st.session_state.flashcard_revealed = False
                    st.session_state.known_cards = []
                    st.session_state.flashcards_generated = False
                    st.session_state.exam_questions = []
                    st.session_state.exam_answers = {}
                    st.session_state.exam_submitted = False
                    st.session_state.exam_recorded = False

                    log_activity(
                        f"Deleted {file_name}"
                    )

                    st.rerun()

                st.subheader("Extracted Text")

                for index, page_text in enumerate(
                    document["pages"],
                    start=1
                ):

                    with st.expander(f"Page {index}"):

                        st.write(
                            page_text if page_text
                            else "No readable text found on this page."
                        )

    else:

        st.info(
            "Upload a PDF to get started."
        )


# ==================================================
# SUMMARIES
# ==================================================

elif page == "Summaries":

    st.title("📝 Summaries")

    st.write(
        "Create summaries from your uploaded study materials."
    )

    if st.session_state.documents:

        selected_document = st.selectbox(
            "Select a document",
            list(st.session_state.documents.keys()),
            key="summary_document"
        )

        summary_length = st.selectbox(
            "Summary Length",
            ["Short", "Medium", "Detailed"]
        )

        summary_format = st.selectbox(
            "Summary Format",
            ["Key Points", "Structured Notes"]
        )

        if st.button(
            "Generate Summary",
            type="primary"
        ):

            document_text = st.session_state.documents[
                selected_document
            ]["text"]

            with st.spinner("Generating your summary..."):

                summary_sentences = generate_local_summary(
                    document_text,
                    summary_length
                )

            st.session_state.summaries[selected_document] = {
                "sentences": summary_sentences,
                "length": summary_length,
                "format": summary_format
            }

            log_activity(
                f"Generated summary for {selected_document}"
            )

            st.success(
                "Summary generated successfully!"
            )

        if selected_document in st.session_state.summaries:

            saved_summary = st.session_state.summaries[
                selected_document
            ]

            st.divider()

            st.subheader("Generated Summary")

            st.caption(
                f"{saved_summary['length']} summary"
            )

            if saved_summary["format"] == "Key Points":

                for sentence in saved_summary["sentences"]:
                    st.markdown(f"- {sentence}")

            else:

                for index, sentence in enumerate(
                    saved_summary["sentences"],
                    start=1
                ):

                    st.markdown(
                        f"**Point {index}**"
                    )

                    st.markdown(sentence)

            st.caption(
                "Local extractive summary. AI API integration is planned for a later stage."
            )

    else:

        st.info(
            "Upload a document in My Materials before generating a summary."
        )


# ==================================================
# FLASHCARDS
# ==================================================

elif page == "Flashcards":

    st.title("🧠 Flashcards")

    st.write(
        "Practice important concepts from your study materials."
    )

    if st.session_state.documents:

        selected_document = st.selectbox(
            "Select a document",
            list(st.session_state.documents.keys()),
            key="flashcard_document"
        )

        if st.button(
            "Generate Flashcards",
            type="primary"
        ):

            document_text = st.session_state.documents[
                selected_document
            ]["text"]

            with st.spinner("Creating flashcards..."):

                cards = generate_flashcards(
                    document_text
                )

            st.session_state.flashcards = cards
            st.session_state.flashcard_index = 0
            st.session_state.flashcard_revealed = False
            st.session_state.known_cards = []
            st.session_state.flashcards_generated = True

            st.session_state.flashcards_generated_count += len(cards)

            log_activity(
                f"Generated {len(cards)} flashcards"
            )

            if cards:
                st.success(
                    f"Generated {len(cards)} flashcards!"
                )
            else:
                st.warning(
                    "No suitable flashcards could be generated from this document."
                )

        if st.session_state.flashcards:

            cards = st.session_state.flashcards

            index = st.session_state.flashcard_index

            index = max(
                0,
                min(index, len(cards) - 1)
            )

            st.session_state.flashcard_index = index

            current_card = cards[index]

            st.divider()

            st.progress(
                (index + 1) / len(cards)
            )

            st.caption(
                f"Card {index + 1} of {len(cards)}"
            )

            with st.container(border=True):

                st.markdown("### Question")

                st.subheader(
                    current_card["question"]
                )

                if st.session_state.flashcard_revealed:

                    st.divider()

                    st.markdown("### Answer")

                    st.write(
                        current_card["answer"]
                    )

                else:

                    if st.button(
                        "Reveal Answer",
                        type="primary"
                    ):

                        st.session_state.flashcard_revealed = True
                        st.rerun()

            st.divider()

            col1, col2, col3 = st.columns(3)

            with col1:

                if st.button(
                    "← Previous",
                    disabled=(index == 0)
                ):

                    st.session_state.flashcard_index -= 1
                    st.session_state.flashcard_revealed = False
                    st.rerun()

            with col2:

                if st.button("I Know This"):

                    if index not in st.session_state.known_cards:

                        st.session_state.known_cards.append(index)

                    if index < len(cards) - 1:

                        st.session_state.flashcard_index += 1
                        st.session_state.flashcard_revealed = False

                    st.rerun()

            with col3:

                if st.button(
                    "Next →",
                    disabled=(index == len(cards) - 1)
                ):

                    st.session_state.flashcard_index += 1
                    st.session_state.flashcard_revealed = False
                    st.rerun()

            st.caption(
                f"Cards marked as known: {len(st.session_state.known_cards)}"
            )

        elif st.session_state.flashcards_generated:

            st.info(
                "No flashcards were generated. Try another document."
            )

        else:

            st.info(
                "Select a document and generate your flashcards."
            )

    else:

        st.info(
            "Upload a document in My Materials before creating flashcards."
        )


# ==================================================
# PRACTICE EXAMS
# ==================================================

elif page == "Practice Exams":

    st.title("📝 Practice Exams")

    st.write(
        "Test your knowledge with questions generated from your documents."
    )

    if st.session_state.documents:

        selected_document = st.selectbox(
            "Select a document",
            list(st.session_state.documents.keys()),
            key="exam_document_select"
        )

        question_count = st.selectbox(
            "Number of Questions",
            [5, 10, 15, 20]
        )

        if st.button(
            "Generate Practice Exam",
            type="primary"
        ):

            document_text = st.session_state.documents[
                selected_document
            ]["text"]

            with st.spinner("Preparing your exam..."):

                questions = generate_local_questions(
                    document_text,
                    question_count
                )

            st.session_state.exam_questions = questions
            st.session_state.exam_answers = {}
            st.session_state.exam_submitted = False
            st.session_state.exam_recorded = False
            st.session_state.exam_document = selected_document

            if questions:

                log_activity(
                    f"Created a practice exam for {selected_document}"
                )

                st.success(
                    f"Created an exam with {len(questions)} questions!"
                )

            else:

                st.warning(
                    "Not enough suitable text was found to create an exam."
                )

        if st.session_state.exam_questions:

            questions = st.session_state.exam_questions

            st.divider()

            st.subheader("Your Practice Exam")

            st.caption(
                f"Document: {st.session_state.exam_document}"
            )

            for index, question in enumerate(
                questions,
                start=1
            ):

                st.markdown(
                    f"**Question {index}**"
                )

                st.write(
                    question["question"]
                )

                if not st.session_state.exam_submitted:

                    selected_answer = st.radio(
                        "Choose your answer:",
                        question["options"],
                        key=f"exam_question_{index}",
                        index=None
                    )

                    if selected_answer is not None:

                        st.session_state.exam_answers[index - 1] = (
                            selected_answer
                        )

                else:

                    selected_answer = (
                        st.session_state.exam_answers.get(
                            index - 1
                        )
                    )

                    correct_answer = question["answer"]

                    if selected_answer == correct_answer:

                        st.success(
                            f"Correct: {correct_answer}"
                        )

                    else:

                        st.error(
                            f"Your answer: {selected_answer or 'Not answered'}"
                        )

                        st.info(
                            f"Correct answer: {correct_answer}"
                        )

                st.divider()

            if not st.session_state.exam_submitted:

                answered_count = len(
                    st.session_state.exam_answers
                )

                st.caption(
                    f"{answered_count} of {len(questions)} questions answered"
                )

                if st.button(
                    "Submit Exam",
                    type="primary"
                ):

                    if answered_count < len(questions):

                        st.warning(
                            "Please answer every question before submitting."
                        )

                    else:

                        st.session_state.exam_submitted = True
                        st.rerun()

            else:

                correct_count = sum(
                    1
                    for index, question in enumerate(
                        questions
                    )
                    if st.session_state.exam_answers.get(index)
                    == question["answer"]
                )

                total_questions = len(questions)

                score = (
                    correct_count / total_questions
                ) * 100

                st.subheader("Exam Results")

                st.metric(
                    "Your Score",
                    f"{score:.1f}%"
                )

                st.write(
                    f"You answered {correct_count} out of "
                    f"{total_questions} questions correctly."
                )

                if not st.session_state.exam_recorded:

                    st.session_state.exam_history.append({
                        "document": st.session_state.exam_document,
                        "score": score,
                        "correct": correct_count,
                        "total": total_questions,
                        "date": datetime.now().strftime(
                            "%b %d, %Y"
                        )
                    })

                    st.session_state.exam_recorded = True

                    log_activity(
                        f"Completed an exam with a score of {score:.1f}%"
                    )

                if st.button("Create Another Exam"):

                    st.session_state.exam_questions = []
                    st.session_state.exam_answers = {}
                    st.session_state.exam_submitted = False
                    st.session_state.exam_recorded = False

                    st.rerun()

    else:

        st.info(
            "Upload a document in My Materials before creating a practice exam."
        )

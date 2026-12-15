import streamlit as st
import json
from supabase import create_client
import re
import math
import random
from collections import Counter
from io import BytesIO
from datetime import datetime

from pypdf import PdfReader


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config( 
    page_title="Synapse AI",
    page_icon="🧠",
    layout="wide"
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem;}
    [data-testid="stMetric"] {
        background: rgba(120, 130, 150, 0.08);
        border: 1px solid rgba(120, 130, 150, 0.18);
        padding: 14px;
        border-radius: 12px;
    }
    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# SESSION STATE
# ============================================================

DEFAULTS = {
    "documents": {},
    "summaries": {},
    "flashcards": [],
    "flashcard_document": None,
    "flashcard_index": 0,
    "flashcard_revealed": False,
    "card_ratings": {},
    "exam_questions": [],
    "exam_answers": {},
    "exam_submitted": False,
    "exam_document": None,
    "exam_history": [],
    "exam_generation": 0,
    "activity_log": []
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

if "db" not in st.session_state:
    st.session_state.db = create_client(
        st.secrets["SUPABASE_URL"],
        st.secrets["SUPABASE_PUBLISHABLE_KEY"]
    )

db = st.session_state.db


if "user_id" not in st.session_state:
    st.title("🧠 Synapse AI")
    st.subheader("Welcome")

    login_tab, signup_tab = st.tabs(["Log In", "Create Account"])

    with login_tab:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            login = st.form_submit_button("Log In")

        if login:
            try:
                response = db.auth.sign_in_with_password({
                    "email": email,
                    "password": password
                })

                if response.user and response.session:
                    st.session_state.user_id = str(response.user.id)
                    st.rerun()
                else:
                    st.error("Login failed. Please try again.")

            except Exception as e:
                st.error(f"Login error: {e}")

    with signup_tab:
        with st.form("signup_form"):
            new_email = st.text_input("Email", key="signup_email")
            new_password = st.text_input(
                "Password",
                type="password",
                key="signup_password"
            )
            signup = st.form_submit_button("Create Account")

        if signup:
            try:
                response = db.auth.sign_up({
                    "email": new_email,
                    "password": new_password
                })

                if response.user and response.session:
                    st.session_state.user_id = str(response.user.id)
                    st.rerun()
                elif response.user:
                    st.success("Check your email to confirm your account.")
                else:
                    st.error("Account creation failed.")

            except Exception:
                st.error("Could not create your account. Please try again.")

    st.stop()

ROW_ID = st.session_state.get("user_id")

def save_progress():
    if not ROW_ID:
        return

    data = {key: st.session_state[key] for key in DEFAULTS}
    snapshot = json.dumps(data, sort_keys=True, default=str)

    if snapshot != st.session_state.get("last_saved"):
        try:
            db.table("app_state").upsert({
                "id": ROW_ID,
                "data": data
            }).execute()

            st.session_state.last_saved = snapshot

        except Exception as e:
            st.error(f"Could not save progress: {e}")

if "loaded" not in st.session_state:
    try:
        rows = (
            db.table("app_state")
            .select("data")
            .eq("id", ROW_ID)
            .execute()
            .data
        )

        if rows:
            for key, value in rows[0]["data"].items():
                if key in DEFAULTS:
                    st.session_state[key] = value

            answers = st.session_state.exam_answers
            st.session_state.exam_answers = (
                {int(k): v for k, v in answers.items()}
                if st.session_state.exam_submitted else {}
            )

        st.session_state.loaded = True

    except Exception as e:
        st.error(f"Could not load your saved progress: {e}")
        st.stop()

save_progress()


# ============================================================
# TEXT PROCESSING
# ============================================================

STOP_WORDS = {
    "about", "above", "after", "again", "against", "being", "below",
    "between", "could", "every", "first", "from", "their", "there",
    "these", "those", "through", "which", "would", "where", "while",
    "with", "this", "that", "they", "them", "then", "than", "when",
    "what", "were", "have", "will", "also", "into", "such", "some",
    "using", "used", "often", "known", "called", "because", "before",
    "under", "over", "very", "more", "most", "many", "much", "each",
    "other", "only", "same", "been", "does", "done", "make", "made",
    "your", "you", "whose", "shall", "might", "must", "should", "can",
    "may", "its", "his", "her", "our", "not", "but", "for", "and",
    "the", "are", "was", "is", "an", "a", "of", "to", "in", "on",
    "at", "by", "as", "or", "if", "it", "be", "we", "he", "she"
}

LOW_VALUE_LINE_PATTERNS = [
    r"^\s*\d+\s*$",
    r"^\s*page\s+\d+(\s+of\s+\d+)?\s*$",
    r"^\s*chapter\s+\d+\s*$",
    r"^\s*©.*$",
    r"^\s*www\.\S+\s*$"
]


def clean_text(text):
    """Normalize common PDF extraction artifacts without rewriting content."""
    if not text:
        return ""

    text = text.replace("\x00", " ")
    text = text.replace("\u00ad", "")
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)
    text = text.replace("\r", "\n")

    cleaned_lines = []
    for raw_line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            continue
        if any(re.match(pattern, line, re.IGNORECASE) for pattern in LOW_VALUE_LINE_PATTERNS):
            continue
        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def get_words(text):
    return re.findall(r"\b[a-zA-Z][a-zA-Z'-]{2,}\b", text.lower())


def get_keywords(text):
    return [
        word for word in get_words(text)
        if word not in STOP_WORDS and len(word) >= 4
    ]

def join_wrapped_lines(text):
    joined = []
    for line in text.split("\n"):
        continues = joined and (
            re.match(r"[a-z(]", line)
            or re.search(r"(,|\(|\b(a|an|the|of|to|and|or|in|is|are|with))$", joined[-1])
        )
        if continues:
            joined[-1] += " " + line
        else:
            joined.append(line)
    return "\n".join(joined)

def split_sentences(text):
    text = join_wrapped_lines(text)
    text = re.sub(r"(?<=[.!?])(?=[A-Z0-9])", " ", text)
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    result = []

    for part in parts:
        sentence = re.sub(r"\s+", " ", part).strip(" •▪●\t")
        words = sentence.split()

        if len(words) < 6 or len(words) > 65:
            continue
        if len(get_keywords(sentence)) < 2:
            continue
        if re.fullmatch(r"[\W\d_]+", sentence):
            continue

        result.append(sentence)

    return result

def log_activity(message):
    st.session_state.activity_log.insert(
        0,
        {
            "message": message,
            "time": datetime.now().strftime("%b %d, %I:%M %p")
        }
    )
    st.session_state.activity_log = st.session_state.activity_log[:8]


def extract_definition_pairs(text, limit=80):
    pairs, seen = [], set()
    patterns = [
        r"^(.{3,60}?)\s+(?:is defined as|are defined as|refers to|is(?= (?:the process|a measure|the amount) of))\s+(.+)$",
        r"^(.{3,60}?)(?:\s+[-–—]\s+|:\s+)(.+)$",  # slide style: Term - meaning
    ]
    for line in join_wrapped_lines(text).split("\n"):
        line = re.sub(r"\b(\w+)( \1\b)+", r"\1", line.strip(" •▪●\t"))
        for pattern in patterns:
            match = re.match(pattern, line, re.IGNORECASE)
            if not match:
                continue
            term = match.group(1).strip()
            definition = match.group(2).strip(" .")
            vague = re.match(r"(the|it|this|these|to|example)\b", term, re.IGNORECASE)
            if (not vague and len(term.split()) <= 6 and len(definition.split()) >= 4
                    and term.lower() not in seen):
                seen.add(term.lower())
                pairs.append({"term": term, "definition": definition[0].upper() + definition[1:]})
            break
    return pairs[:limit]


# ============================================================
# SUMMARIZATION
# ============================================================

def generate_local_summary(text, length="Medium"):
    """
    Extractive summarization using normalized term frequency,
    sentence position, and redundancy reduction.
    """
    sentences = split_sentences(text)
    if not sentences:
        return {"points": [], "terms": []}

    tokens = get_keywords(text)
    frequencies = Counter(tokens)
    if not frequencies:
        return {"points": sentences[:5], "terms": []}

    max_frequency = max(frequencies.values())
    weighted_frequency = {
        word: count / max_frequency
        for word, count in frequencies.items()
    }

    scored = []
    for index, sentence in enumerate(sentences):
        words = get_keywords(sentence)
        if not words:
            continue

        term_score = sum(weighted_frequency.get(word, 0) for word in words)
        term_score /= math.sqrt(len(words))

        position_bonus = 0.10 if index < max(3, len(sentences) * 0.08) else 0
        length_penalty = 0.12 if len(sentence.split()) > 38 else 0
        heading_bonus = 0.08 if sentence.isupper() else 0

        score = term_score + position_bonus + heading_bonus - length_penalty
        scored.append((index, sentence, score, set(words)))

    if not scored:
        return {"points": [], "terms": []}

    sizes = {"Short": 5, "Medium": 10, "Detailed": 18}
    target = sizes.get(length, 10)

    ranked = sorted(scored, key=lambda item: item[2], reverse=True)
    selected = []

    for candidate in ranked:
        _, sentence, score, words = candidate

        redundant = False
        for existing in selected:
            overlap = len(words & existing[3]) / max(1, len(words | existing[3]))
            if overlap > 0.58:
                redundant = True
                break

        if not redundant:
            selected.append(candidate)

        if len(selected) >= target:
            break

    selected.sort(key=lambda item: item[0])

    definition_pairs = extract_definition_pairs(text, limit=12)

    return {
        "points": [item[1] for item in selected],
        "terms": definition_pairs[:8]
    }

    sizes = {"Short": 5, "Medium": 10, "Detailed": 18}
    target = sizes.get(length, 10)

    ranked = sorted(scored, key=lambda item: item[2], reverse=True)
    selected = []

    for candidate in ranked:
        _, sentence, score, words = candidate

        # Avoid selecting sentences that repeat most of an existing point.
        redundant = False
        for existing in selected:
            overlap = len(words & existing[3]) / max(1, len(words | existing[3]))
            if overlap > 0.58:
                redundant = True
                break
        if not redundant:
            selected.append(candidate)

        if len(selected) >= target:
            break

    selected.sort(key=lambda item: item[0])

    definition_pairs = extract_definition_pairs(text, limit=12)
    key_terms = definition_pairs[:8]

    return {
        "points": [item[1] for item in selected],
        "terms": key_terms
    }


# ============================================================
# FLASHCARD GENERATION AND REVIEW
# ============================================================

def generate_flashcards(text, limit=40):
    cards = []
    seen = set()

    # Highest-confidence cards come from explicit definitions.
    for pair in extract_definition_pairs(text, limit=limit):
        question = f"What is {pair['term']}?"
        answer = pair["definition"]
        key = (question.lower(), answer.lower())

        if key not in seen:
            seen.add(key)
            cards.append({
                "id": f"definition_{len(cards)}",
                "question": question,
                "answer": answer,
                "kind": "Definition"
            })

    # Add carefully selected recall cards from sentences containing
    # repeated subject terms. Avoid common words and very short answers.
    
    sentences = split_sentences(text)
    frequencies = Counter(get_keywords(text))

    for sentence in sentences:
        if len(cards) >= limit:
            break

        keywords = get_keywords(sentence)
        candidates = [
            word for word in keywords
            if frequencies[word] >= 2 and len(word) >= 5
        ]

        if not candidates:
            continue

        answer = max(candidates, key=lambda word: (frequencies[word], len(word)))
        if answer in seen:
            continue

        blanked = re.sub(
            rf"\b{re.escape(answer)}\b",
            "________",
            sentence,
            count=1,
            flags=re.IGNORECASE
        )

        if blanked == sentence:
            continue

        # Skip cards where the blank is in an unhelpful grammatical position.
        if len(blanked.split()) < 8:
            continue

        seen.add(answer)
        cards.append({
            "id": f"recall_{len(cards)}",
            "question": f"Complete the statement: {blanked}",
            "answer": answer,
            "kind": "Recall"
        })

    return cards[:limit]


def card_status_counts(cards):
    known = 0
    review = 0
    unseen = 0

    for card in cards:
        status = st.session_state.card_ratings.get(card["id"])
        if status == "known":
            known += 1
        elif status == "review":
            review += 1
        else:
            unseen += 1

    return known, review, unseen


# ============================================================
# PRACTICE QUESTION GENERATION
# ============================================================

def make_numeric_options(answer, unit=""):
    """Create plausible numeric distractors around a calculated result."""
    if answer == 0:
        candidates = [-2, -1, 1, 2]
    else:
        candidates = [
            answer * 0.5,
            answer * 0.75,
            answer * 1.25,
            answer * 2.0,
            answer + 1,
            answer - 1
        ]

    options = []
    for value in candidates:
        if value < 0 and answer >= 0:
            continue
        rounded = round(value, 3)
        label = f"{rounded:g}{unit}"
        if label not in options and not math.isclose(rounded, answer, rel_tol=1e-5, abs_tol=1e-7):
            options.append(label)

    random.shuffle(options)
    correct = f"{round(answer, 3):g}{unit}"
    return (options[:3] + [correct])[:4]


def generate_calculation_questions(text, limit=5):
    """
    Generates numerical practice only for formulas/topics explicitly
    detected in the uploaded material. Values are newly generated.
    """
    lower = text.lower()
    questions = []

    # Molarity: M = moles / liters
    if "molarity" in lower or re.search(r"\bm\s*=\s*n\s*/\s*v\b", lower):
        moles = random.choice([0.20, 0.25, 0.40, 0.50, 0.75, 1.20])
        volume = random.choice([0.50, 1.00, 1.50, 2.00])
        answer = moles / volume
        options = make_numeric_options(answer, " M")
        questions.append({
            "type": "Calculation",
            "question": (
                f"A solution contains {moles:g} mol of solute in "
                f"{volume:g} L of solution. What is its molarity?"
            ),
            "options": options,
            "answer": f"{round(answer, 3):g} M",
            "explanation": (
                                "Use M = n / V. Divide the moles of solute by the "
                "solution volume in liters."
            )
        })

    # Density: d = mass / volume
    if "density" in lower or re.search(r"\bd\s*=\s*m\s*/\s*v\b", lower):
        mass = random.choice([12, 18, 24, 30, 36, 45])
        volume = random.choice([3, 4, 5, 6, 8, 9])
        answer = mass / volume
        options = make_numeric_options(answer, " g/mL")
        questions.append({
            "type": "Calculation",
            "question": (
                f"A sample has a mass of {mass} g and a volume of "
                f"{volume} mL. What is its density?"
            ),
            "options": options,
            "answer": f"{round(answer, 3):g} g/mL",
            "explanation": (
                "Use density = mass / volume. Divide the mass by the volume."
            )
        })

    # Specific heat: q = m c delta T
    if "specific heat" in lower or re.search(r"\bq\s*=\s*m\s*c", lower):
        mass = random.choice([10, 20, 25, 50])
        specific_heat = random.choice([1.0, 2.0, 4.18])
        delta_t = random.choice([5, 10, 15, 20])
        answer = mass * specific_heat * delta_t
        options = make_numeric_options(answer, " J")
        questions.append({
            "type": "Calculation",
            "question": (
                f"A {mass} g sample has a specific heat of "
                f"{specific_heat:g} J/(g·°C). How much heat is needed "
                f"to raise its temperature by {delta_t} °C?"
            ),
            "options": options,
            "answer": f"{round(answer, 3):g} J",
            "explanation": (
                "Use q = m c ΔT. Multiply mass, specific heat, "
                "and the temperature change."
            )
        })

    return questions[:limit]

def generate_local_questions(text, question_count=10):
    """
    Prefer definition-backed concept questions. Use distractors only
    from other extracted definition terms. Add supported calculations.
    """
    questions = []
    pairs = extract_definition_pairs(text, limit=100)

    terms = []
    for pair in pairs:
        term = pair["term"].strip()
        if term and term.lower() not in {item.lower() for item in terms}:
            terms.append(term)

    if len(terms) >= 4:
        random.shuffle(pairs)

        for pair in pairs:
            if len(questions) >= question_count:
                break

            answer = pair["term"]
            distractor_pool = [
                term for term in terms
                if term.lower() != answer.lower()
            ]

            if len(distractor_pool) < 3:
                continue

            # Prefer distractors with similar term length.
            distractor_pool.sort(
                key=lambda term: abs(len(term.split()) - len(answer.split()))
            )
            near_pool = distractor_pool[:min(12, len(distractor_pool))]
            distractors = random.sample(near_pool, 3)
            options = distractors + [answer]
            random.shuffle(options)

            questions.append({
                "type": "Concept",
                "question": f"Which term matches this description?\n\n{pair['definition']}",
                "options": options,
                "answer": answer,
                 "explanation": (
                    f"{answer}: {pair['definition']}"
                )
            })

    remaining = max(0, question_count - len(questions))
    if remaining:
        calculations = generate_calculation_questions(text, limit=remaining)
        questions.extend(calculations)

    random.shuffle(questions)
    return questions[:question_count]
def ask_gemini(text, task):
    from google import genai
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model="gemini-3.8-flash",
        contents=f"{task}\nUse only facts from these notes. Return a JSON list.\n\nNOTES:\n{text[:100000]}",
        config={"response_mime_type": "application/json"},
    )
    return json.loads(response.text)


def ai_flashcards(text):
    try:
        items = ask_gemini(text, "Write 20 study flashcards. Each item has keys: question, answer.")
        return [{"id": f"ai_{i}", "question": c["question"], "answer": c["answer"], "kind": "AI"}
                for i, c in enumerate(items)]
    except Exception as error:
        st.warning(f"AI didn't work, so I used the basic generator. ({error})")
        return generate_flashcards(text)


def ai_questions(text, count):
    try:
        items = ask_gemini(text, f"Write {count} multiple-choice questions. Each item has keys: "
                                 "question, options (4 strings), answer (exactly matching one option), explanation.")
        questions = [{**q, "type": "AI"} for q in items if q["answer"] in q["options"]]
        for q in questions:
            random.shuffle(q["options"])
        return questions[:count]
    except Exception as error:
        st.warning(f"AI didn't work, so I used the basic generator. ({error})")
        return generate_local_questions(text, count)

def ai_summary(text, length):
    count = {"Short": 5, "Medium": 10, "Detailed": 18}[length]
    try:
        points = ask_gemini(text, f"Summarize these lecture notes as {count} clear key points. "
                                  "Each item is a plain string in complete sentences.")
        return {"points": points, "terms": []}
    except Exception as error:
        st.warning(f"AI didn't work, so I used the basic summary. ({error})")
        return generate_local_summary(text, length)

    
# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

st.sidebar.title("Synapse AI")
st.sidebar.caption("Your personal study workspace")

page = st.sidebar.radio(
    "Navigation",
    ["Dashboard", "My Materials", "Summaries", "Flashcards", "Practice Questions"]
)

st.sidebar.divider()
st.sidebar.caption("Local processing is active. AI API integration can be added later.")

if st.sidebar.button("Log Out"):
    db.auth.sign_out()
    for key in ["user_id", "loaded", "last_saved", "db"]:
        st.session_state.pop(key, None)
    st.rerun()


# ============================================================
# DASHBOARD
# ============================================================

if page == "Dashboard":
    st.title("Your Study Dashboard")
    st.write("Your materials, review progress, and practice activity in one place.")

    total_cards = len(st.session_state.flashcards)
    known, review, unseen = card_status_counts(st.session_state.flashcards)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Documents", len(st.session_state.documents))
    col2.metric("Flashcards", total_cards)
    col3.metric("Need review", review)
    col4.metric("Practice Questions", len(st.session_state.exam_history))

    st.subheader("Recent Activity")
    if st.session_state.activity_log:
        for item in st.session_state.activity_log:
            st.write(f"**{item['time']}**  {item['message']}")
    else:
        st.info("Your recent activity will appear here.")

    if st.session_state.exam_history:
        st.subheader("Practice Exam History")
        for result in reversed(st.session_state.exam_history[-5:]):
            st.write(
                f"{result['date']} · {result['document']} · "
                f"{result['score']:.0f}% ({result['correct']}/{result['total']})"
            )


# ============================================================
# MY MATERIALS
# ============================================================

elif page == "My Materials":
    st.title("My Materials")
    st.write("Upload PDF notes, slides, and study guides.")

    uploaded_file = st.file_uploader(
        "Upload a PDF document",
        type=["pdf"],
        help="Text-based PDFs work best. Scanned image-only PDFs may not contain extractable text."
    )

    if uploaded_file is not None:
        file_name = uploaded_file.name

        if file_name not in st.session_state.documents:
            try:
                pdf = PdfReader(BytesIO(uploaded_file.getvalue()))

                if pdf.is_encrypted:
                    st.error("This PDF is password protected.")
                else:
                    pages = []
                    page_texts = []

                    for pdf_page in pdf.pages:
                        page_text = clean_text(pdf_page.extract_text() or "")
                        pages.append(page_text)
                        if page_text:
                            page_texts.append(page_text)

                    full_text = clean_text("\n\n".join(page_texts))

                    if len(full_text.split()) < 20:
                        st.warning(
                            "Very little text could be extracted. This may be a scanned PDF."
                        )
                    else:
                        st.session_state.documents[file_name] = {
                            "pages": pages,
                            "text": full_text,
                            "words": len(full_text.split()),
                            "uploaded": datetime.now().strftime("%b %d, %Y")
                        }
                        log_activity(f"Uploaded {file_name}")
                        st.success(f"{file_name} uploaded successfully.")
            except Exception as error:
                st.error(f"Could not process this PDF: {error}")

    st.divider()
    st.subheader("Your Documents")

    if st.session_state.documents:
        for file_name, document in list(st.session_state.documents.items()):
            with st.expander(file_name):
                c1, c2, c3 = st.columns(3)
                c1.metric("Pages", len(document["pages"]))
                c2.metric("Words", document["words"])
                c3.metric("Characters", len(document["text"]))

                st.caption(f"Uploaded: {document.get('uploaded', 'Unknown date')}")

                if st.button("Delete document", key=f"delete_{file_name}"):
                    del st.session_state.documents[file_name]
                    st.session_state.summaries.pop(file_name, None)

                    if st.session_state.flashcard_document == file_name:
                        st.session_state.flashcards = []
                        st.session_state.flashcard_document = None
                        st.session_state.card_ratings = {}

                    if st.session_state.exam_document == file_name:
                        st.session_state.exam_questions = []
                        st.session_state.exam_answers = {}
                        st.session_state.exam_submitted = False
                        st.session_state.exam_document = None

                    st.rerun()

                with st.expander("Preview extracted text"):
                    st.text(document["text"][:12000])
    else:
        st.info("Upload a PDF to start building your study materials.")


# ============================================================
# SUMMARIES
# ============================================================

elif page == "Summaries":
    st.title("Summaries")
    st.write(
        "Create concise notes by selecting important sentences from your document. "
        "This version uses local extractive processing."
    )

    if not st.session_state.documents:
        st.info("Upload a PDF in My Materials first.")
    else:
        selected_document = st.selectbox(
            "Choose a document",
            list(st.session_state.documents.keys()),
            key="summary_document"
        )
        summary_length = st.selectbox(
            "Summary length",
            ["Short", "Medium", "Detailed"],
            index=1
        )
        summary_format = st.selectbox(
            "Display format",
            ["Key Points", "Structured Notes"]
        )

        if st.button("Generate Summary", type="primary"):
            source_text = st.session_state.documents[selected_document]["text"]
            with st.spinner("Selecting the most informative sentences..."):
                summary = ai_summary(source_text, summary_length)

            st.session_state.summaries[selected_document] = {
                "summary": summary,
                "length": summary_length,
                "format": summary_format,
                "created": datetime.now().strftime("%b %d, %Y %I:%M %p")
            }
            log_activity(f"Generated a summary for {selected_document}")

        saved = st.session_state.summaries.get(selected_document)

        if saved:
            summary = saved["summary"]
            st.divider()
            st.subheader("Generated Summary")
            st.caption(
                f"{saved['length']} summary · Generated {saved['created']}"
            )

            if summary["points"]:
                if saved["format"] == "Key Points":
                    for point in summary["points"]:
                        st.markdown(f"- {point}")
                else:
                    for index, point in enumerate(summary["points"], start=1):
                        st.markdown(f"**Key idea {index}**")
                        st.write(point)
            else:
                st.warning("The PDF did not contain enough readable text to summarize.")

            if summary["terms"]:
                st.subheader("Key Terms Found")
                for item in summary["terms"]:
                    st.markdown(f"**{item['term']}**")
                    st.write(item["definition"])

            st.caption("AI summaries can contain mistakes. Check them against your notes.")


# ============================================================
# FLASHCARDS
# ============================================================

elif page == "Flashcards":
    st.title("Flashcards")
    st.write(
        "Use active recall. Try to answer before revealing the back of each card."
    )

    if not st.session_state.documents:
        st.info("Upload a PDF in My Materials first.")
    else:
        selected_document = st.selectbox(
            "Choose a document",
            list(st.session_state.documents.keys()),
            key="flashcard_document_select"
        )

        if st.button("Generate Flashcards", type="primary"):
            source_text = st.session_state.documents[selected_document]["text"]
            cards = ai_flashcards(source_text)

            st.session_state.flashcards = cards
            st.session_state.flashcard_document = selected_document
            st.session_state.flashcard_index = 0
            st.session_state.flashcard_revealed = False
            st.session_state.card_ratings = {}

            if cards:
                log_activity(f"Generated {len(cards)} flashcards from {selected_document}")
                st.success(f"Created {len(cards)} cards.")
            else:
                st.warning(
                    "No reliable definition or recall cards were found. "
                    "Try a PDF with clearer explanatory sentences."
                )

        if (
            st.session_state.flashcards
            and st.session_state.flashcard_document == selected_document
        ):
            cards = st.session_state.flashcards
            known, review, unseen = card_status_counts(cards)

            st.divider()
            c1, c2, c3 = st.columns(3)
            c1.metric("Know it", known)
            c2.metric("Review again", review)
            c3.metric("Not rated", unseen)

            review_filter = st.radio(
                "Show cards",
                ["All cards", "Review again", "Not rated", "Know it"],
                horizontal=True
            )

            if review_filter == "Review again":
                visible_cards = [
                    card for card in cards
                    if st.session_state.card_ratings.get(card["id"]) == "review"
                ]
            elif review_filter == "Not rated":
                visible_cards = [
                    card for card in cards
                    if card["id"] not in st.session_state.card_ratings
                ]
            elif review_filter == "Know it":
                visible_cards = [
                    card for card in cards
                    if st.session_state.card_ratings.get(card["id"]) == "known"
                ]
            else:
                visible_cards = cards

            if not visible_cards:
                st.info("There are no cards in this group yet.")
            else:
                current_index = min(
                    st.session_state.flashcard_index,
                    len(visible_cards) - 1
                )
                card = visible_cards[current_index]

                st.caption(
                    f"Card {current_index + 1} of {len(visible_cards)} · "
                    f"{card['kind']} · {selected_document}"
                )

                with st.container(border=True):
                    st.subheader("Question")
                    st.markdown(card["question"])

                    if st.session_state.flashcard_revealed:
                        st.divider()
                        st.subheader("Answer")
                        st.write(card["answer"])
                    else:
                        if st.button("Reveal Answer", type="primary"):
                            st.session_state.flashcard_revealed = True
                            st.rerun()

                status = st.session_state.card_ratings.get(card["id"])

                if status == "known":
                    st.success("Marked as known.")
                elif status == "review":
                    st.info("Marked for another review.")

                r1, r2, r3 = st.columns(3)

                with r1:
                    if st.button(
                        "Previous",
                        disabled=current_index == 0,
                        use_container_width=True
                    ):
                        st.session_state.flashcard_index = current_index - 1
                        st.session_state.flashcard_revealed = False
                        st.rerun()

                with r2:
                    if st.button(
                        "I know this",
                        disabled=not st.session_state.flashcard_revealed,
                        use_container_width=True
                    ):
                        st.session_state.card_ratings[card["id"]] = "known"
                        st.session_state.flashcard_index = min(
                            current_index + 1,
                            len(visible_cards) - 1
                        )
                        st.session_state.flashcard_revealed = False
                        st.rerun()

                with r3:
                    if st.button(
                        "Review again",
                        disabled=not st.session_state.flashcard_revealed,
                        use_container_width=True
                    ):
                        st.session_state.card_ratings[card["id"]] = "review"
                        st.session_state.flashcard_index = min(
                            current_index + 1,
                            len(visible_cards) - 1
                        )
                        st.session_state.flashcard_revealed = False
                        st.rerun()

                st.progress(known / max(1, len(cards)))
                st.caption(
                    "Cards marked Review again stay in your review group. "
                    "Progress is kept during the current app session."
                )


# ============================================================
# Practice Questions
# ============================================================

elif page == "Practice Questions":
    st.title("Practice Questions")
    st.write(
        "Questions are built from explicit definitions in your PDF and "
        "calculation patterns the local generator can safely recognize."
    )

    if not st.session_state.documents:
        st.info("Upload a PDF in My Materials first.")
    else:
        selected_document = st.selectbox(
            "Choose a document",
            list(st.session_state.documents.keys()),
            key="exam_document_select"
        )
        question_count = st.selectbox(
            "Number of questions",
            [5, 10, 15, 20],
            index=1
        )

        if st.button("Generate Practice Exam", type="primary"):
            source_text = st.session_state.documents[selected_document]["text"]

            with st.spinner("Building questions from your material..."):
                questions = ai_questions(source_text, question_count)

            st.session_state.exam_questions = questions
            st.session_state.exam_answers = {}
            st.session_state.exam_submitted = False
            st.session_state.exam_document = selected_document
            st.session_state.exam_generation += 1

            if questions:
                log_activity(
                    f"Generated a {len(questions)}-question exam for {selected_document}"
                )
                st.success(f"Created {len(questions)} questions.")
            else:
                st.warning(
                    "The document did not contain enough supported definitions "
                    "or recognized calculation topics. The app will not invent "
                    "questions just to fill the requested count."
                )

        if (
            st.session_state.exam_questions
            and st.session_state.exam_document == selected_document
        ):
            questions = st.session_state.exam_questions
            generation = st.session_state.exam_generation

            st.divider()
            st.subheader("Your Practice Exam")
            st.caption(f"Source: {st.session_state.exam_document}")

            for index, question in enumerate(questions):
                st.markdown(f"**Question {index + 1}. {question['type']}**")
                st.markdown(question["question"])

                if not st.session_state.exam_submitted:
                    selected_answer = st.radio(
                        "Choose your answer",
                        question["options"],
                        key=f"exam_{generation}_{index}",
                        index=None
                    )
                    if selected_answer is not None:
                        st.session_state.exam_answers[index] = selected_answer
                else:
                    user_answer = st.session_state.exam_answers.get(index)
                    if user_answer == question["answer"]:
                        st.success(f"Correct. {question['answer']}")
                    else:
                        st.error(f"Your answer: {user_answer or 'Not answered'}")
                        st.info(f"Correct answer: {question['answer']}")
                    st.caption(f"Explanation: {question['explanation']}")

                st.divider()

            if not st.session_state.exam_submitted:
                answered = len(st.session_state.exam_answers)
                st.caption(f"{answered} of {len(questions)} answered")

                if st.button("Submit Exam", type="primary"):
                    if answered < len(questions):
                        st.warning("Answer every question before submitting.")
                    else:
                        st.session_state.exam_submitted = True
                        st.rerun()
            else:
                correct = sum(
                    st.session_state.exam_answers.get(i) == question["answer"]
                    for i, question in enumerate(questions)
                )
                score = 100 * correct / len(questions)

                st.subheader("Results")
                st.metric("Your Score", f"{score:.1f}%")
                st.write(f"You answered {correct} of {len(questions)} correctly.")

                if not any(
                    item.get("generation") == generation
                    for item in st.session_state.exam_history
                ):
                    st.session_state.exam_history.append({
                        "generation": generation,
                        "document": st.session_state.exam_document,
                        "score": score,
                        "correct": correct,
                        "total": len(questions),
                        "date": datetime.now().strftime("%b %d, %Y")
                    })
                    log_activity(f"Completed a practice exam with {score:.0f}%")

                if st.button("Create Another Exam"):
                    st.session_state.exam_questions = []
                    st.session_state.exam_answers = {}
                    st.session_state.exam_submitted = False
                    st.rerun()

save_progress()






import streamlit as st
import sqlite3
import hashlib
import ollama
from pathlib import Path

# ===============================
# PAGE CONFIGURATION
# ===============================

st.set_page_config(
    page_title="DevPilot AI",
    page_icon="🚀",
    layout="wide"
)

# ===============================
# DATABASE
# ===============================

conn = sqlite3.connect(
    "devpilot.db",
    check_same_thread=False
)

cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    agent TEXT,
    language TEXT,
    question TEXT,
    answer TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS code_library (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    title TEXT,
    language TEXT,
    code TEXT
)
""")

conn.commit()

# ===============================
# SESSION STATE
# ===============================

defaults = {
    "logged_in": False,
    "username": "",
    "page": "Dashboard",
    "messages": [],
    "pending": None,
    "model": "qwen2.5-coder:1.5b",
    "agent": "Code Generator",
    "language": "Python",
    "temperature": 0.3,
    "last_answer": "",
    "last_question": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ===============================
# ATTRACTIVE LIGHT THEME
# ===============================

st.markdown("""
<style>

.stApp {
    background: #FFFFFF;
    color: #151515;
}

[data-testid="stMain"] {
    background: #FFFFFF;
}

[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg,
        #DFFF78,
        #A8DF55
    );
}

h1, h2, h3, h4, p, label {
    color: #151515;
}

.stMarkdown {
    color: #151515;
}

.stButton > button,
.stFormSubmitButton > button {
    background: linear-gradient(
        90deg,
        #FFD93D,
        #92DB4F
    );
    color: #111111;
    border: none;
    border-radius: 12px;
    font-weight: bold;
    min-height: 45px;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
    background: #70C934;
    color: #111111;
    border: 1px solid #428C20;
}

.stTextInput input,
.stTextArea textarea,
.stChatInput textarea {
    background: #FFFFFF !important;
    color: #111111 !important;
    border: 1px solid #78B94B;
    border-radius: 10px;
}

[data-testid="stChatMessage"] {
    background: #F3FAE9;
    color: #111111;
    border: 1px solid #C2DE9A;
    border-radius: 16px;
}

[data-testid="stChatMessageContent"] {
    color: #111111;
}

[data-testid="stCodeBlock"] {
    border-radius: 12px;
}

.hero {
    background: linear-gradient(
        120deg,
        #FFD93D,
        #98E45C
    );
    border-radius: 25px;
    padding: 35px;
    color: #14351C;
    margin-bottom: 20px;
}

.hero h1 {
    font-size: 48px;
    color: #14351C;
}

.hero p {
    color: #14351C;
    font-size: 19px;
}

.agent-card {
    background: #FFFFFF;
    border: 2px solid #C6E79A;
    border-radius: 20px;
    padding: 22px;
    min-height: 170px;
    margin-bottom: 15px;
    box-shadow: 0 4px 12px #0000000D;
}

.agent-card h2 {
    color: #111111;
}

.agent-card p {
    color: #333333;
}

.login-banner {
    background: linear-gradient(
        135deg,
        #FFE263,
        #A8E85D
    );
    border-radius: 24px;
    padding: 30px;
    text-align: center;
    margin-bottom: 20px;
}

.answer-panel {
    background: #FFFFFF;
    border: 2px solid #8DCC54;
    border-radius: 15px;
    padding: 15px;
    margin-top: 10px;
    color: #111111;
}

</style>
""", unsafe_allow_html=True)

# ===============================
# CONSTANTS
# ===============================

agents = {
    "Code Generator":
        "Write complete and executable programs.",

    "Bug Detector":
        "Find bugs and provide corrected code.",

    "Code Explainer":
        "Explain code in simple step-by-step language.",

    "Test Case Generator":
        "Generate normal, invalid and edge test cases.",

    "Code Reviewer":
        "Review code quality, security and readability.",

    "Code Optimizer":
        "Optimize code and explain time and space complexity."
}

languages = [
    "Python", "Java", "C", "C++", "C#",
    "JavaScript", "TypeScript", "HTML",
    "CSS", "SQL", "PHP", "Go", "Rust",
    "Kotlin", "Swift", "Dart", "Ruby",
    "R", "Shell", "Other"
]

# ===============================
# FUNCTIONS
# ===============================

def hash_password(password):
    return hashlib.sha256(
        password.encode()
    ).hexdigest()


def register_user(username, password):

    try:

        cursor.execute(
            "INSERT INTO users(username,password) VALUES (?,?)",
            (username, hash_password(password))
        )

        conn.commit()

        return True

    except sqlite3.IntegrityError:

        return False


def check_login(username, password):

    cursor.execute(
        """
        SELECT username FROM users
        WHERE username=? AND password=?
        """,
        (username, hash_password(password))
    )

    return cursor.fetchone() is not None


def load_history(username):

    cursor.execute(
        """
        SELECT question, answer
        FROM chat_history
        WHERE username=?
        ORDER BY id DESC
        LIMIT 20
        """,
        (username,)
    )

    records = cursor.fetchall()

    messages = []

    for question, answer in reversed(records):

        messages.append({
            "role": "user",
            "content": question
        })

        messages.append({
            "role": "assistant",
            "content": answer
        })

    return messages


def login_success(username):

    st.session_state.logged_in = True
    st.session_state.username = username
    st.session_state.messages = load_history(username)
    st.session_state.page = "Dashboard"

    st.rerun()


def logout():

    st.session_state.logged_in = False
    st.session_state.username = ""
    st.session_state.messages = []
    st.session_state.pending = None
    st.session_state.page = "Dashboard"

    st.rerun()


def save_answer(question, answer):

    cursor.execute(
        """
        INSERT INTO chat_history
        (username, agent, language, question, answer)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            st.session_state.username,
            st.session_state.agent,
            st.session_state.language,
            question,
            answer
        )
    )

    conn.commit()


# ===============================
# LOGIN PAGE
# ===============================

if not st.session_state.logged_in:

    left, middle, right = st.columns([1, 1.4, 1])

    with middle:

        st.markdown("""
        <div class="login-banner">
            <h1>🚀 DevPilot AI</h1>
            <h3>Your AI Development Partner</h3>
            <p>💻 Learn · Build · Debug · Innovate</p>
        </div>
        """, unsafe_allow_html=True)

        # Optional login illustration

        if Path("images/login.png").exists():

            st.image(
                "images/login.png",
                width=350
            )

        sign_in, register = st.tabs([
            "🔐 Sign In",
            "📝 Register"
        ])

        with sign_in:

            with st.form("login_form"):

                username = st.text_input(
                    "Username"
                )

                password = st.text_input(
                    "Password",
                    type="password"
                )

                login = st.form_submit_button(
                    "Sign In",
                    use_container_width=True
                )

                if login:

                    if check_login(
                        username.strip(),
                        password
                    ):

                        login_success(
                            username.strip()
                        )

                    else:

                        st.error(
                            "Incorrect username or password."
                        )

        with register:

            with st.form("registration_form"):

                new_username = st.text_input(
                    "Create username"
                )

                new_password = st.text_input(
                    "Create password",
                    type="password"
                )

                confirm_password = st.text_input(
                    "Confirm password",
                    type="password"
                )

                create_account = st.form_submit_button(
                    "Create Account",
                    use_container_width=True
                )

                if create_account:

                    if not new_username.strip():

                        st.warning(
                            "Enter your username."
                        )

                    elif len(new_password) < 6:

                        st.warning(
                            "Use at least 6 password characters."
                        )

                    elif new_password != confirm_password:

                        st.error(
                            "Passwords do not match."
                        )

                    elif register_user(
                        new_username.strip(),
                        new_password
                    ):

                        st.success(
                            "Account created! Now open Sign In."
                        )

                    else:

                        st.error(
                            "Username already exists."
                        )

        st.divider()

        if st.button(
            "🌟 Continue as Guest",
            use_container_width=True
        ):

            login_success("Guest")

        st.caption(
            "Powered by Ollama and Streamlit"
        )

    st.stop()

# ===============================
# SIDEBAR
# ===============================

st.sidebar.title("🚀 DevPilot AI")

st.sidebar.write(
    f"👤 {st.session_state.username}"
)

pages = [
    "Dashboard",
    "AI Workspace",
    "Chat History",
    "Code Library",
    "Settings"
]

selected_page = st.sidebar.radio(
    "Navigation",
    pages,
    index=pages.index(
        st.session_state.page
    )
)

st.session_state.page = selected_page

st.sidebar.divider()

st.sidebar.write("🤖 AI Model")

st.sidebar.code(
    st.session_state.model
)

if st.sidebar.button(
    "🚪 Logout",
    use_container_width=True
):

    logout()

# ===============================
# DASHBOARD
# ===============================

if selected_page == "Dashboard":

    st.markdown("""
    <div class="hero">
        <h1>Welcome to DevPilot AI 🚀</h1>
        <p>Your intelligent software development assistant.</p>
        <p>Build smarter. Debug faster. Learn better.</p>
    </div>
    """, unsafe_allow_html=True)

    if Path("images/dashboard.png").exists():

        st.image(
            "images/dashboard.png",
            use_container_width=True
        )

    st.subheader("🤖 Explore AI Agents")

    cards = [
        (
            "💻",
            "Code Generator",
            "Generate complete programs."
        ),
        (
            "🐞",
            "Bug Detector",
            "Find and correct coding errors."
        ),
        (
            "📚",
            "Code Explainer",
            "Understand complex programs."
        ),
        (
            "🧪",
            "Test Case Generator",
            "Create test cases and edge cases."
        ),
        (
            "🔍",
            "Code Reviewer",
            "Improve your software quality."
        ),
        (
            "⚡",
            "Code Optimizer",
            "Improve speed and efficiency."
        )
    ]

    for start in range(0, len(cards), 3):

        columns = st.columns(3)

        for column, item in zip(
            columns,
            cards[start:start + 3]
        ):

            emoji, title, description = item

            with column:

                st.markdown(f"""
                <div class="agent-card">
                    <h1>{emoji}</h1>
                    <h3>{title}</h3>
                    <p>{description}</p>
                </div>
                """, unsafe_allow_html=True)

    st.divider()

    if st.button(
        "🚀 Start Coding with AI",
        use_container_width=True
    ):

        st.session_state.page = "AI Workspace"
        st.rerun()

# ===============================
# AI WORKSPACE
# ===============================

elif selected_page == "AI Workspace":

    st.title("💻 AI Workspace")

    st.write(
        "Choose your AI agent and programming language."
    )

    if Path("images/workspace.png").exists():

        st.image(
            "images/workspace.png",
            use_container_width=True
        )

    col1, col2 = st.columns(2)

    with col1:

        st.selectbox(
            "🤖 Choose an AI Agent",
            list(agents.keys()),
            key="agent"
        )

    with col2:

        st.selectbox(
            "🌐 Programming Language",
            languages,
            key="language"
        )

    uploaded_file = st.file_uploader(
        "📁 Upload code or image",
        type=[
            "py", "java", "c", "cpp",
            "js", "html", "css", "sql",
            "txt", "png", "jpg", "jpeg"
        ]
    )

    file_context = ""

    if uploaded_file:

        if uploaded_file.type.startswith("image/"):

            st.image(
                uploaded_file,
                width=400
            )

            st.warning(
                "Your current model does not support image analysis."
            )

        else:

            file_context = uploaded_file.getvalue().decode(
                "utf-8",
                errors="replace"
            )

            st.code(file_context)

    b1, b2 = st.columns(2)

    with b1:

        if st.button("➕ New Chat"):

            st.session_state.messages = []
            st.session_state.pending = None
            st.session_state.last_answer = ""
            st.session_state.last_question = ""

            st.rerun()

    with b2:

        if st.button("🔌 Test AI Connection"):

            try:

                ollama.list()

                st.success(
                    "Ollama connected successfully!"
                )

            except Exception as error:

                st.error(str(error))

    st.divider()

    # DISPLAY PREVIOUS ANSWERS

    for message in st.session_state.messages:

        if message["role"] == "user":

            with st.chat_message(
                "user",
                avatar="👩‍💻"
            ):

                st.markdown(
                    message["content"]
                )

        else:

            with st.chat_message(
                "assistant",
                avatar="🤖"
            ):

                st.markdown(
                    message["content"]
                )

    # QUESTION INPUT

    with st.form(
        "question_form",
        clear_on_submit=True
    ):

        question = st.text_area(
            "✍️ Enter your programming question",
            placeholder="Example: Write a Java two sum program",
            height=120
        )

        submitted = st.form_submit_button(
            "🚀 Generate Answer",
            use_container_width=True
        )

    if submitted:

        if not question.strip():

            st.warning(
                "Please enter your question."
            )

        else:

            if file_context:

                question += (
                    "\n\nUploaded code:\n"
                    + file_context
                )

            st.session_state.pending = question

            st.rerun()

    # GENERATE ANSWER

    if st.session_state.pending:

        current_question = (
            st.session_state.pending
        )

        st.session_state.pending = None

        st.session_state.messages.append({
            "role": "user",
            "content": current_question
        })

        with st.chat_message(
            "user",
            avatar="👩‍💻"
        ):

            st.markdown(current_question)

        with st.chat_message(
            "assistant",
            avatar="🤖"
        ):

            st.markdown(
                "### 🟢 DevPilot AI Response"
            )

            status = st.status(
                "🧠 DevPilot is thinking...",
                expanded=True
            )

            status.write(
                "Step 1: Connecting to Ollama"
            )

            status.write(
                f"Step 2: Loading {st.session_state.model}"
            )

            status.write(
                f"Step 3: Preparing {st.session_state.agent}"
            )

            answer_container = st.empty()

            full_answer = ""

            try:

                stream = ollama.chat(
                    model=st.session_state.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are DevPilot AI. "
                                + agents[st.session_state.agent]
                                + " Use "
                                + st.session_state.language
                                + " when relevant. "
                                + "Provide a clear answer "
                                + "and complete code examples."
                            )
                        },
                        {
                            "role": "user",
                            "content": current_question
                        }
                    ],
                    stream=True,
                    options={
                        "temperature":
                            st.session_state.temperature,
                        "num_ctx": 2048,
                        "num_predict": 768
                    }
                )

                first_token = True

                for chunk in stream:

                    token = chunk[
                        "message"
                    ].get("content", "")

                    if not token:
                        continue

                    if first_token:

                        status.update(
                            label="✍️ Writing your answer...",
                            state="running",
                            expanded=False
                        )

                        first_token = False

                    full_answer += token

                    answer_container.markdown(
                        full_answer + " ▌"
                    )

                if full_answer.strip():

                    # FINAL VISIBLE ANSWER

                    answer_container.markdown(
                        full_answer
                    )

                    # SAVE IN SESSION STATE

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": full_answer
                    })

                    st.session_state.last_question = (
                        current_question
                    )

                    st.session_state.last_answer = (
                        full_answer
                    )

                    save_answer(
                        current_question,
                        full_answer
                    )

                    status.update(
                        label="✅ Answer completed",
                        state="complete",
                        expanded=False
                    )

                    st.success(
                        "Your answer is ready and saved!"
                    )

                    st.download_button(
                        "⬇️ Download Answer",
                        data=full_answer,
                        file_name="devpilot_answer.txt",
                        mime="text/plain"
                    )

                else:

                    st.warning(
                        "Ollama returned an empty answer."
                    )

                    status.update(
                        label="Empty response",
                        state="error"
                    )

            except Exception as error:

                status.update(
                    label="❌ AI generation failed",
                    state="error",
                    expanded=True
                )

                st.error(
                    f"Error: {error}"
                )

                st.info(
                    "Make sure Ollama is running and "
                    "qwen2.5-coder:1.5b is installed."
                )

# ===============================
# CHAT HISTORY
# ===============================

elif selected_page == "Chat History":

    st.title("📜 Chat History")

    cursor.execute(
        """
        SELECT id, agent, language, question, answer
        FROM chat_history
        WHERE username=?
        ORDER BY id DESC
        """,
        (st.session_state.username,)
    )

    history = cursor.fetchall()

    if not history:

        st.info("No previous conversations.")

    for chat_id, agent, language, question, answer in history:

        with st.expander(
            f"💬 {question[:70]}"
        ):

            st.caption(
                f"{agent} | {language}"
            )

            st.write("**Question:**")

            st.write(question)

            st.write("**Answer:**")

            st.markdown(answer)

            if st.button(
                "🗑️ Delete",
                key=f"delete_chat_{chat_id}"
            ):

                cursor.execute(
                    "DELETE FROM chat_history WHERE id=?",
                    (chat_id,)
                )

                conn.commit()

                st.rerun()

# ===============================
# CODE LIBRARY
# ===============================

elif selected_page == "Code Library":

    st.title("📂 Code Library")

    with st.form("library_form"):

        title = st.text_input(
            "Program name"
        )

        language = st.selectbox(
            "Programming language",
            languages
        )

        code = st.text_area(
            "Paste your program",
            height=250
        )

        save = st.form_submit_button(
            "💾 Save Program"
        )

        if save:

            if title and code:

                cursor.execute(
                    """
                    INSERT INTO code_library
                    (username, title, language, code)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        st.session_state.username,
                        title,
                        language,
                        code
                    )
                )

                conn.commit()

                st.success("Program saved!")

            else:

                st.warning(
                    "Enter the program name and code."
                )

    st.divider()

    cursor.execute(
        """
        SELECT id, title, language, code
        FROM code_library
        WHERE username=?
        ORDER BY id DESC
        """,
        (st.session_state.username,)
    )

    programs = cursor.fetchall()

    if not programs:

        st.info("Your library is empty.")

    for program_id, title, language, code in programs:

        with st.expander(
            f"📁 {title} - {language}"
        ):

            st.code(
                code,
                language=language.lower()
            )

            if st.button(
                "Delete Program",
                key=f"delete_program_{program_id}"
            ):

                cursor.execute(
                    "DELETE FROM code_library WHERE id=?",
                    (program_id,)
                )

                conn.commit()

                st.rerun()

# ===============================
# SETTINGS
# ===============================

elif selected_page == "Settings":

    st.title("⚙️ Settings")

    st.text_input(
        "Ollama Model",
        key="model"
    )

    st.slider(
        "AI Creativity",
        min_value=0.0,
        max_value=1.0,
        step=0.1,
        key="temperature"
    )

    st.divider()

    if st.button("Check Installed Models"):

        try:

            result = ollama.list()

            st.success("Ollama is connected!")

            st.write(result)

        except Exception as error:

            st.error(str(error))

    st.subheader("Application Information")

    st.write("**Version:** DevPilot AI v9.0")

    st.write("**Theme:** Yellow, Green and White")

    st.write("**AI Engine:** Ollama")

    st.write("**Database:** SQLite")
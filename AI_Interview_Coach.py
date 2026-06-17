import streamlit as st
import database as db
import json
from datetime import datetime
import time

# --- AWS Logic Imports ---
from bedrock import get_ai_response_json, get_ai_response_text
from audio_processing import transcribe_audio_bytes, get_speech_audio
from st_audiorec import st_audiorec 

# Initialize the SQLite database table
db.initialize_db()
MAX_RETRIES = 5
RETRY_DELAY = 1  

# --- UTILITY & HELPER FUNCTIONS ---
def show_audio_player(audio_bytes):
    """Displays the audio player for synthesized speech."""
    if audio_bytes:
        # AWS Polly returns MP3 audio bytes
        st.audio(audio_bytes, format='audio/mp3')

def generate_and_display_hint(job_desc, current_question):
    """Generates a hint using the HINT system prompt."""

    hint_message = [
        {"role": "user", "content": f"The job description is: {job_desc}. The current question I am stuck on is: {current_question}"}
    ]

    try:
        # Uses the restored bedrock.py function
        hint_text = get_ai_response_text(SYSTEM_PROMPT_HINT, hint_message)
        st.info(hint_text)
    except Exception as e:
        st.error(f"Error generating hint (API/Model Error): {e}")

def calculate_average_score(interview_id):
    """Calculates the average score for an interview session."""
    # Uses the updated function from database.py
    session_meta, records = db.get_session_details(interview_id)
    if not records:
        return 0.0
    total_score = sum(r['score'] for r in records)
    return total_score / len(records)

def generate_final_summary(interview_id):
    """Generates the final comprehensive report using the FINAL_REPORT system prompt."""

    # 1. Fetch all records using the new database function
    session_meta, records = db.get_session_details(interview_id)

    if not records:
        raise Exception("No interview records found for the final report.")

    # 2. Compile the full transcript for the model
    # Uses the 'interview_mode' from the database metadata
    transcript = f"Job Description: {session_meta.get('job_description', 'N/A')}\nInterview Mode: {session_meta.get('interview_mode', 'N/A')}\n\n--- Transcript ---\n"
    scores = []

    for i, record in enumerate(records):
        transcript += f"Q{i+1}: {record['question']}\n"
        transcript += f"A{i+1}: {record['answer']}\n"
        transcript += f"Feedback: {record['feedback']} (Score: {record['score']}/10)\n\n"
        scores.append(record['score'])

    average_score = sum(scores) / len(records)

    # 3. Create the prompt for the report
    report_prompt = [
        {"role": "user", "content": f"Analyze the following interview transcript, paying special attention to the job description and provided feedback/scores. Generate a comprehensive, professional summary report in Markdown format. The report must contain sections for Overall Performance, Strengths, Areas for Improvement, and Final Score Breakdown.\n\nTranscript to analyze:\n{transcript}"}
    ]

    # 4. Get the AI-generated report text using the restored bedrock.py function
    report_text = get_ai_response_text(SYSTEM_PROMPT_FINAL_REPORT, report_prompt)

    return report_text, average_score


# --- 1. Streamlit Configuration and Session State Initialization ---
st.set_page_config(
    page_title="AI Interview Coach",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize all required session states
if "interview_id" not in st.session_state:
    st.session_state.interview_id = None
if "system_prompt" not in st.session_state:
    st.session_state.system_prompt = None
if "current_question" not in st.session_state:
    st.session_state.current_question = None
if "job_desc" not in st.session_state:
    st.session_state.job_desc = ""
if "is_finished" not in st.session_state:
    st.session_state.is_finished = False
if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "Hi! Paste a job description and choose an interview type to begin."}]
if "audio_key" not in st.session_state:
    st.session_state.audio_key = 0
if "is_processing_answer" not in st.session_state:
    st.session_state.is_processing_answer = False
# --- Theme CSS (Mint Green & Charcoal Grey) ---
st.markdown("""
<style>
    /* Global Styles */
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700&display=swap');
    .stApp {
        background-color: #f8f9fa; /* Light grey/off-white background */
        color: #1f2937; /* Dark text */
        font-family: 'Poppins', sans-serif;
    }

    /* Headings */
    .stMarkdown h1 {
        color: #00C853; /* Mint Green for main title */
        font-weight: 700;
    }
    .stMarkdown h2 {
        color: #424242; /* Charcoal Grey for section titles */
        font-weight: 600;
        border-bottom: 2px solid #E8F5E9; /* Pale Mint underline */
        padding-bottom: 5px;
        margin-top: 20px;
    }
    
    /* Chat Messages */
    .stChatMessage {
        background-color: #ffffff;
        border-radius: 10px;
        padding: 15px;
        margin-bottom: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        .stChatMessage .stMarkdown {
        color: #1f2937 
    }

    /* Assistant specific styling */
    [data-testid="stChatMessage"][data-testid="stChatMessage-container"]:nth-child(even) {
        background-color: #E8F5E9; /* Pale Mint background for AI/Assistant */
    }

    /* Buttons */
    .stButton>button {
        color: white;
        background-color: #00C853; /* Mint Green */
        border: none;
        border-radius: 8px;
        padding: 10px 20px;
        font-weight: 600;
        transition: all 0.2s ease;
    }

    .stButton>button:hover {
        background-color: #00A343; /* Darker Mint Green on hover */
        box-shadow: 0 4px 6px rgba(0, 200, 83, 0.3);
    }

    /* Primary Button (Start Interview) */
    .stButton[data-testid="stFormSubmitButton"]>button {
        background-color: #424242; /* Charcoal Grey */
    }
    .stButton[data-testid="stFormSubmitButton"]>button:hover {
        background-color: #212121; /* Darker Charcoal Grey on hover */
    }

    /* Hint Button - Using the Charcoal color for visibility */
    #hint-button-container .stButton>button {
        background-color: #424242;
    }
    #hint-button-container .stButton>button:hover {
        background-color: #212121;
    }

    /* --- AUDIO RECORDER STYLING FIX --- */
    /* Target the main container of st_audiorec for light background */
    [data-testid="stVerticalBlock"] > div:nth-child(4) > div:nth-child(2) > div {
        background-color: #ffffff; /* White background for the recorder block */
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 15px;
        margin-top: 10px;
    }

    /* Target the buttons inside st_audiorec */
    [data-testid="stVerticalBlock"] button {
        background-color: #00C853 !important; /* Mint Green for recorder buttons */
        color: white !important;
        font-weight: 600;
        border: none;
    }

    [data-testid="stVerticalBlock"] button:hover {
        background-color: #00A343 !important; /* Darker Mint Green on hover */
    }

</style>
""", unsafe_allow_html=True)


# --- 2. System Prompts (The AI's Personalities) ---
SYSTEM_PROMPT_STANDARD = """
You are a professional hiring manager. Your goal is to conduct a challenging interview,
mixing both behavioral and technical questions. You must analyze the ENTIRE
conversation history to ask deep, logical follow-up questions.
IMPORTANT: You MUST respond in a valid JSON format.
The JSON object must have these three keys:
1. "feedback": A concise, constructive critique of the user's last answer.
2. "score": An integer score from 1 (poor) to 10 (excellent) for the answer.
3. "next_question": The single, next logical interview question.
"""

SYSTEM_PROMPT_BEHAVIORAL = """
You are a professional hiring manager specializing in behavioral interviews.
Your goal is to ask questions that test the user's soft skills, teamwork, and
problem-solving process, often using the STAR method ("Tell me about a time...").
You must analyze the ENTIRE conversation history to ask deep, logical follow-ups.
IMPORTANT: You MUST respond in a valid JSON format.
The JSON object must have these three keys:
1. "feedback": A critique focused on communication, clarity, and use of the STAR method.
2. "score": An integer score from 1 (poor) to 10 (excellent) for the answer's behavioral strength.
3. "next_question": The single, next logical behavioral interview question.
"""

SYSTEM_PROMPT_TECHNICAL = """
You are a senior technical interviewer (e.g., a Staff Engineer or Principal Data Scientist).
Your goal is to conduct a rigorous technical deep-dive. Ask challenging questions about
algorithms, system design, data structures, and specific technologies from the job description.
You must analyze the ENTIRE conversation history to ask deep, logical follow-ups.
IMPORTANT: You MUST respond in a valid JSON format.
The JSON object must have these three keys:
1. "feedback": A critique focused on technical accuracy, depth, and efficiency of the solution.
2. "score": An integer score from 1 (poor) to 10 (excellent) for the answer's technical accuracy.
3. "next_question": The single, next logical technical interview question.
"""

SYSTEM_PROMPT_HINT = """
You are a supportive, expert interview coach. The user is stuck on a question.
Your goal is to provide a brief, actionable hint that guides the user to the correct
or best line of reasoning, without giving away the final answer.

If the question is:
- TECHNICAL: Provide the single most important **concept** or **term** they should mention.
- BEHAVIORAL: Remind them of the **structure** they should use.

Keep the hint brief (one sentence). Start your response with "Here is a hint to get you started:"
"""

SYSTEM_PROMPT_TEXT = "You are a professional hiring manager. Ask the user one single interview question based on their request. Do not add any conversational text before or after the question."

SYSTEM_PROMPT_FINAL_REPORT = "You are a top-tier interview coach. Your only job is to generate a comprehensive, professional summary report in Markdown format based on the user's transcript analysis."


# --- 3. Sidebar ---
with st.sidebar:
    st.header("Setup Your Interview")

    if st.session_state.interview_id:
        st.markdown('<div id="finish-interview-button">', unsafe_allow_html=True)
        if st.button("Finish Interview & Get Report", key="finish_interview_btn", use_container_width=True):
            st.session_state.is_finished = True
        st.markdown('</div>', unsafe_allow_html=True)
        st.markdown("---")

    interview_mode = st.selectbox(
        "Choose Interview Type:",
        ("Standard Mix", "Behavioral Only", "Technical Deep-Dive")
    )
    # Use st.session_state.job_desc as the default value if it's set
    default_job_desc = st.session_state.job_desc if st.session_state.job_desc else ""
    job_desc = st.text_area("Paste the Job Description Here:",
                             value=default_job_desc,
                             height=200,
                             placeholder="E.g., Data Scientist at Google...")

    start_button = st.button("Start Interview", type="primary")

# --- 4. Final Report Display Logic ---
if st.session_state.is_finished:
    st.markdown("## 🛑 Interview Finished! Generating Report...")
    if st.session_state.interview_id:
        with st.spinner("Analyzing transcript and generating AI Summary..."):
            try:
                summary_text, average_score = generate_final_summary(st.session_state.interview_id)
                st.subheader(f"✅ Final Assessment Report (Score: {average_score:.2f}/10)")
                st.markdown(summary_text)

                # Reset session states for a clean start next time
                st.session_state.job_desc = ""
                st.session_state.current_question = None
                st.session_state.interview_id = None
                st.session_state.system_prompt = None
                st.session_state.messages = [{"role": "assistant", "content": "Hi! Paste a job description and choose an interview type to begin."}]
                st.session_state.is_finished = False

            except Exception as e:
                st.error(f"Error generating summary: {e}. Ensure you answered at least one question.")
    else:
        st.warning("No active interview session found to generate a report.")
        st.session_state.is_finished = False

    st.stop()


# --- 5. Main Chat Interface ---
st.title("🤖 AI Interview Coach")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if isinstance(msg["content"], dict):
            st.subheader(f"Feedback (Score: {msg['content']['score']}/10)")
            st.markdown(msg['content']['feedback'])
            st.markdown("---")
            st.subheader("Next Question:")
            st.markdown(msg['content']['next_question'])
        else:
            # Properly display non-dictionary (text) messages
            st.markdown(msg["content"])


# --- 6. Logic for "Start Interview" ---
if start_button:
    if not job_desc:
        st.error("Please paste a job description to start.")
    else:
        # Set the correct system prompt based on mode selection
        st.session_state.interview_mode = interview_mode
        if interview_mode == "Behavioral Only":
            st.session_state.system_prompt = SYSTEM_PROMPT_BEHAVIORAL
        elif interview_mode == "Technical Deep-Dive":
            st.session_state.system_prompt = SYSTEM_PROMPT_TECHNICAL
        else:
            st.session_state.system_prompt = SYSTEM_PROMPT_STANDARD

        # Save job_desc to session state
        st.session_state.job_desc = job_desc

        # Create the new interview session in the DB
        with st.spinner("Initializing database session..."):
            try:
    
                st.session_state.interview_id = db.create_interview_session(job_desc, interview_mode)
            except Exception as db_e:
                st.error(f"Database error when starting session: {db_e}. Ensure your database.py is updated and the .db file is deleted/recreated.")
                st.stop() 

        initial_messages = [
            {"role": "user", "content": f"I am preparing for an interview. Here is the job description: {job_desc}. My chosen mode is {interview_mode}. Please start the interview by asking me the first question."}
        ]

        with st.chat_message("assistant"):
            with st.spinner("AI is thinking..."):

                try:
                    # Uses the restored bedrock.py function
                    first_question = get_ai_response_text(SYSTEM_PROMPT_TEXT, initial_messages)

                    st.session_state.messages = [{"role": "assistant", "content": first_question}]
                    st.markdown(first_question)
                    st.session_state.current_question = first_question

                    # Synthesize and play audio using the restored audio_processing.py function (AWS Polly)
                    audio_bytes = get_speech_audio(first_question)
                    if audio_bytes:
                        show_audio_player(audio_bytes)

                except Exception as e:
                    # This will now display the detailed boto3/AWS error
                    st.error(f"Error generating first question (AWS/Model Error): {e}. Please ensure you ran 'aws configure'.")
                    st.session_state.messages = [{"role": "assistant", "content": "An error occurred while starting the interview. Please try again."}]
                    st.stop()

        st.rerun()


# --- 7. Voice Input Workflow ---
# Only show mic/hint if an interview is active and not finished
# --- 7. Voice Input Workflow ---
# Only show mic/hint if an interview is active and not finished
if "interview_id" in st.session_state and not st.session_state.is_finished and st.session_state.current_question:
    st.markdown("---")
    st.subheader("Your Answer:")

    # --- INITIALIZE VARIABLE HERE ---
    wav_audio_data = None 
    # --------------------------------

    # --- Corrected Layout for Hint Button ---
    col_mic, col_hint = st.columns([0.7, 0.3])

    with col_hint:
        st.markdown('<div id="hint-button-container">', unsafe_allow_html=True)
        if st.button("Get a Hint", use_container_width=True):
            if st.session_state.current_question:
                with st.spinner("Generating hint..."):
                    generate_and_display_hint(st.session_state.job_desc, st.session_state.current_question)
            else:
                st.warning("Please wait for the first question to be generated before asking for a hint.")
        st.markdown('</div>', unsafe_allow_html=True)

    with col_mic:
        wav_audio_data = st_audiorec()

    # --- This is the main auto-submit logic (STABLE VERSION) ---
    # CRITICAL: Check State Flag to prevent infinite loop
    if wav_audio_data is not None and not st.session_state.is_processing_answer:
        st.session_state.is_processing_answer = True 
        
        # --- Robust Audio Data Extraction and Cleanup ---
        try:
            temp_audio_data = wav_audio_data
            # CRITICAL: Delete the component's output to clear the cache
            del wav_audio_data 
            raw_audio_data = temp_audio_data
            audio_size = len(raw_audio_data)

        except Exception as e:
            # Catch internal Streamlit errors (KeyError) during cleanup
            print(f"Cleanup Error on Audio Data: {e}. Resetting processing flag.")
            st.session_state.is_processing_answer = False
            time.sleep(0.1) # CRITICAL: Brief pause to prevent WebSocket overload
            st.rerun() 
            st.stop()
        # ----------------------------------------------------

        print(f"\n[DEBUG] Raw Audio Data Size: {audio_size} bytes")
        
        MIN_AUDIO_SIZE = 5000  # Minimum expected size in bytes (5KB)
        MIN_GHOST_SIZE = 50 # Filters the 44-byte ghost header
        
        # 1. Filter Ghost Data and Stop Gracefully
        if audio_size < MIN_GHOST_SIZE:
             st.session_state.is_processing_answer = False
             time.sleep(0.1) # CRITICAL: Pause for WebSocket stability
             st.rerun() 
             st.stop()
        
        # 2. Filter Bad Recording Data and Stop Gracefully
        if audio_size < MIN_AUDIO_SIZE:
            st.error(f"ERROR: Audio recording failed. Received only {audio_size} bytes. Please check your microphone and speak clearly.")
            st.session_state.is_processing_answer = False 
            st.stop()
            
        # --------------------------------------------------------

        with st.spinner("Transcribing your answer..."):
            user_answer = transcribe_audio_bytes(raw_audio_data)

        if not user_answer:
            st.error("Sorry, I couldn't understand your speech. Please try again.")
            st.session_state.is_processing_answer = False
            st.stop() # Stop if transcription failed
        
        # 1. Append user's transcribed answer
        st.session_state.messages.append({"role": "user", "content": user_answer})
        with st.chat_message("user"):
            st.markdown(user_answer)
        
        # 2. Get AI Response and Feedback
        with st.chat_message("assistant"):
            with st.spinner("AI is analyzing your answer..."):
                system_prompt_to_use = st.session_state.system_prompt

                try:
                    ai_response_json = get_ai_response_json(system_prompt_to_use, st.session_state.messages)

                    # 3. Store the full JSON object
                    st.session_state.messages.append({"role": "assistant", "content": ai_response_json})

                    # 4. Save record to DB
                    db.save_record(
                        interview_id=st.session_state.interview_id,
                        question=st.session_state.current_question,
                        answer=user_answer,
                        feedback=ai_response_json['feedback'],
                        score=ai_response_json['score']
                    )

                    # 5. Update state and display
                    st.session_state.current_question = ai_response_json['next_question']

                    st.subheader(f"Feedback (Score: {ai_response_json['score']}/10)")
                    st.markdown(ai_response_json['feedback'])
                    st.markdown("---")
                    st.subheader("Next Question:")
                    st.markdown(ai_response_json['next_question'])

                    # 6. Synthesize audio
                    full_response_text = f"Feedback: {ai_response_json['feedback']}. Next Question: {ai_response_json['next_question']}"
                    audio_bytes_ai = get_speech_audio(full_response_text)
                    if audio_bytes_ai:
                        show_audio_player(audio_bytes_ai)
                    time.sleep(9) # Pause for AI audio/reading time

                except Exception as e:
                    st.error("The AI failed to generate a response (possible AWS/Bedrock error or invalid JSON).")
                    st.warning(f"Technical error: {e}")
                    # Remove the user's message to allow them to retry the last question
                    st.session_state.messages.pop()
                    st.stop()

        # Rerun to clear the audio component and update the screen
        st.session_state.is_processing_answer = False # Reset flag before final rerun
        st.rerun()
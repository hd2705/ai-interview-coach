import streamlit as st
import database as db
import pandas as pd
from datetime import datetime

# --- MINT GREEN & CHARCOAL GREY CSS STYLING (Matching the main app) ---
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

    /* Info Boxes (Session Details) */
    .st-emotion-cache-1f8k1a9, .st-emotion-cache-1f8k1a9 > div { /* Target st.info boxes */
        background-color: #E8F5E9 !important; /* Very Pale Mint background */
        border-left: 6px solid #00C853 !important; /* Mint Green Accent Bar */
        border-radius: 8px;
        color: #1f2937 !important;
        font-weight: 500;
    }
    
    /* Metrics */
    .stMetric > div > div:first-child { /* Metric Value */
        color: #00C853; /* Mint Green */
        font-weight: 700;
        font-size: 2em;
    }
    .stMetric > div > div:nth-child(2) { /* Metric Label */
        color: #424242; /* Charcoal Grey */
    }

    /* Code Block (Answer Display) */
    .stCodeBlock {
        background-color: #424242; /* Charcoal Grey */
        color: #E8F5E9; /* Pale Mint text */
        border-radius: 8px;
        border: 1px solid #212121;
    }
    
    /* Expander (Q&A Details) */
    .streamlit-expanderHeader {
        background-color: #ffffff;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        margin-top: 10px;
        font-weight: 600;
    }
    .streamlit-expanderContent {
        background-color: #ffffff;
        border: 1px solid #e0e0e0;
        border-top: none;
        border-radius: 0 0 8px 8px;
        padding-top: 0;
    }
    
</style>
""", unsafe_allow_html=True)


# Configure page settings
st.set_page_config(layout="wide")
st.title("📚 My Progress & History")
st.markdown("Review your past interview sessions, scores, and feedback.")

# Get all sessions from the database
sessions = db.get_all_sessions()

if not sessions:
    st.info("You haven't completed any interview sessions yet. Start one on the main page!")
else:
    # Convert list of dictionaries to a DataFrame for easy display and manipulation
    df = pd.DataFrame(sessions)
    
    # Format the start time for better display
    df['start_time_formatted'] = df['start_time'].apply(lambda x: db.format_datetime(x))
    
    # Calculate an overall score if questions were answered
    df['average_score_display'] = df.apply(
        lambda row: f"{row['average_score']:.1f} / 10" if row['question_count'] > 0 else "N/A",
        axis=1
    )

    # --- Display Summary Table ---
    st.subheader("All Interview Sessions")
    
    display_df = df[['id', 'start_time_formatted', 'interview_mode', 'question_count', 'average_score_display', 'average_score']]
    display_df.columns = ['ID', 'Date Started', 'Type', 'Questions Answered', 'Avg. Score Text', 'Avg. Score']
    
    # Use a customized data editor for better appearance
    # NOTE: The 'disabled=True' keyword was removed from st.column_config to fix the launch error.
    st.data_editor(
        display_df,
        column_config={
            "ID": st.column_config.TextColumn("ID"),
            "Date Started": st.column_config.TextColumn("Date Started"),
            "Type": st.column_config.TextColumn("Type"),
            "Questions Answered": st.column_config.NumberColumn("Questions Answered"),
            "Avg. Score Text": st.column_config.TextColumn("Avg. Score"),
            # Use the raw score for the progress bar
            "Avg. Score": st.column_config.ProgressColumn("Avg. Score Bar", help="Average Score (0-10)", format="%f", min_value=0, max_value=10, width="medium")
        },
        hide_index=True,
        key="sessions_table_editor",
        # Select only the columns we want to show, excluding the raw score column used for the bar
        column_order=['ID', 'Date Started', 'Type', 'Questions Answered', 'Avg. Score Text', 'Avg. Score']
    )

    st.markdown("---")
    st.subheader("Session Details")

    # --- Detail View Selector ---
    session_ids = df['id'].tolist()
    
    # Allow user to select a session ID to view details
    selected_id = st.selectbox(
        "Select a Session ID to view detailed history:",
        options=session_ids,
        format_func=lambda x: f"Session {x} - {df[df['id'] == x]['start_time_formatted'].iloc[0]}"
    )

    if selected_id:
        session_meta, records = db.get_session_details(selected_id)

        st.info(f"**Job Description:** {session_meta['job_desc']}")
        st.info(f"**Interview Type:** {session_meta['interview_mode']}")
        
        if not records:
            st.warning("No questions were recorded for this session.")
        else:
            total_score = sum(r['score'] for r in records)
            avg_score = total_score / len(records)
            st.metric("Overall Session Average Score", f"{avg_score:.2f} / 10")
            
            # --- Display Individual Records ---
            for i, record in enumerate(records):
                with st.expander(f"Q{i+1}: {record['question']}", expanded=False):
                    
                    col_q_time, col_q_score = st.columns([0.7, 0.3])
                    
                    with col_q_time:
                        st.caption(f"Answered: {db.format_datetime(record['timestamp'])}")

                    with col_q_score:
                        # Use st.metric for the score again for consistent look
                        st.metric("Score", f"{record['score']} / 10")
                        
                    st.markdown("#### **Your Answer:**")
                    st.code(record['answer'], language='text')

                    st.markdown("#### **AI Feedback:**")
                    st.markdown(record['feedback'])
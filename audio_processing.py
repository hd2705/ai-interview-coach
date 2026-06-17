import boto3
import whisper
import tempfile
import os

# Load the whisper model (medium is still specified)
# This will download the model the first time you run it
print("Loading Whisper model...")
# Keep the model as 'medium' as requested
whisper_model = whisper.load_model("medium")
print("Whisper model loaded.")

# Initialize Polly client
polly_client = boto3.client('polly', region_name='us-east-1')

def transcribe_audio_bytes(audio_bytes):
    """
    Transcribes audio bytes using OpenAI's Whisper model.
    Includes a debug print statement.
    """
    # Save audio bytes to a temporary file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_file:
        tmp_file.write(audio_bytes)
        temp_file_path = tmp_file.name

    try:
        # Transcribe the audio file
        result = whisper_model.transcribe(temp_file_path, fp16=False)
        transcription = result["text"]
        
        # --- DEBUG LINE ADDED ---
        print(f"\n[DEBUG] Whisper Output: '{transcription}'") 
        # ------------------------
        
    except Exception as e:
        print(f"Error during transcription: {e}")
        transcription = ""
    finally:
        # Clean up the temporary file
        os.remove(temp_file_path)

    return transcription

def get_speech_audio(text):
    """
    Converts text to speech audio bytes using AWS Polly (unchanged).
    """
    try:
        response = polly_client.synthesize_speech(
            Text=text,
            OutputFormat='mp3',
            VoiceId='Joanna' # A standard, clear voice
        )
        return response['AudioStream'].read()
    except Exception as e:
        print(f"Error with Polly: {e}")
        return None

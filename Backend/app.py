import os
import traceback
import subprocess
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from gtts import gTTS

import whisper
from transformers import pipeline
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# --- Flask App Setup ---
app = Flask(__name__, static_folder='../frontend')
CORS(app)

UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

AUDIO_RESPONSE_FOLDER = os.path.join(app.static_folder, 'audio_responses')
if not os.path.exists(AUDIO_RESPONSE_FOLDER):
    os.makedirs(AUDIO_RESPONSE_FOLDER)

# --- Load Whisper Model ---
WHISPER_MODEL_SIZE = "tiny"
whisper_model = whisper.load_model(WHISPER_MODEL_SIZE)

# --- Load sentiment pipeline ---
sentiment_pipeline = pipeline("sentiment-analysis", model="distilbert/distilbert-base-uncased-finetuned-sst-2-english", revision="714eb0f")

# --- OpenAI client ---
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY not set. Please add it to your environment or .env file.")
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# --- Hard-coded ffmpeg path ---
FFMPEG_PATH = r"C:\ffmpeg-2025-10-09-git-469aad3897-full_build\bin\ffmpeg.exe"

# --- Helper: Convert audio to WAV using ffmpeg ---
def convert_to_wav(input_path, output_path):
    try:
        print("Using ffmpeg at:", FFMPEG_PATH)
        result = subprocess.run(
            [FFMPEG_PATH, "-y", "-i", input_path, output_path],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        print("ffmpeg output:", result.stderr.decode())
        return True
    except Exception as e:
        print(f"Error converting audio: {e}")
        return False

# --- Transcribe with Whisper ---
def transcribe_audio_local(audio_path, language_code=None):
    print(f"--- Transcribing audio locally with Whisper ({WHISPER_MODEL_SIZE}) ---")
    result = whisper_model.transcribe(
        audio_path, language=language_code if language_code != "en" else None
    )
    print("Transcription:", result["text"])
    return result["text"]

# --- Sentiment Analysis ---
def analyze_sentiment(text):
    print("--- Analyzing sentiment ---")
    sentiment = sentiment_pipeline(text)[0]
    print("Sentiment:", sentiment)
    return sentiment['label'], sentiment['score']

# --- NEW: AI-Powered Crisis Detection ---
def is_crisis_situation(text):
    """
    Uses OpenAI to analyze the user's text for signs of crisis,
    even without explicit keywords.
    """
    print("--- Checking for crisis situation with AI ---")
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": (
                    "You are a crisis detection classifier. Analyze the user's text. "
                    "Determine if the user is expressing suicidal thoughts, self-harm intentions, "
                    "or is in a severe mental health crisis. "
                    "Respond with only one word: 'YES' or 'NO'."
                )},
                {"role": "user", "content": text}
            ],
            max_tokens=3,
            temperature=0.0 # Make the response deterministic
        )
        decision = response.choices[0].message.content.strip().upper()
        print(f"AI Crisis Assessment: {decision}")
        return decision == "YES"
    except Exception as e:
        print(f"Error during AI crisis detection: {e}")
        # In case of an API error, we default to False and rely on keyword matching.
        return False

# --- Chatbot Response (OpenAI only) ---
def get_chatbot_response(user_text, sentiment_label):
    print("--- Generating empathetic response with OpenAI ---")

    # Layer 1: AI-powered intent detection for implicit crisis situations
    is_crisis = is_crisis_situation(user_text)

    # Layer 2: Keyword-based safety net for explicit crisis situations
    crisis_keywords = [
        "suicide", "kill myself", "want to die", "don't want to live",
        "self-harm", "end it all", "can't go on", "hopeless"
    ]
    has_crisis_keyword = any(keyword in user_text.lower() for keyword in crisis_keywords)

    # If either layer detects a crisis, provide help immediately
    if is_crisis or has_crisis_keyword:
        return ("It sounds like you are going through a very difficult time. Please know that help is available and you are not alone. "
                "I strongly encourage you to reach out to a professional right away. You can connect with someone 24/7. "
                "Here are some helpline numbers in India: Vandrevala Foundation at 9999666555 or Aasra at 9820466726. Please call them.")

    # If no crisis is detected, proceed with the standard empathetic response
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content":
                    "- You are a supportive, empathetic mental wellness assistant. "
                    "- Make sure you sound natural like a human and empathize with the user."
                    "- Always format your responses in a clear, organized way:\n"
                    "- Use numbered or bulleted lists where appropriate.\n"
                    "- Keep each point on its own line.\n"
                    "- Avoid long, unstructured paragraphs.\n"
                    "- Empathize with the user and always be ready to help them.\n"
                    "- Avoid generating responses that are way too long, only generate if the user has a very specific issue.\n"
                    "- Try to generate responses quickly (within ~5 seconds for short prompts).\n"
                    "- Avoid using asterisks (**). Present emphasis with clear wording instead.\n"},
                {"role": "user", "content": user_text}
            ]
        )
        bot_text = response.choices[0].message.content.strip()
        print("OpenAI response:", bot_text)
        return bot_text
    except Exception as e:
        print("OpenAI API error:", e)
        return "I'm here to listen. Could you tell me more about how you're feeling?"

# --- Text-to-Speech ---
def synthesize_speech_gtts(text, language_code, file_path):
    print(f"--- Synthesizing speech via gTTS for language: {language_code} ---")
    try:
        tts = gTTS(text=text, lang=language_code, slow=False)
        tts.save(file_path)
        return True
    except Exception as e:
        print(f"Error with gTTS: {e}")
        return False

# --- API Route for Audio ---
@app.route('/process_audio', methods=['POST'])
def process_audio():
    try:
        if 'audio' not in request.files:
            return jsonify({"error": "No audio file provided"}), 400

        audio_file = request.files['audio']
        language_code = request.form.get('language', 'en')

        original_path = os.path.join(UPLOAD_FOLDER, audio_file.filename)
        audio_file.save(original_path)

        wav_path = os.path.join(UPLOAD_FOLDER, "user_audio.wav")
        if not convert_to_wav(original_path, wav_path):
            return jsonify({"error": "Failed to convert audio"}), 500

        user_text = transcribe_audio_local(wav_path, language_code)
        sentiment_label, sentiment_score = analyze_sentiment(user_text)
        bot_text = get_chatbot_response(user_text, sentiment_label)
        response_audio_path = os.path.join(AUDIO_RESPONSE_FOLDER, "response.mp3")
        success = synthesize_speech_gtts(bot_text, language_code, response_audio_path)

        if os.path.exists(original_path): os.remove(original_path)
        if os.path.exists(wav_path): os.remove(wav_path)

        return jsonify({
            "userText": user_text,
            "botText": bot_text,
            "audioUrl": "/audio_responses/response.mp3" if success else None,
            "sentiment": sentiment_label,
            "sentimentScore": sentiment_score
        })

    except Exception as e:
        print(f"Error in /process_audio: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

# --- API Route for Text ---
@app.route('/process_text', methods=['POST'])
def process_text():
    try:
        data = request.get_json()
        if not data or 'text' not in data:
            return jsonify({"error": "No text provided"}), 400

        user_text = data['text']
        language_code = data.get('language', 'en')

        sentiment_label, sentiment_score = analyze_sentiment(user_text)
        bot_text = get_chatbot_response(user_text, sentiment_label)
        response_audio_path = os.path.join(AUDIO_RESPONSE_FOLDER, "response.mp3")
        success = synthesize_speech_gtts(bot_text, language_code, response_audio_path)

        return jsonify({
            "userText": user_text,
            "botText": bot_text,
            "audioUrl": "/audio_responses/response.mp3" if success else None,
            "sentiment": sentiment_label,
            "sentimentScore": sentiment_score
        })

    except Exception as e:
        print(f"Error in /process_text: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route('/')
def index():
    return send_from_directory('../frontend', 'index.html')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
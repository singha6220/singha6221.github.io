import os
from elevenlabs import VoiceSettings
from elevenlabs.client import ElevenLabs
from config import ELEVENLABS_API_KEY

# Initialize client
client = ElevenLabs(api_key=ELEVENLABS_API_KEY)

def text_to_speech_file(text: str, folder: str, voice_id="pNInz6obpgDQGcFmaJgB") -> str:
    """Convert given text into speech and save as audio.mp3 in the given folder"""
    try:
        # Ensure folder exists
        save_path = os.path.join("user_uploads", folder)
        os.makedirs(save_path, exist_ok=True)

        # Call ElevenLabs API
        response = client.text_to_speech.convert(
            voice_id=voice_id,
            output_format="mp3_22050_32",
            text=text,
            model_id="eleven_turbo_v2_5",
            voice_settings=VoiceSettings(
                stability=0.0,
                similarity_boost=1.0,
                style=0.0,
                use_speaker_boost=True,
                speed=1.0,
            ),
        )

        # Save audio file
        audio_file = os.path.join(save_path, "audio.mp3")
        with open(audio_file, "wb") as f:
            for chunk in response:
                if chunk:
                    f.write(chunk)

        print(f"✅ Audio saved: {audio_file}")
        return audio_file

    except Exception as e:
        print(f"❌ Error in text_to_speech_file: {e}")
        return ""

# Example run:
# text_to_speech_file("Hello Ashwini, welcome to your project!", "2b2a7e30-8a34-11f0-b61f-14857f5bcdb7")

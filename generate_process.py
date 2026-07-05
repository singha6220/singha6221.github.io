# generate_process.py
import os
import time
import subprocess
import logging
from text_to_audio import text_to_speech_file

UPLOAD_FOLDER = "user_uploads"
REELS_FOLDER = r"D:/vidnapai/static/reels"
DONE_FILE = "done.txt"
POLL_INTERVAL = 5  # seconds between queue scans

# --- setup logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

# ensure base folders/files exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REELS_FOLDER, exist_ok=True)
if not os.path.exists(DONE_FILE):
    open(DONE_FILE, "w").close()


def read_done_folders():
    with open(DONE_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def mark_done(folder):
    # append only if not already present
    done = read_done_folders()
    if folder in done:
        return
    with open(DONE_FILE, "a", encoding="utf-8") as f:
        f.write(folder + "\n")
    logging.info("Marked done: %s", folder)


def text_to_audio(folder):
    """Generate audio.mp3 from desc.txt using your text_to_speech_file helper.
    Returns True if audio file exists after call, False otherwise.
    """
    try:
        desc_path = os.path.join(UPLOAD_FOLDER, folder, "desc.txt")
        if not os.path.exists(desc_path):
            logging.info("desc.txt not found in %s — skipping audio generation", folder)
            return False

        with open(desc_path, "r", encoding="utf-8") as f:
            text = f.read().strip()

        if not text:
            logging.info("desc.txt empty in %s — skipping audio generation", folder)
            return False

        audio_file = text_to_speech_file(text, folder)
        exists = bool(audio_file and os.path.exists(audio_file))
        logging.info("Audio generation for %s -> %s (exists=%s)", folder, audio_file, exists)
        return exists
    except Exception as e:
        logging.exception("Error in text_to_audio for %s: %s", folder, e)
        return False


def create_input_txt(folder):
    """Write input.txt listing all .jpg files as absolute FFmpeg-friendly paths"""
    try:
        folder_path = os.path.join(UPLOAD_FOLDER, folder)
        if not os.path.isdir(folder_path):
            logging.warning("Folder not found: %s", folder_path)
            return False

        images = sorted([f for f in os.listdir(folder_path) if f.lower().endswith(".jpg")])
        if not images:
            logging.warning("No images found in %s", folder)
            return False

        input_txt_path = os.path.join(folder_path, "input.txt")
        with open(input_txt_path, "w", encoding="utf-8") as f:
            for img in images:
                abs_path = os.path.abspath(os.path.join(folder_path, img)).replace("\\", "/")
                f.write(f"file '{abs_path}'\n")
                f.write("duration 1\n")
                logging.debug("Added to input.txt: %s", abs_path)

        logging.info("✅ input.txt created in %s", folder_path)
        return True
    except Exception as e:
        logging.exception("Error creating input.txt for %s: %s", folder, e)
        return False


def create_reel(folder):
    """Run FFmpeg to generate final reel in REELS_FOLDER as <folder>.mp4"""
    try:
        folder_path = os.path.join(UPLOAD_FOLDER, folder)
        input_txt = os.path.join(folder_path, "input.txt")
        audio_file = os.path.join(folder_path, "audio.mp3")
        final_output = os.path.join(REELS_FOLDER, f"{folder}.mp4")

        if not os.path.exists(input_txt):
            logging.warning("input.txt missing in %s, cannot create reel", folder)
            return False

        # If final already exists, return True (so it will be marked done)
        if os.path.exists(final_output):
            logging.info("Final reel already exists: %s", final_output)
            return True

        # Build ffmpeg command:
        # - use absolute input.txt (concat demuxer)
        # - if audio exists use it, otherwise use a silent lavfi source
        command = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", input_txt
        ]

        if os.path.exists(audio_file):
            command += ["-i", audio_file]
            logging.info("Using audio: %s", audio_file)
        else:
            # use a silent audio source (stereo, 44100 Hz)
            command += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
            logging.info("No audio.mp3 found; using anullsrc (silent audio)")

        # video filters and encoding options
        command += [
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,"
                   "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black",
            "-c:v", "libx264",
            "-c:a", "aac",
            "-shortest",
            "-r", "30",
            "-pix_fmt", "yuv420p",
            final_output
        ]

        logging.info("Running FFmpeg for %s -> %s", folder, final_output)
        # run and capture output for debugging
        proc = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        if proc.returncode != 0:
            logging.error("FFmpeg failed for %s (rc=%s). stderr:\n%s", folder, proc.returncode, proc.stderr)
            return False

        logging.info("✅ Reel created: %s", final_output)
        return True

    except FileNotFoundError:
        logging.exception("FFmpeg not found. Make sure 'ffmpeg' is in PATH.")
        return False
    except Exception as e:
        logging.exception("Unhandled error in create_reel for %s: %s", folder, e)
        return False


if __name__ == "__main__":
    logging.info("Starting generate_process.py (poll interval %s s)", POLL_INTERVAL)

    while True:
        try:
            done_folders = read_done_folders()

            # list candidate folders (UUID directories) inside UPLOAD_FOLDER
            folders = [f for f in os.listdir(UPLOAD_FOLDER)
                       if os.path.isdir(os.path.join(UPLOAD_FOLDER, f))]

            for folder in sorted(folders):
                if folder in done_folders:
                    continue

                logging.info("📁 Processing folder: %s", folder)

                # skip if final reel already exists (safety)
                final_out = os.path.join(REELS_FOLDER, f"{folder}.mp4")
                if os.path.exists(final_out):
                    logging.info("Final reel already exists (%s). Marking done.", final_out)
                    mark_done(folder)
                    continue

                # create input list
                txt_ok = create_input_txt(folder)
                if not txt_ok:
                    logging.warning("Skipping folder %s (no images / input.txt issue).", folder)
                    # do not mark done — maybe user will add images later
                    continue

                # try generating audio (optional). success/fail doesn't block video creation.
                try:
                    _ = text_to_audio(folder)
                except Exception:
                    logging.exception("text_to_audio raised exception for %s", folder)

                # create reel
                reel_ok = create_reel(folder)
                if reel_ok:
                    mark_done(folder)
                else:
                    logging.error("Failed to create reel for %s — will retry later.", folder)

        except Exception as main_e:
            logging.exception("Main loop error: %s", main_e)

        time.sleep(POLL_INTERVAL)

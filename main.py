import os
import uuid
import subprocess
from flask import Flask, request, render_template, url_for, flash, redirect
from text_to_audio import text_to_speech_file

app = Flask(__name__)
app.secret_key = "supersecretkey"  # 🔑 Required for flash messages
app.config['UPLOAD_FOLDER'] = "user_uploads"
app.config['REELS_FOLDER'] = "D:/vidnapai/static/reels"

# Ensure base folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['REELS_FOLDER'], exist_ok=True)


def create_input_txt(folder, input_files):
    """Create input.txt for FFmpeg concat with absolute image paths"""
    input_txt_path = os.path.join(folder, "input.txt")
    with open(input_txt_path, "w", encoding="utf-8") as f:
        for fl in input_files:
            abs_path = os.path.abspath(os.path.join(folder, fl)).replace("\\", "/")
            f.write(f"file '{abs_path}'\n")
            f.write("duration 1\n")
            print("📂 Added to input.txt:", abs_path)
    print(f"✅ input.txt created at {input_txt_path}")
    return input_txt_path


def run_ffmpeg(folder):
    """Run FFmpeg to create reel.mp4 from input.txt and audio.mp3"""
    input_txt = os.path.join(folder, "input.txt")
    audio_file = os.path.join(folder, "audio.mp3")

    # ✅ Save reel in static/reels folder
    reel_filename = os.path.basename(folder) + ".mp4"
    output_file = os.path.join(app.config['REELS_FOLDER'], reel_filename)

    if not os.path.exists(input_txt):
        print("❌ input.txt missing!")
        return None

    audio_input = audio_file if os.path.exists(audio_file) else "anullsrc"

    command = [
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", "input.txt",
        "-i", audio_input,
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,"
               "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black",
        "-c:v", "libx264",
        "-c:a", "aac",
        "-shortest",
        "-r", "30",
        "-pix_fmt", "yuv420p",
        output_file
    ]

    print("⚡ Running FFmpeg command:", " ".join(command))

    try:
        subprocess.run(command, check=True, cwd=folder)
        print(f"✅ Video created at {output_file}")
        return reel_filename
    except subprocess.CalledProcessError as e:
        print(f"❌ FFmpeg failed: {e}")
        return None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/create", methods=["GET", "POST"])
def create():
    myid = str(uuid.uuid1())
    if request.method == "POST":
        rec_id = request.form.get("uuid") or myid
        folder = os.path.join(app.config['UPLOAD_FOLDER'], rec_id)
        os.makedirs(folder, exist_ok=True)

        input_files = []

        # Save uploaded images
        for key, file in request.files.items():
            if file and file.filename.lower().endswith(('.jpg', '.jpeg', '.png')):
                filename = file.filename
                filepath = os.path.join(folder, filename)
                file.save(filepath)
                input_files.append(filename)
                print(f"✅ Saved {filename}")

        # Convert text to audio
        text = request.form.get("text")
        if text:
            text_to_speech_file(text, rec_id)
            print("✅ Text-to-audio generated")

        # Create input.txt
        create_input_txt(folder, input_files)

        # Run FFmpeg
        video_file = run_ffmpeg(folder)
        if video_file:
            flash("✅ Your reel has been generated successfully!", "success")
            return redirect(url_for("gallery"))  # ⬅️ ab gallery page par redirect
        else:
            flash("❌ Reel generation failed!", "danger")
            return redirect(url_for("create"))

    return render_template("create.html", myid=myid)


@app.route("/gallery")
def gallery():
    reels = [f for f in os.listdir(app.config['REELS_FOLDER']) if f.endswith(".mp4")]
    return render_template("gallery.html", reels=reels)


if __name__ == "__main__":
    app.run(debug=True)

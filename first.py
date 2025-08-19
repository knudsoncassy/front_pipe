import os
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox
import shutil
import sys
import cv2
import librosa
import pandas as pd

# === CONFIG ===
FRAME_DIR = 'frames'
AUDIO_DIR = 'audio_chunks'
IMAGES_DIR = 'images'
EXCEL_OUT = 'video_data.xlsx'
FPS = 24
SR = 16000  # audio sample rate
N_MFCC = 13

# Create directories
os.makedirs(FRAME_DIR, exist_ok=True)
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)

print("Starting script execution...")

# === GUI and Conversion Functions ===
def open_directory(path):
    if os.path.exists(path):
        if os.path.isdir(path):
            if os.name == 'nt':  # Windows
                os.startfile(path)
            elif os.name == 'posix':  # macOS or Linux
                if os.uname().sysname == 'Darwin':  # macOS
                    subprocess.call(["open", path])
                else:  # Linux
                    subprocess.call(["xdg-open", path])
        else:
            print(f"Error: Path is not a directory: {path}")
    else:
        print(f"Error: Directory not found: {path}")

def convert_mp4():
    mp4_path = mp4_entry.get()
    if not mp4_path:
        messagebox.showerror("Error", "Please select an MP4 file.")
        return
    try:
        width = int(width_entry.get())
        height = int(height_entry.get())
        fps = float(fps_entry.get())
    except ValueError:
        messagebox.showerror("Error", "Invalid width, height, or frame rate.")
        return
    if width <= 0 or height <= 0 or fps <= 0:
        messagebox.showerror("Error", "Width, height, and frame rate must be positive.")
        return
    if os.path.exists(IMAGES_DIR):
        shutil.rmtree(IMAGES_DIR)
    os.makedirs(IMAGES_DIR)
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.path.dirname(os.path.abspath(sys.argv[0]))
        ffmpeg_path = os.path.join(script_dir, 'bin', 'ffmpeg.exe')
        if not os.path.exists(ffmpeg_path):
            messagebox.showerror("Error", f"FFmpeg not found at {ffmpeg_path}. Ensure 'bin\\ffmpeg.exe' exists.")
            return
        print(f"Converting {mp4_path} to PNGs in {IMAGES_DIR}...")
        command = [
            ffmpeg_path,
            '-i', mp4_path,
            '-vf', f'fps={fps},scale={width}:{height}:flags=spline+accurate_rnd+full_chroma_int+full_chroma_inp,format=rgba',
            '-c:v', 'png',
            '-compression_level', '0',
            f'{IMAGES_DIR}\\frame_%03d.png'
        ]
        subprocess.run(command, check=True, capture_output=True)
        num_pngs = len(os.listdir(IMAGES_DIR))
        messagebox.showinfo("Success", f"Converted to {num_pngs} PNGs in 'images' directory.")
        open_directory(IMAGES_DIR)
        # Trigger frame and audio extraction
        extract_frames(mp4_path, FRAME_DIR, FPS)
        extract_audio_chunks(mp4_path, AUDIO_DIR, FPS)
        # Build Excel with MFCCs
        global df
        df = build_excel(FRAME_DIR, AUDIO_DIR)
        messagebox.showinfo("Success", f"Excel sheet saved to {EXCEL_OUT}. Run annotator.py next.")
    except subprocess.CalledProcessError as e:
        messagebox.showerror("Error", f"FFmpeg failed: {e.stderr.decode()}")
    except Exception as e:
        messagebox.showerror("Error", f"Conversion error: {e}")

def select_mp4():
    path = filedialog.askopenfilename(filetypes=[("MP4 files", "*.mp4")])
    if path:
        mp4_entry.delete(0, tk.END)
        mp4_entry.insert(0, path)

# === Excel and Audio Functions ===
def extract_frames(video_path, frame_dir, fps):
    print(f"Extracting frames from {video_path} to {frame_dir}...")
    script_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.path.dirname(os.path.abspath(sys.argv[0]))
    ffmpeg_path = os.path.join(script_dir, 'bin', 'ffmpeg.exe')
    subprocess.run([ffmpeg_path, '-i', video_path, '-vf', f'fps={fps}', f'{frame_dir}/frame_%04d.png'], check=True)
    print("Frame extraction completed.")

def extract_audio_chunks(video_path, audio_dir, fps):
    print(f"Extracting audio chunks from {video_path} to {audio_dir}...")
    script_dir = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.path.dirname(os.path.abspath(sys.argv[0]))
    ffmpeg_path = os.path.join(script_dir, 'bin', 'ffmpeg.exe')
    subprocess.run([ffmpeg_path, '-i', video_path, '-ar', str(SR), '-f', 'segment', '-segment_time', f'{1/fps:.5f}', '-c', 'copy', f'{audio_dir}/frame_%04d.wav'], check=True)
    print("Audio chunk extraction completed.")

def extract_mfcc(path, sr=SR, n_mfcc=N_MFCC):
    try:
        y, sr = librosa.load(path, sr=sr)
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=n_mfcc)
        return mfcc.mean(axis=1)
    except Exception as e:
        print(f"Error processing {path}: {e}")
        return [0] * n_mfcc

def build_excel(frame_dir, audio_dir):
    print(f"Building Excel from {frame_dir} and {audio_dir}...")
    frame_files = sorted(os.listdir(frame_dir))
    audio_files = sorted(os.listdir(audio_dir))
    if len(frame_files) != len(audio_files):
        print(f"Warning: Mismatch - {len(frame_files)} frames vs {len(audio_files)} audio chunks.")
        min_len = min(len(frame_files), len(audio_files))
        frame_files = frame_files[:min_len]
        audio_files = audio_files[:min_len]
    rows = []
    for i, (f_img, f_audio) in enumerate(zip(frame_files, audio_files)):
        mfcc = extract_mfcc(os.path.join(audio_dir, f_audio))
        row = {
            'frame_number': i,
            'filename': f_img,
            'audio_chunk_path': f_audio,
        }
        for j, val in enumerate(mfcc):
            row[f'mfcc_{j}'] = val
        # Placeholder for landmarks
        row['word'] = ''
        row['mouth_corner_left'] = ''
        row['mouth_corner_right'] = ''
        row['lip_top_center'] = ''
        row['lip_bottom_center'] = ''
        row['jaw_left'] = ''
        row['jaw_right'] = ''
        row['nose_tip'] = ''
        row['eye_corner_left'] = ''
        row['eye_corner_right'] = ''
        row['mouth_open'] = ''
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_excel(EXCEL_OUT, index=False)
    print(f"✅ Excel sheet saved to {EXCEL_OUT}")
    return df

# === Main Setup ===
try:
    print("Initializing Tkinter...")
    root = tk.Tk()
    print("Tkinter initialized successfully.")
    root.title("Video Processing - Conversion and Excel")
    # GUI Conversion Section
    tk.Label(root, text="MP4 File:").grid(row=0, column=0, padx=4, pady=2)
    mp4_entry = tk.Entry(root, width=35)
    mp4_entry.grid(row=0, column=1, padx=4, pady=2)
    tk.Button(root, text="Browse", command=select_mp4).grid(row=0, column=2, padx=5, pady=5)
    tk.Label(root, text="Width:").grid(row=1, column=0, padx=5, pady=5)
    width_entry = tk.Entry(root)
    width_entry.insert(0, "1280")
    width_entry.grid(row=1, column=1, padx=5, pady=5)
    tk.Label(root, text="Height:").grid(row=2, column=0, padx=5, pady=5)
    height_entry = tk.Entry(root)
    height_entry.insert(0, "720")
    height_entry.grid(row=2, column=1, padx=5, pady=5)
    tk.Label(root, text="Frame Rate (fps):").grid(row=3, column=0, padx=5, pady=5)
    fps_entry = tk.Entry(root)
    fps_entry.insert(0, "24")
    fps_entry.grid(row=3, column=1, padx=5, pady=5)
    tk.Button(root, text="Convert", command=convert_mp4).grid(row=4, column=1, padx=5, pady=5)
    root.mainloop()
except Exception as e:
    print(f"Initialization failed: {e}")
    print("Ensure 'pip install moviepy==1.0.3 Pillow librosa pandas' and 'bin\\ffmpeg.exe' are available.")
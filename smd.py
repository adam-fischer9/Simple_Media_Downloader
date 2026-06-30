import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import yt_dlp
import yt_dlp.version  
import threading
import os
import re
import urllib.request  
import json  

cancel_flag = False

# --- FUNCTIONS ---

def check_version_background():
    """Checks the local yt-dlp version against the internet."""
    current_ver_str = yt_dlp.version.__version__
    try:
        current_numbers = tuple(map(int, current_ver_str.split('.')))
        req = urllib.request.Request("https://pypi.org/pypi/yt-dlp/json")
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read())
            latest_ver_str = data['info']['version']
            
        latest_numbers = tuple(map(int, latest_ver_str.split('.')))
        
        if current_numbers >= latest_numbers:
            display_text = f"yt-dlp ver: {current_ver_str} (latest)"
        else:
            display_text = f"yt-dlp ver: {current_ver_str} (update available)"
    except Exception:
        display_text = f"yt-dlp ver: {current_ver_str} (offline)"

    root.after(0, lambda: version_label.config(text=display_text))

def clean_text(text):
    """Removes the hidden terminal color codes from the text."""
    clean = re.sub(r'\x1b\[[0-9;]*m', '', text)
    return clean.strip()

def browse_folder():
    """Opens a dialog to choose where to save the file."""
    selected_dir = filedialog.askdirectory()
    if selected_dir:
        path_entry.delete(0, tk.END)
        path_entry.insert(0, selected_dir)

def load_video_options():
    """Starts the background process to find available video sizes."""
    url = url_entry.get().strip()
    if not url:
        messagebox.showerror("Error", "Please paste a video link first.")
        return

    load_button.config(state=tk.DISABLED, text="Loading...")
    download_button.config(state=tk.DISABLED)
    status_label.config(text="Finding available qualities...", foreground="blue")
    type_combobox.set("Loading options...")
    
    threading.Thread(target=fetch_qualities_thread, args=(url,), daemon=True).start()

def fetch_qualities_thread(url):
    """Asks the website for real video sizes."""
    try:
        ydl_opts = {'quiet': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            formats = info.get('formats', [])
            
        heights = set()
        for f in formats:
            if f.get('height') and f.get('vcodec') != 'none':
                heights.add(f.get('height'))
        
        sorted_heights = sorted(list(heights), reverse=True)
        
        options = [f"Video ({h}p)" for h in sorted_heights]
        options.append("Audio Only (MP3)")
        
        if not options: 
            options = ["Video (Default)", "Audio Only (MP3)"]

        root.after(0, lambda: update_ui_after_load(options))
        
    except Exception as e:
        root.after(0, lambda: status_label.config(text="Failed to load video info.", foreground="red"))
        root.after(0, lambda: load_button.config(state=tk.NORMAL, text="Load Options"))

def update_ui_after_load(options):
    """Puts the new options into the drop-down menu."""
    type_combobox['values'] = options
    type_combobox.current(0)
    status_label.config(text="Ready! Choose a quality and click Download.", foreground="green")
    load_button.config(state=tk.NORMAL, text="Load Options")
    download_button.config(state=tk.NORMAL)

def cancel_download():
    """Signals the app to stop downloading."""
    global cancel_flag
    cancel_flag = True
    status_label.config(text="Cancelling... Please wait.", foreground="red")
    cancel_button.config(state=tk.DISABLED)

def start_download_thread():
    """Starts the actual download."""
    global cancel_flag
    cancel_flag = False
    
    url = url_entry.get().strip()
    path = path_entry.get().strip()
    download_type = type_combobox.get()

    if not url:
        messagebox.showerror("Error", "Please paste a video link.")
        return
    if not path:
        messagebox.showerror("Error", "Please choose a folder to save the file.")
        return
    if download_type == "(Paste link and click Load first)" or download_type == "Loading options...":
        messagebox.showerror("Error", "Please Load Options first.")
        return

    progress_bar['value'] = 0
    status_label.config(text="Starting download...", foreground="gray")
    
    download_button.config(state=tk.DISABLED, text="Downloading...")
    load_button.config(state=tk.DISABLED)
    cancel_button.config(state=tk.NORMAL)

    thread = threading.Thread(target=download_file, args=(url, path, download_type), daemon=True)
    thread.start()

def progress_hook(d):
    """Checks progress and updates the visual bar."""
    global cancel_flag
    if cancel_flag:
        raise Exception("CANCELLED_BY_USER")
        
    if d['status'] == 'downloading':
        percent_str = clean_text(d.get('_percent_str', '0.0%'))
        speed_str = clean_text(d.get('_speed_str', 'N/A'))
        eta_str = clean_text(d.get('_eta_str', 'N/A'))
        
        status_label.config(text=f"Progress: {percent_str} | Speed: {speed_str} | Est time: {eta_str}")
        try:
            clean_percent = float(percent_str.replace('%', ''))
            progress_bar['value'] = clean_percent
        except ValueError:
            pass
            
    elif d['status'] == 'finished':
        status_label.config(text="Download complete! Processing file...")
        progress_bar['value'] = 100

def download_file(url, path, download_type):
    """The clean, fast download engine."""
    try:
        ydl_opts = {
            'outtmpl': f'{path}/%(title)s.%(ext)s',
            'progress_hooks': [progress_hook],
            'nocolor': True,  
            'merge_output_format': 'mp4',
        }

        if download_type == "Audio Only (MP3)":
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            })
        else:
            height_match = re.search(r'(\d+)p', download_type)
            if height_match:
                chosen_height = height_match.group(1)
                ydl_opts.update({'format': f'bestvideo[height<={chosen_height}]+bestaudio/best'})
            else:
                ydl_opts.update({'format': 'bestvideo+bestaudio/best'})

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        status_label.config(text="Finished successfully!", foreground="green")
        messagebox.showinfo("Success", "Download completed successfully!")
    
    except Exception as e:
        if str(e) == "CANCELLED_BY_USER":
            status_label.config(text="Cleaning up left over files...", foreground="red")
            try:
                for filename in os.listdir(path):
                    if filename.endswith(".part") or filename.endswith(".ytdl"):
                        full_file_path = os.path.join(path, filename)
                        os.remove(full_file_path)
            except Exception:
                pass 
                
            status_label.config(text="Download cancelled by user.", foreground="red")
            messagebox.showinfo("Cancelled", "The download was stopped and part files were removed.")
        else:
            status_label.config(text="Error occurred.", foreground="red")
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
    
    finally:
        download_button.config(state=tk.NORMAL, text="Download")
        load_button.config(state=tk.NORMAL)
        cancel_button.config(state=tk.DISABLED)
        progress_bar['value'] = 0

# --- UI DESIGN ---

root = tk.Tk()
root.title("Simple Media Downloader")
root.geometry("550x390")
root.resizable(False, False)

main_frame = ttk.Frame(root, padding="20")
main_frame.pack(fill=tk.BOTH, expand=True)

url_label = ttk.Label(main_frame, text="Paste Link Here:", font=("Arial", 10, "bold"))
url_label.pack(anchor=tk.W, pady=(0, 5))

url_frame = ttk.Frame(main_frame)
url_frame.pack(fill=tk.X, pady=(0, 15))

url_entry = ttk.Entry(url_frame)
url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

load_button = ttk.Button(url_frame, text="Load Options", command=load_video_options)
load_button.pack(side=tk.RIGHT)

path_label = ttk.Label(main_frame, text="Save to Folder:", font=("Arial", 10, "bold"))
path_label.pack(anchor=tk.W, pady=(0, 5))

path_frame = ttk.Frame(main_frame)
path_frame.pack(fill=tk.X, pady=(0, 15))

path_entry = ttk.Entry(path_frame)
path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

browse_button = ttk.Button(path_frame, text="Browse...", command=browse_folder)
browse_button.pack(side=tk.RIGHT)

type_label = ttk.Label(main_frame, text="Download As:", font=("Arial", 10, "bold"))
type_label.pack(anchor=tk.W, pady=(0, 5))

type_combobox = ttk.Combobox(main_frame, values=["(Paste link and click Load first)"], state="readonly")
type_combobox.current(0)
type_combobox.pack(anchor=tk.W, pady=(0, 20))

progress_bar = ttk.Progressbar(main_frame, orient='horizontal', mode='determinate')
progress_bar.pack(fill=tk.X, pady=(0, 5))

status_label = ttk.Label(main_frame, text="Paste a link and click Load Options", font=("Arial", 9, "italic"), foreground="gray")
status_label.pack(anchor=tk.W, pady=(0, 15))

button_frame = ttk.Frame(main_frame)
button_frame.pack(fill=tk.X)

download_button = ttk.Button(button_frame, text="Download", command=start_download_thread, state=tk.DISABLED)
download_button.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5), ipady=5)

cancel_button = ttk.Button(button_frame, text="Cancel", command=cancel_download, state=tk.DISABLED)
cancel_button.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5, 0), ipady=5)

version_label = ttk.Label(main_frame, text="Checking version...", font=("Arial", 8), foreground="gray")
version_label.pack(side=tk.BOTTOM, anchor=tk.E, pady=(15, 0))

threading.Thread(target=check_version_background, daemon=True).start()

root.mainloop()
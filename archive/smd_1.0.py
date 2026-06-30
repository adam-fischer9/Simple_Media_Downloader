import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import yt_dlp
import yt_dlp.version  # New tool to read the local version
import threading
import os
import re
import urllib.request  # New tool to check the internet
import json  # New tool to read internet data

# Global flag to signal cancellation
cancel_flag = False

# --- FUNCTIONS ---

def check_version_background():
    """Checks the local yt-dlp version against the internet in the background."""
    current_ver_str = yt_dlp.version.__version__
    
    try:
        # 1. Turn the local version string into safe math numbers (2024.04.09 -> 2024, 4, 9)
        current_numbers = tuple(map(int, current_ver_str.split('.')))
        
        # 2. Ask the internet for the newest version available
        req = urllib.request.Request("https://pypi.org/pypi/yt-dlp/json")
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read())
            latest_ver_str = data['info']['version']
            
        # Turn the internet version into safe math numbers
        latest_numbers = tuple(map(int, latest_ver_str.split('.')))
        
        # 3. Compare them
        if current_numbers >= latest_numbers:
            display_text = f"yt-dlp ver: {current_ver_str} (latest)"
        else:
            display_text = f"yt-dlp ver: {current_ver_str} (update available)"
            
    except Exception:
        # If the user has no internet, just show the current version
        display_text = f"yt-dlp ver: {current_ver_str} (offline)"

    # 4. Update the text label on the screen safely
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

def cancel_download():
    """Signals the app to stop downloading."""
    global cancel_flag
    cancel_flag = True
    status_label.config(text="Cancelling... Please wait.", foreground="red")
    cancel_button.config(state=tk.DISABLED)

def start_download_thread():
    """Starts the download in a background thread."""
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

    progress_bar['value'] = 0
    status_label.config(text="Starting download...", foreground="gray")
    
    download_button.config(state=tk.DISABLED, text="Downloading...")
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
    """The core download logic."""
    try:
        ydl_opts = {
            'outtmpl': f'{path}/%(title)s.%(ext)s',
            'progress_hooks': [progress_hook],
            'nocolor': True,  
        }

        # Safe fallback: Prefer standard MP4/M4A, but accept anything else if not found
        if download_type == "Video (Best Quality)":
            ydl_opts.update({
                'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/bestvideo+bestaudio/best',
                'merge_output_format': 'mp4',
            })
            
        elif download_type == "Video (Medium Quality)":
            with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
                info = ydl.extract_info(url, download=False)
                formats = info.get('formats', [])
                heights = sorted(list(set(f.get('height') for f in formats if f.get('height'))))
            
            if heights:
                middle_index = (len(heights) - 1) // 2
                chosen_height = heights[middle_index]
                ydl_opts.update({
                    'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/bestvideo+bestaudio/best',
                    'format_sort': [f'res:{chosen_height}'],
                    'merge_output_format': 'mp4',
                })
            else:
                ydl_opts.update({
                    'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/bestvideo+bestaudio/best',
                    'format_sort': ['res:480'],
                    'merge_output_format': 'mp4',
                })
            
        elif download_type == "Video (Lowest Quality)":
            ydl_opts.update({
                'format': 'worstvideo[ext=mp4]+worstaudio[ext=m4a]/worst[ext=mp4]/worstvideo+worstaudio/worst',
                'merge_output_format': 'mp4',
            })
            
        elif download_type == "Audio Only (MP3)":
            ydl_opts.update({
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            })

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

url_entry = ttk.Entry(main_frame, width=60)
url_entry.pack(fill=tk.X, pady=(0, 15))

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

options = [
    "Video (Best Quality)", 
    "Video (Medium Quality)", 
    "Video (Lowest Quality)", 
    "Audio Only (MP3)"
]
type_combobox = ttk.Combobox(main_frame, values=options, state="readonly")
type_combobox.current(0)
type_combobox.pack(anchor=tk.W, pady=(0, 20))

progress_bar = ttk.Progressbar(main_frame, orient='horizontal', mode='determinate')
progress_bar.pack(fill=tk.X, pady=(0, 5))

status_label = ttk.Label(main_frame, text="Ready to download", font=("Arial", 9, "italic"), foreground="gray")
status_label.pack(anchor=tk.W, pady=(0, 15))

button_frame = ttk.Frame(main_frame)
button_frame.pack(fill=tk.X)

download_button = ttk.Button(button_frame, text="Download", command=start_download_thread)
download_button.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5), ipady=5)

cancel_button = ttk.Button(button_frame, text="Cancel", command=cancel_download, state=tk.DISABLED)
cancel_button.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5, 0), ipady=5)

# --- NEW VERSION LABEL ---
version_label = ttk.Label(main_frame, text="Checking version...", font=("Arial", 8), foreground="gray")
version_label.pack(side=tk.BOTTOM, anchor=tk.E, pady=(15, 0))

# Start checking the version as soon as the app opens
threading.Thread(target=check_version_background, daemon=True).start()

root.mainloop()
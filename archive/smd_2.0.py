import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import yt_dlp
import threading

# --- 1. App Functions ---

def choose_folder():
    # Opens a window for the user to pick a folder
    folder = filedialog.askdirectory()
    if folder:
        folder_var.set(folder) # Saves the chosen folder path

def load_qualities():
    url = url_entry.get()
    if not url:
        messagebox.showwarning("Oops", "Please paste a link first!")
        return
    
    status_var.set("Looking for video qualities... Please wait.")
    
    # We use a background worker (thread) so the app window doesn't freeze while loading
    threading.Thread(target=fetch_qualities_worker, args=(url,), daemon=True).start()

def fetch_qualities_worker(url):
    try:
        # Tell yt-dlp to just get information, not download the video yet
        ydl_opts = {'quiet': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            # Look through all the messy video data and grab just the screen heights (1080, 720, etc.)
            resolutions = set()
            for f in info.get('formats', []):
                if f.get('height'):
                    resolutions.add(f['height'])
            
            # Sort them from highest number to lowest
            sorted_res = sorted(list(resolutions), reverse=True)
            
            # Create clean names for the dropdown menu
            choices = [f"{res}p" for res in sorted_res]
            choices.insert(0, "Best Quality")
            choices.append("Audio Only")
            
            # Put the choices into the dropdown menu
            quality_dropdown['values'] = choices
            quality_dropdown.set("Best Quality") 
            
            status_var.set("Ready to download!")
            
    except Exception as e:
        status_var.set("Error loading qualities.")
        messagebox.showerror("Error", "Could not load video info. Check the link.")

def start_download():
    if not url_entry.get() or not folder_var.get():
        messagebox.showwarning("Oops", "Please provide a link and choose a save folder.")
        return
        
    status_var.set("Downloading... Please don't close the app.")
    
    # Send the download task to the background so the window stays active
    threading.Thread(target=download_worker, daemon=True).start()

def download_worker():
    url = url_entry.get()
    folder = folder_var.get()
    choice = quality_dropdown.get()
    
    # Translate the user's choice into language yt-dlp understands
    if choice == "Best Quality":
        format_string = 'bestvideo+bestaudio/best'
    elif choice == "Audio Only":
        format_string = 'bestaudio/best'
    else:
        # If they chose "720p", we strip the "p" and tell yt-dlp to get that height
        height = choice.replace("p", "")
        format_string = f'bestvideo[height<={height}]+bestaudio/best'

    # The rules for the download
    ydl_opts = {
        'format': format_string,
        'outtmpl': f'{folder}/%(title)s.%(ext)s', # Saves as Folder/VideoTitle.mp4
        'quiet': True
    }

    try:
        # Actually download the video
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        status_var.set("Download Finished! 🎉")
    except Exception as e:
        status_var.set("Error during download.")
        messagebox.showerror("Error", "Something went wrong with the download.")


# --- 2. Building the Visual Window ---

app = tk.Tk()
app.title("Video Downloader")
app.geometry("400x400") # Width x Height of the window

# 1. Link Input area
tk.Label(app, text="1. Paste Video Link:").pack(pady=(15, 0))
url_entry = tk.Entry(app, width=40)
url_entry.pack(pady=5)

# Button to trigger the quality check
tk.Button(app, text="Load Qualities", command=load_qualities).pack(pady=5)

# 2. Quality Dropdown area
tk.Label(app, text="2. Choose Quality:").pack(pady=(10, 0))
quality_dropdown = ttk.Combobox(app, state="readonly", width=25)
quality_dropdown.set("Click 'Load Qualities' first")
quality_dropdown.pack(pady=5)

# 3. Folder Picker area
tk.Label(app, text="3. Choose Save Folder:").pack(pady=(10, 0))
folder_var = tk.StringVar()
tk.Button(app, text="Browse Folders", command=choose_folder).pack(pady=5)
# This label shows the folder path you selected
tk.Label(app, textvariable=folder_var, fg="gray").pack()

# 4. Download Button
tk.Button(app, text="DOWNLOAD", command=start_download, bg="green", fg="white", font=("Arial", 12, "bold")).pack(pady=20)

# 5. Status Text at the very bottom
status_var = tk.StringVar()
status_var.set("Waiting for link...")
tk.Label(app, textvariable=status_var, fg="blue").pack()

# Keep the window open and running
app.mainloop()
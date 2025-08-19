import os
import tkinter as tk
from tkinter import filedialog, messagebox, Listbox
from PIL import Image, ImageTk
import pandas as pd

# === CONFIG ===
IMAGES_DIR = 'images'
EXCEL_OUT = 'video_data.xlsx'

# Create directory if it doesn't exist (though images should already be there)
os.makedirs(IMAGES_DIR, exist_ok=True)

print("Starting annotator script...")

# === Annotator Class ===
landmarks = [
    'mouth_corner_left', 'mouth_corner_right', 'lip_top_center',
    'lip_bottom_center', 'jaw_left', 'jaw_right', 'nose_tip',
    'eye_corner_left', 'eye_corner_right'
]
default_points = {
    'mouth_corner_left': (152, 234), 'mouth_corner_right': (248, 235),
    'lip_top_center': (200, 220), 'lip_bottom_center': (201, 250),
    'jaw_left': (120, 280), 'jaw_right': (280, 281), 'nose_tip': (199, 190),
    'eye_corner_left': (130, 150), 'eye_corner_right': (270, 151)
}

def check_images_dir():
    if not os.path.exists(IMAGES_DIR):
        return False, [], "The 'images' directory does not exist. Run conversion_and_excel.py first."
    files = [f for f in os.listdir(IMAGES_DIR) if f.endswith('.png')]
    if not files:
        return False, [], "No PNGs found in 'images' directory. Run conversion_and_excel.py first."
    return True, sorted(files), ""

class Annotator:
    def __init__(self, root):
        self.root = root
        self.root.title("Image Landmark Annotator")
        self.files = []
        self.current_file_index = 0
        self.points = {}
        self.current_index = 0
        self.dots = []
        self.photo = None
        self.zoom_level = 1
        self.original_image = None
        self.current_filename = None
        print("Setting up Annotator canvas frame...")
        # Canvas and scrollbars using grid
        self.canvas_frame = tk.Frame(root)
        self.canvas_frame.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        self.vscroll = tk.Scrollbar(self.canvas_frame, orient=tk.VERTICAL)
        self.vscroll.grid(row=0, column=1, sticky="ns")
        self.hscroll = tk.Scrollbar(self.canvas_frame, orient=tk.HORIZONTAL)
        self.hscroll.grid(row=1, column=0, sticky="ew")
        self.canvas = tk.Canvas(self.canvas_frame, bg="white", xscrollcommand=self.hscroll.set, yscrollcommand=self.vscroll.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vscroll.config(command=self.canvas.yview)
        self.hscroll.config(command=self.canvas.xview)
        print("Setting up Annotator controls...")
        # Controls using grid
        self.controls = tk.Frame(root)
        self.controls.grid(row=0, column=1, padx=5, pady=5, sticky="ns")
        tk.Button(self.controls, text="Next", command=self.next_image).grid(row=0, column=0, pady=5)
        self.current_label = tk.Label(self.controls, text="Current: --")
        self.current_label.grid(row=1, column=0, pady=5)
        self.points_list = Listbox(self.controls, height=10)
        self.points_list.grid(row=2, column=0, pady=5)
        self.points_list.bind('<<ListboxSelect>>', self.select_landmark)
        tk.Button(self.controls, text="Save to Excel", command=self.save_to_excel).grid(row=3, column=0, pady=5)
        tk.Button(self.controls, text="Edit Point", command=self.edit_point).grid(row=4, column=0, pady=5)
        tk.Button(self.controls, text="Toggle 2x Zoom", command=self.toggle_zoom).grid(row=5, column=0, pady=5)
        self.tooltip = tk.Label(root, bg="white", bd=1, relief=tk.SOLID, font=("Arial", 8))
        self.tooltip.grid(row=6, column=0, pady=5)  # Placeholder for tooltip positioning
        # Check for images and load if available
        print("Checking images directory...")
        valid, files, msg = check_images_dir()
        if valid:
            self.files = files
            print(f"Loading first image: {self.files[self.current_file_index]}")
            self.load_image(self.files[self.current_file_index])
        else:
            messagebox.showerror("Error", msg)
            self.root.destroy()  # Close if no images
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Leave>", self.leave)
        print("Annotator initialization complete.")
        # Configure grid weights for resizing
        root.grid_rowconfigure(0, weight=1)
        root.grid_columnconfigure(0, weight=1)
        self.canvas_frame.grid_rowconfigure(0, weight=1)
        self.canvas_frame.grid_columnconfigure(0, weight=1)

    def load_image(self, filename):
        self.current_filename = filename
        path = os.path.join(IMAGES_DIR, filename)
        try:
            self.original_image = Image.open(path)
            self.update_image()
            self.reset_points()
        except Exception as e:
            print(f"Error loading image {filename}: {e}")

    def update_image(self):
        if self.original_image:
            if self.zoom_level == 1:
                img = self.original_image
            else:
                img = self.original_image.resize((int(self.original_image.width * 2), int(self.original_image.height * 2)), Image.Resampling.LANCZOS)
            self.photo = ImageTk.PhotoImage(img)
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)
            self.canvas.configure(scrollregion=(0, 0, img.width, img.height))
            self.update_dots()

    def reset_points(self):
        self.points = {lm: None for lm in landmarks}
        self.current_index = 0
        self.update_current_label()
        self.update_points_list()
        self.update_dots()

    def update_current_label(self):
        text = landmarks[self.current_index] if self.current_index < len(landmarks) else "--"
        self.current_label.config(text=f"Current: {text}")

    def update_points_list(self):
        self.points_list.delete(0, tk.END)
        for i, lm in enumerate(landmarks):
            p = self.points[lm]
            text = f"{lm}: {p[0]},{p[1]}" if p else f"{lm}: not set"
            self.points_list.insert(tk.END, text)
            if i == self.current_index:
                self.points_list.itemconfig(i, {'fg': 'blue'})
            elif p:
                self.points_list.itemconfig(i, {'fg': 'green'})
            else:
                self.points_list.itemconfig(i, {'fg': 'red'})

    def update_dots(self):
        for dot in self.dots:
            self.canvas.delete(dot)
        self.dots = []
        for p in self.points.values():
            if p:
                x, y = p[0] * self.zoom_level, p[1] * self.zoom_level
                dot = self.canvas.create_oval(x-2.5, y-2.5, x+2.5, y+2.5, fill='green')
                self.dots.append(dot)

    def select_landmark(self, event):
        sel = self.points_list.curselection()
        if sel:
            idx = sel[0]
            if self.points[landmarks[idx]]:
                self.current_index = idx
                self.update_current_label()
                self.update_points_list()

    def edit_point(self):
        sel = self.points_list.curselection()
        if sel:
            idx = sel[0]
            if self.points[landmarks[idx]]:
                self.current_index = idx
                self.update_current_label()
                self.update_points_list()
            else:
                messagebox.showinfo("Info", "Select a placed landmark to edit.")

    def toggle_zoom(self):
        self.zoom_level = 2 if self.zoom_level == 1 else 1
        self.update_image()

    def click(self, event):
        if self.current_index >= len(landmarks):
            return
        x, y = (self.canvas.canvasx(event.x) / self.zoom_level), (self.canvas.canvasy(event.y) / self.zoom_level)
        self.points[landmarks[self.current_index]] = (int(x), int(y))
        self.current_index += 1
        self.update_current_label()
        self.update_points_list()
        self.update_dots()

    def motion(self, event):
        x, y = int(self.canvas.canvasx(event.x) / self.zoom_level), int(self.canvas.canvasy(event.y) / self.zoom_level)
        self.tooltip.config(text=f"{x},{y}")
        self.tooltip.place(x=event.x_root - self.root.winfo_rootx() + 10, y=event.y_root - self.root.winfo_rooty() + 10)

    def leave(self, event):
        self.tooltip.place_forget()

    def save_to_excel(self):
        if any(p is None for p in self.points.values()):
            messagebox.showwarning("Warning", "All landmarks must be set before saving.")
            return
        # Load existing Excel file
        try:
            df = pd.read_excel(EXCEL_OUT)
        except FileNotFoundError:
            messagebox.showerror("Error", f"Excel file {EXCEL_OUT} not found. Run conversion_and_excel.py first.")
            return
        frame_num = int(self.current_filename.split('_')[1].split('.')[0]) - 1  # e.g., frame_001.png -> 0
        for lm, (x, y) in self.points.items():
            df.at[frame_num, lm] = f"{x},{y}"
        df.to_excel(EXCEL_OUT, index=False)
        messagebox.showinfo("Success", f"Points saved to {EXCEL_OUT} for frame {frame_num}")

    def next_image(self):
        self.current_file_index += 1
        if self.current_file_index < len(self.files):
            self.load_image(self.files[self.current_file_index])
        else:
            messagebox.showinfo("End", "No more images.")

# === Main Setup ===
try:
    print("Initializing Tkinter for annotator...")
    root = tk.Tk()
    print("Tkinter initialized successfully.")
    root.title("Image Landmark Annotator")
    app = Annotator(root)
    print("Annotator initialized. Ready for use.")
    root.mainloop()
except Exception as e:
    print(f"Initialization failed: {e}")
    print("Ensure 'pip install Pillow pandas' and that 'images' directory contains PNGs from conversion_and_excel.py.")
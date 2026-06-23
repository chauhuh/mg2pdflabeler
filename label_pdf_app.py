import os
import re
import sys
import threading
import queue
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
import pypdf

# Costco/MG2 sheet pattern (e.g., TS101, A101, A202.1, PH-A101)
SHEET_PATTERN = re.compile(r'^[A-Z][A-Z0-9-]*\d+(?:\.\d+)?[A-Za-z0-9-]*$')

class LabelerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Costco/MG2 PDF Page Labeler")
        self.root.geometry("680x520")
        self.root.minsize(600, 450)
        
        # Color palette
        self.primary_color = "#1e3d59"     # Dark blue
        self.secondary_color = "#17b978"   # Success green
        self.bg_color = "#f5f5f5"          # Light gray
        self.text_color = "#333333"
        
        self.root.configure(bg=self.bg_color)
        
        # Grid layout configuration
        self.root.rowconfigure(3, weight=1)
        self.root.columnconfigure(0, weight=1)
        
        # Queue for thread-safe UI updates
        self.log_queue = queue.Queue()
        self.is_processing = False
        
        self._build_styles()
        self._create_widgets()
        
        # Start queue checking loop
        self.root.after(100, self._check_queue)

    def _build_styles(self):
        self.style = ttk.Style()
        self.style.theme_use('vista' if 'vista' in self.style.theme_names() else 'clam')
        
        # Configure fonts and styles
        self.style.configure('.', font=('Segoe UI', 10), background=self.bg_color, foreground=self.text_color)
        self.style.configure('Header.TLabel', font=('Segoe UI', 14, 'bold'), background=self.primary_color, foreground='white')
        self.style.configure('Action.TButton', font=('Segoe UI', 10, 'bold'), foreground='white', background=self.primary_color)
        self.style.configure('Browse.TButton', font=('Segoe UI', 9))
        
        # Checkbox background config
        self.style.configure('TCheckbutton', background=self.bg_color)

    def _create_widgets(self):
        # 1. Header Frame
        header_frame = tk.Frame(self.root, bg=self.primary_color, height=60)
        header_frame.grid(row=0, column=0, sticky="ew", columnspan=2)
        header_frame.grid_propagate(False)
        header_frame.columnconfigure(0, weight=1)
        header_frame.rowconfigure(0, weight=1)
        
        header_label = ttk.Label(
            header_frame, 
            text="Costco / MG2 PDF Page Labeler", 
            style="Header.TLabel"
        )
        header_label.grid(row=0, column=0, padx=20, sticky="w")

        # 2. Main Content Frame
        content_frame = tk.Frame(self.root, bg=self.bg_color, padx=20, pady=15)
        content_frame.grid(row=1, column=0, sticky="nsew")
        content_frame.columnconfigure(1, weight=1)

        # File selection row
        ttk.Label(content_frame, text="Target PDF File:").grid(row=0, column=0, sticky="w", pady=5)
        self.file_path_var = tk.StringVar()
        self.file_path_entry = ttk.Entry(content_frame, textvariable=self.file_path_var, width=50)
        self.file_path_entry.grid(row=0, column=1, sticky="ew", padx=(5, 5), pady=5)
        
        browse_btn = ttk.Button(content_frame, text="Browse...", command=self._browse_file, style="Browse.TButton")
        browse_btn.grid(row=0, column=2, padx=(5, 0), pady=5)

        # Output options row
        self.inplace_var = tk.BooleanVar(value=False)
        self.inplace_check = ttk.Checkbutton(
            content_frame, 
            text="Save in-place (keeps backup as original_name.pdf.bak)", 
            variable=self.inplace_var,
            style="TCheckbutton"
        )
        self.inplace_check.grid(row=1, column=0, columnspan=3, sticky="w", pady=(10, 2))

        self.local_links_var = tk.BooleanVar(value=False)
        self.local_links_check = ttk.Checkbutton(
            content_frame,
            text="Convert Autodesk/Forma links to local sheet links",
            variable=self.local_links_var,
            style="TCheckbutton"
        )
        self.local_links_check.grid(row=2, column=0, columnspan=3, sticky="w", pady=(2, 5))

        # 3. Action Section
        self.action_frame = tk.Frame(self.root, bg=self.bg_color, padx=20, pady=5)
        self.action_frame.grid(row=2, column=0, sticky="ew")
        self.action_frame.columnconfigure(0, weight=1)

        self.start_btn = ttk.Button(
            self.action_frame, 
            text="Label PDF Pages", 
            command=self._start_processing,
            width=20
        )
        self.start_btn.grid(row=0, column=0, pady=10, ipady=4)

        # Progress bar & status label
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            self.action_frame, 
            variable=self.progress_var, 
            maximum=100
        )
        self.progress_bar.grid(row=1, column=0, sticky="ew", pady=(5, 2))

        self.status_var = tk.StringVar(value="Ready")
        self.status_label = ttk.Label(self.action_frame, textvariable=self.status_var, font=('Segoe UI', 9, 'italic'))
        self.status_label.grid(row=2, column=0, sticky="w", pady=(2, 10))

        # 4. Log Output Frame
        log_frame = tk.Frame(self.root, bg=self.bg_color, padx=20, pady=0)
        log_frame.grid(row=3, column=0, sticky="nsew", pady=(0, 20))
        log_frame.rowconfigure(1, weight=1)
        log_frame.columnconfigure(0, weight=1)

        ttk.Label(log_frame, text="Activity Log:").grid(row=0, column=0, sticky="w", pady=(0, 5))
        
        self.log_text = ScrolledText(
            log_frame, 
            wrap=tk.WORD, 
            font=('Consolas', 9), 
            bg="white", 
            fg="#222222", 
            borderwidth=1, 
            relief="solid"
        )
        self.log_text.grid(row=1, column=0, sticky="nsew")
        self.log_text.config(state=tk.DISABLED)

    def _browse_file(self):
        file_path = filedialog.askopenfilename(
            title="Select PDF Drawing Set",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            # Convert backslashes for nice display
            self.file_path_var.set(os.path.normpath(file_path))
            self._log(f"Selected file: {file_path}")

    def _log(self, message):
        """Append message to log text widget (thread-safe through queue)."""
        self.log_queue.put(("log", message))

    def _update_status(self, text):
        self.log_queue.put(("status", text))

    def _update_progress(self, val):
        self.log_queue.put(("progress", val))

    def _check_queue(self):
        """Poll the queue for UI updates."""
        try:
            while True:
                msg_type, data = self.log_queue.get_nowait()
                if msg_type == "log":
                    self.log_text.config(state=tk.NORMAL)
                    self.log_text.insert(tk.END, data + "\n")
                    self.log_text.see(tk.END)
                    self.log_text.config(state=tk.DISABLED)
                elif msg_type == "status":
                    self.status_var.set(data)
                elif msg_type == "progress":
                    self.progress_var.set(data)
                elif msg_type == "complete":
                    self._on_process_complete(data)
                elif msg_type == "error":
                    self._on_process_error(data)
        except queue.Empty:
            pass
        
        self.root.after(100, self._check_queue)

    def _start_processing(self):
        pdf_path = self.file_path_var.get().strip()
        if not pdf_path:
            messagebox.showwarning("No File", "Please select a PDF file first.")
            return
            
        if not os.path.exists(pdf_path):
            messagebox.showerror("Error", f"The file '{pdf_path}' does not exist.")
            return

        self.is_processing = True
        self.start_btn.config(state=tk.DISABLED)
        self.progress_var.set(0)
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
        
        # Launch parsing thread
        thread = threading.Thread(target=self._process_pdf_thread, args=(pdf_path, self.inplace_var.get(), self.local_links_var.get()))
        thread.daemon = True
        thread.start()

    def _extract_sheets_from_text(self, text):
        words = re.split(r'[\s/:\(\),]+', text)
        sheets = []
        for w in words:
            w_clean = w.strip('.-')
            if SHEET_PATTERN.match(w_clean):
                sheets.append(w_clean)
        return sheets

    def _process_pdf_thread(self, pdf_path, inplace, local_links):
        try:
            self._update_status("Opening PDF...")
            self._log(f"Opening PDF: {pdf_path}")
            
            reader = pypdf.PdfReader(pdf_path)
            total_pages = len(reader.pages)
            self._log(f"Total pages to process: {total_pages}")
            
            writer = pypdf.PdfWriter()
            success_count = 0
            sheet_to_page = {}
            cached_text_blocks = {}
            
            for idx in range(total_pages):
                page = reader.pages[idx]
                width = float(page.mediabox.width)
                height = float(page.mediabox.height)
                
                found_blocks = []
                
                def visitor(text, cm, tm, font_dict, font_size):
                    t = text.strip()
                    if t:
                        x = tm[4]
                        y = tm[5]
                        found_blocks.append((x, y, t))
                
                # Extract text using visitor_text
                page.extract_text(visitor_text=visitor)
                
                # Filter candidates in the bottom-right quadrant: X > 80% of width, Y < 18% of height
                candidates = []
                for x, y, text in found_blocks:
                    if x > width * 0.80 and y < height * 0.18:
                        lines = [line.strip() for line in text.split('\n') if line.strip()]
                        for line in lines:
                            sheets = self._extract_sheets_from_text(line)
                            for s in sheets:
                                candidates.append((y, s))
                
                # Copy page to writer
                writer.add_page(page)
                
                sheet_num = None
                if candidates:
                    # Sort by Y ascending (lowest first, which is the sheet number in the bottom right corner)
                    candidates.sort(key=lambda item: item[0])
                    sheet_num = candidates[0][1]
                    success_count += 1
                    writer.set_page_label(idx, idx, prefix=sheet_num)
                    self._log(f"  Page {idx + 1:03d}: Detected -> {sheet_num}")
                    sheet_to_page[sheet_num] = idx
                else:
                    writer.set_page_label(idx, idx, prefix=f"Page {idx + 1}")
                    self._log(f"  Page {idx + 1:03d}: WARNING -> No sheet number found, using fallback Page {idx+1}")
                
                if local_links:
                    # Pre-filter and cache only text blocks containing sheet numbers
                    sheet_blocks = []
                    for x, y, text in found_blocks:
                        sheets = self._extract_sheets_from_text(text)
                        if sheets:
                            sheet_blocks.append((x, y, sheets))
                    cached_text_blocks[idx] = sheet_blocks

                # Update progress
                progress = int(((idx + 1) / total_pages) * 100)
                self._update_progress(progress)
                self._update_status(f"Processing page {idx + 1} of {total_pages}...")
                
            # Link conversion pass
            if local_links:
                self._update_status("Converting links...")
                self._log("\nConverting online Autodesk/Forma links to local page links...")
                converted_count = 0
                writer_pages = writer.pages
                for idx in range(total_pages):
                    page = writer_pages[idx]
                    
                    has_links = False
                    if "/Annots" in page:
                        annots = page["/Annots"]
                        if hasattr(annots, "get_object"):
                            annots_obj = annots.get_object()
                        else:
                            annots_obj = annots
                        for annot in annots_obj:
                            annot_obj = annot.get_object()
                            if annot_obj.get("/Subtype") == "/Link":
                                has_links = True
                                break
                                
                    if not has_links:
                        continue
                        
                    sheet_blocks = cached_text_blocks.get(idx, [])
                    if not sheet_blocks:
                        continue
                        
                    annots = page["/Annots"]
                    if hasattr(annots, "get_object"):
                        annots_obj = annots.get_object()
                    else:
                        annots_obj = annots
                        
                    for annot in annots_obj:
                        annot_obj = annot.get_object()
                        if annot_obj.get("/Subtype") != "/Link":
                            continue
                            
                        action = annot_obj.get("/A")
                        if not action:
                            continue
                            
                        action_obj = action.get_object()
                        if action_obj.get("/S") != "/URI":
                            continue
                            
                        uri = action_obj.get("/URI")
                        if not uri or "acc.autodesk.com" not in uri:
                            continue
                            
                        rect = annot_obj.get("/Rect")
                        x1, y1, x2, y2 = float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])
                        
                        best_sheet = None
                        min_dist = float('inf')
                        for tx, ty, sheets in sheet_blocks:
                            h_dist = 0
                            if tx < x1:
                                h_dist = x1 - tx
                            elif tx > x2:
                                h_dist = tx - x2
                                
                            v_dist = 0
                            if ty < y1:
                                v_dist = y1 - ty
                            elif ty > y2:
                                v_dist = ty - y2
                                
                            if v_dist < 35 and h_dist < 80:
                                dist = (h_dist**2 + v_dist**2)**0.5
                                if dist < min_dist:
                                    min_dist = dist
                                    best_sheet = sheets[-1]
                                    
                        if best_sheet and best_sheet in sheet_to_page:
                            target_page_idx = sheet_to_page[best_sheet]
                            target_page = writer_pages[target_page_idx]
                            target_page_ref = target_page.indirect_reference
                            
                            from pypdf.generic import NameObject, ArrayObject
                            
                            action_obj[NameObject("/S")] = NameObject("/GoTo")
                            if NameObject("/URI") in action_obj:
                                del action_obj[NameObject("/URI")]
                            if NameObject("/IsMap") in action_obj:
                                del action_obj[NameObject("/IsMap")]
                                
                            dest_array = ArrayObject([target_page_ref, NameObject("/Fit")])
                            action_obj[NameObject("/D")] = dest_array
                            
                            converted_count += 1
                            self._log(f"  Page {idx + 1:03d}: Converted link to local Sheet {best_sheet} (Page {target_page_idx + 1})")
                self._log(f"Successfully converted {converted_count} links to local pages.\n")

            self._update_status("Saving document...")
            
            if inplace:
                backup_path = pdf_path + ".bak"
                self._log(f"Saving in-place. Creating backup at: {backup_path}")
                if os.path.exists(backup_path):
                    os.remove(backup_path)
                os.rename(pdf_path, backup_path)
                output_path = pdf_path
            else:
                base, ext = os.path.splitext(pdf_path)
                output_path = f"{base}_labeled{ext}"
                
            self._log(f"Saving PDF to: {output_path}")
            with open(output_path, "wb") as f:
                writer.write(f)
            
            self.log_queue.put(("complete", (success_count, total_pages, output_path)))
            
        except Exception as e:
            self._log(f"ERROR: {str(e)}")
            self.log_queue.put(("error", str(e)))

    def _on_process_complete(self, data):
        success_count, total_pages, output_path = data
        self.is_processing = False
        self.start_btn.config(state=tk.NORMAL)
        self.status_var.set("Finished successfully!")
        
        msg = f"Successfully labeled {success_count} of {total_pages} pages.\n\nFile saved to:\n{output_path}"
        messagebox.showinfo("Processing Complete", msg)

    def _on_process_error(self, err_msg):
        self.is_processing = False
        self.start_btn.config(state=tk.NORMAL)
        self.status_var.set("Error occurred.")
        
        messagebox.showerror("Error", f"An error occurred during processing:\n\n{err_msg}")


if __name__ == "__main__":
    # Fix scaling on high-DPI Windows screens
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
        
    root = tk.Tk()
    app = LabelerApp(root)
    root.mainloop()

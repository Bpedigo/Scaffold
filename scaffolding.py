"""Folder Scaffold Builder.

Design a tree of folders in a GUI, then create the whole structure inside
the present working directory with one click.
"""

import datetime
import os
import re
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

# When started with pythonw there is no console, so errors would vanish.
# Record them in a log file next to this script instead.
ERROR_LOG = Path(__file__).with_name("scaffold_errors.log")


def log_error(exc_type, exc, tb) -> str:
    """Append a traceback to ERROR_LOG and return it as text."""
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    try:
        with ERROR_LOG.open("a", encoding="utf-8") as f:
            f.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}\n")
    except OSError:
        pass
    return text


def _fatal_error(exc_type, exc, tb):
    """Last resort for errors that would close the program (including startup)."""
    log_error(exc_type, exc, tb)
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Folder Scaffold Builder",
            f"The program hit an error and has to close:\n\n{exc}\n\n"
            f"Details were saved to:\n{ERROR_LOG}",
        )
        root.destroy()
    except Exception:
        pass


sys.excepthook = _fatal_error

import customtkinter as ctk  # noqa: E402  (after the hook so a missing install is reported)

INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def validate_name(name: str) -> str | None:
    """Return an error message if the folder name is not usable, else None."""
    if not name.strip():
        return "Name cannot be empty."
    if name in (".", ".."):
        return "Name cannot be '.' or '..'."
    if INVALID_CHARS.search(name):
        return 'Name cannot contain any of: < > : " / \\ | ? *'
    if name.endswith((" ", ".")):
        return "Name cannot end with a space or a period."
    if name.split(".")[0].upper() in RESERVED_NAMES:
        return f"'{name}' is a reserved name on Windows."
    return None


MAX_SERIES = 1000
_SEP = r"\s*(?:-|–|—|\bto\b)\s*"
MONTH_RANGE = re.compile(rf"^(.*?)(\d{{4}})-(\d{{1,2}}){_SEP}(\d{{4}})-(\d{{1,2}})(.*)$", re.I)
NUMBER_RANGE = re.compile(rf"^(.*?)(\d+){_SEP}(\d+)(.*)$", re.I)


def expand_series(pattern: str) -> list[str]:
    """Turn a pattern like 'Week 1-12' or '2024-01 to 2024-12' into names.

    Number ranges may count up or down. A leading zero on the first number
    ('01-12') pads every number to that width. Month ranges must go forward.
    Raises ValueError with a readable message if the pattern can't be used.
    """
    text = pattern.strip()
    if not text:
        raise ValueError("Type a pattern to see the folders it makes.")

    m = MONTH_RANGE.match(text)
    if m:
        prefix, y1, m1, y2, m2, suffix = m.groups()
        y1, m1, y2, m2 = int(y1), int(m1), int(y2), int(m2)
        if not (1 <= m1 <= 12 and 1 <= m2 <= 12):
            raise ValueError("Months must be between 01 and 12.")
        start, end = y1 * 12 + m1 - 1, y2 * 12 + m2 - 1
        if end < start:
            raise ValueError("The end month comes before the start month.")
        if end - start + 1 > MAX_SERIES:
            raise ValueError(f"That would make more than {MAX_SERIES} folders.")
        return [f"{prefix}{i // 12}-{i % 12 + 1:02d}{suffix}" for i in range(start, end + 1)]

    m = NUMBER_RANGE.match(text)
    if m:
        prefix, a, b, suffix = m.groups()
        start, end = int(a), int(b)
        width = len(a) if a.startswith("0") and len(a) > 1 else 0
        step = 1 if end >= start else -1
        if abs(end - start) + 1 > MAX_SERIES:
            raise ValueError(f"That would make more than {MAX_SERIES} folders.")
        return [f"{prefix}{n:0{width}d}{suffix}" for n in range(start, end + step, step)]

    raise ValueError("No range found. Use something like 'Week 1-12' or '2024-01 to 2024-12'.")


class SeriesDialog(ctk.CTkToplevel):
    """Ask for a series pattern, show a live preview, return the names."""

    def __init__(self, master, target_text, check):
        super().__init__(master)
        self.title("Add Numbered Series")
        self.geometry("440x460")
        self.minsize(380, 360)
        self.transient(master)
        self.result = None
        self._check = check
        self._names = []

        ctk.CTkLabel(self, text=target_text, anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=16, pady=(16, 6))
        ctk.CTkLabel(
            self, anchor="w", justify="left", wraplength=400,
            text="Pattern, for example:\n  Week 1-12      Chapter 01-20      Take 10 to 1\n"
                 "  2024-01 to 2024-12      Photos 2025-06 - 2025-09",
        ).pack(fill="x", padx=16)

        self.entry = ctk.CTkEntry(self, placeholder_text="Week 1-12")
        self.entry.pack(fill="x", padx=16, pady=(8, 4))
        self.entry.bind("<KeyRelease>", lambda _e: self._refresh())
        self.entry.bind("<Return>", lambda _e: self._ok())
        self.bind("<Escape>", lambda _e: self.destroy())

        self.status = ctk.CTkLabel(self, text="", anchor="w")
        self.status.pack(fill="x", padx=16)

        self.preview = ctk.CTkTextbox(self, state="disabled")
        self.preview.pack(fill="both", expand=True, padx=16, pady=4)

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=(4, 16))
        self.btn_add = ctk.CTkButton(buttons, text="Add", width=100, command=self._ok)
        self.btn_add.pack(side="right")
        ctk.CTkButton(buttons, text="Cancel", width=100, fg_color="gray40",
                      hover_color="gray30", command=self.destroy).pack(side="right", padx=8)

        self._refresh()
        # CTkToplevel needs a moment to appear before it can take focus/grab.
        self.after(150, self._take_focus)

    def _take_focus(self):
        self.lift()
        self.entry.focus_set()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _refresh(self):
        lines, ok = [], False
        try:
            self._names = expand_series(self.entry.get())
        except ValueError as exc:
            self._names = []
            self.status.configure(text=str(exc))
        else:
            problems = 0
            for name in self._names:
                error = self._check(name)
                if error:
                    problems += 1
                    lines.append(f"✗ {name}   ({error})")
                else:
                    lines.append(f"  {name}")
            count = len(self._names)
            if problems:
                self.status.configure(text=f"{count} folders, {problems} with problems. Fix the pattern to add.")
            else:
                self.status.configure(text=f"{count} folder{'s' if count != 1 else ''} will be added.")
                ok = True

        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("end", "\n".join(lines))
        self.preview.configure(state="disabled")
        self.btn_add.configure(state="normal" if ok else "disabled")

    def _ok(self):
        if self.btn_add.cget("state") == "normal":
            self.result = self._names
            self.destroy()


class ScaffoldApp(ctk.CTk):
    WHERE_TOP = "Top level"
    WHERE_INSIDE = "Inside selected"

    def __init__(self):
        super().__init__()
        self.custom_dir: Path | None = None

        self.title("Folder Scaffold Builder")
        self.geometry("780x720")
        self.minsize(600, 600)

        # Only the tree row stretches; every other row keeps its natural
        # height, so the controls never get squeezed.
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_header()       # row 0
        self._build_add_bar()      # row 1
        self._build_tree()         # row 2
        self._build_tree_tools()   # row 3
        self._build_log()          # row 4
        self._build_destination()  # row 5
        self._build_create()       # row 6
        self._build_context_menu()
        self._style_tree()
        self._show_destination()
        self._update_buttons()

    # ---------- layout ----------

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 4))

        ctk.CTkLabel(header, text="Folder Scaffold Builder",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(side="left")
        self.appearance = ctk.CTkOptionMenu(
            header, values=["System", "Light", "Dark"], width=110,
            command=self._change_appearance,
        )
        self.appearance.pack(side="right")
        ctk.CTkLabel(header, text="Theme").pack(side="right", padx=(0, 8))

    def _build_add_bar(self):
        bar = ctk.CTkFrame(self)
        bar.grid(row=1, column=0, sticky="ew", padx=16, pady=6)
        bar.grid_columnconfigure(0, weight=1)

        self.name_entry = ctk.CTkEntry(
            bar, placeholder_text="New folder name, then press Enter", height=34
        )
        self.name_entry.grid(row=0, column=0, sticky="ew", padx=(10, 6), pady=(10, 6))
        self.name_entry.bind("<Return>", lambda _e: self.add_folder())

        self.btn_add = ctk.CTkButton(bar, text="Add", width=80, height=34,
                                     command=self.add_folder)
        self.btn_add.grid(row=0, column=1, padx=(0, 6), pady=(10, 6))
        self.btn_series = ctk.CTkButton(bar, text="Series…", width=90, height=34,
                                        command=self.add_series)
        self.btn_series.grid(row=0, column=2, padx=(0, 10), pady=(10, 6))

        where = ctk.CTkFrame(bar, fg_color="transparent")
        where.grid(row=1, column=0, columnspan=3, sticky="ew", padx=10, pady=(0, 10))
        ctk.CTkLabel(where, text="Add to:").pack(side="left", padx=(0, 8))
        self.where = ctk.CTkSegmentedButton(
            where, values=[self.WHERE_TOP, self.WHERE_INSIDE],
            command=lambda _v: self._update_buttons(),
        )
        self.where.set(self.WHERE_TOP)
        self.where.pack(side="left")
        self.where_hint = ctk.CTkLabel(where, text="", text_color=("gray35", "gray65"),
                                       anchor="w")
        self.where_hint.pack(side="left", padx=12, fill="x", expand=True)

    def _build_tree(self):
        frame = ctk.CTkFrame(self)
        frame.grid(row=2, column=0, sticky="nsew", padx=16, pady=(6, 0))
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(frame, show="tree", selectmode="browse")
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)

        scroll = ctk.CTkScrollbar(frame, command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns", padx=(0, 4), pady=8)
        self.tree.configure(yscrollcommand=scroll.set)

        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_buttons())
        self.tree.bind("<Double-1>", lambda _e: self.rename_folder())
        self.tree.bind("<Delete>", lambda _e: self.delete_folder())
        self.tree.bind("<F2>", lambda _e: self.rename_folder())
        self.tree.bind("<Button-3>", self._on_right_click)
        # Click on empty space clears the selection.
        self.tree.bind("<Button-1>", self._on_tree_click, add="+")

    def _build_tree_tools(self):
        tools = ctk.CTkFrame(self, fg_color="transparent")
        tools.grid(row=3, column=0, sticky="ew", padx=16, pady=6)

        def outline(text, command, text_color=("gray10", "gray90")):
            btn = ctk.CTkButton(
                tools, text=text, command=command, width=96, height=28,
                fg_color="transparent", border_width=1,
                border_color=("gray60", "gray40"), text_color=text_color,
                hover_color=("gray85", "gray25"),
            )
            btn.pack(side="left", padx=(0, 6))
            return btn

        self.btn_rename = outline("Rename", self.rename_folder)
        self.btn_delete = outline("Delete", self.delete_folder,
                                  text_color=("#b23b3b", "#e06666"))
        outline("Expand all", lambda: self._set_open(True))
        outline("Collapse all", lambda: self._set_open(False))
        ctk.CTkLabel(tools, text="Right-click a folder for more",
                     text_color=("gray40", "gray60")).pack(side="right")

    def _build_log(self):
        box = ctk.CTkFrame(self, fg_color="transparent")
        box.grid(row=4, column=0, sticky="ew", padx=16, pady=(4, 6))
        box.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(box, text="Report", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, sticky="w")
        self.log = ctk.CTkTextbox(box, height=110, state="disabled")
        self.log.grid(row=1, column=0, sticky="ew")

    def _build_destination(self):
        dest = ctk.CTkFrame(self)
        dest.grid(row=5, column=0, sticky="ew", padx=16, pady=6)

        top = ctk.CTkFrame(dest, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(10, 6))
        ctk.CTkLabel(top, text="Create in:", font=ctk.CTkFont(weight="bold")).pack(
            side="left", padx=(0, 12))
        self.dest_mode = tk.StringVar(value="cwd")
        ctk.CTkRadioButton(top, text="Current folder", variable=self.dest_mode,
                           value="cwd", command=self._on_dest_change).pack(side="left", padx=(0, 16))
        ctk.CTkRadioButton(top, text="A folder I choose", variable=self.dest_mode,
                           value="custom", command=self._on_dest_change).pack(side="left")

        bottom = ctk.CTkFrame(dest, fg_color="transparent")
        bottom.pack(fill="x", padx=10, pady=(0, 2))
        self.btn_browse = ctk.CTkButton(bottom, text="Browse…", width=90,
                                        command=self.browse_destination)
        self.btn_browse.pack(side="right", padx=(6, 0))
        self.dest_entry = ctk.CTkEntry(
            bottom, placeholder_text="Paste or type a folder path, or click Browse…")
        self.dest_entry.pack(side="left", fill="x", expand=True)
        # Typing or pasting a path switches to "A folder I choose";
        # Enter or leaving the box tidies the path up.
        self.dest_entry.bind("<KeyRelease>", lambda _e: self._on_dest_typed())
        self.dest_entry.bind("<<Paste>>", lambda _e: self.after(10, self._on_dest_typed))
        self.dest_entry.bind("<Return>", lambda _e: self._apply_typed_path())
        self.dest_entry.bind("<FocusOut>", lambda _e: self._apply_typed_path())

        self.dest_status = ctk.CTkLabel(dest, text="", anchor="w", height=20)
        self.dest_status.pack(fill="x", padx=12, pady=(0, 6))

    def _build_create(self):
        self.btn_create = ctk.CTkButton(
            self, text="Create Folders", command=self.create_folders, height=48,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#2e8b57", hover_color="#246b44",
        )
        self.btn_create.grid(row=6, column=0, sticky="ew", padx=16, pady=(6, 16))

    def _build_context_menu(self):
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="New subfolder…", command=self._menu_new_subfolder)
        self.menu.add_command(label="Add series inside…",
                              command=lambda: self.add_series(self._selected()))
        self.menu.add_separator()
        self.menu.add_command(label="Rename…", command=self.rename_folder)
        self.menu.add_command(label="Delete", command=self.delete_folder)

    def _style_tree(self):
        """Make the ttk Treeview match the current CustomTkinter theme."""
        dark = ctk.get_appearance_mode() == "Dark"
        bg = "#2b2b2b" if dark else "#f5f5f5"
        fg = "#e6e6e6" if dark else "#1a1a1a"
        sel = "#1f6aa5"

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", background=bg, fieldbackground=bg, foreground=fg,
                        rowheight=26, borderwidth=0, font=("Segoe UI", 11))
        style.map("Treeview", background=[("selected", sel)],
                  foreground=[("selected", "#ffffff")])
        style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    def _change_appearance(self, mode):
        ctk.set_appearance_mode(mode)
        self.after(50, self._style_tree)

    # ---------- helpers ----------

    def _on_tree_click(self, event):
        if not self.tree.identify_row(event.y):
            self.tree.selection_remove(self.tree.selection())
            self._update_buttons()

    def _on_right_click(self, event):
        row = self.tree.identify_row(event.y)
        if not row:
            return
        self.tree.selection_set(row)
        self.tree.focus(row)
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _all_items(self, parent=""):
        for child in self.tree.get_children(parent):
            yield child
            yield from self._all_items(child)

    def _add_target(self):
        """Parent for new folders: '' for top level, an item id, or None if
        'Inside selected' is chosen but nothing is selected."""
        if self.where.get() == self.WHERE_INSIDE:
            return self._selected()
        return ""

    def _update_buttons(self):
        sel = self._selected()
        state = "normal" if sel else "disabled"
        for btn in (self.btn_rename, self.btn_delete):
            btn.configure(state=state)

        target = self._add_target()
        if target is None:
            hint, add_state = "Select a folder in the tree first", "disabled"
        elif target:
            hint, add_state = f"→ inside {self._path_of(target)}", "normal"
        else:
            hint, add_state = "→ as a new top-level folder", "normal"
        self.where_hint.configure(text=hint)
        self.btn_add.configure(state=add_state)
        self.btn_series.configure(state=add_state)

        count = sum(1 for _ in self._all_items())
        if count:
            self.btn_create.configure(
                state="normal", text=f"Create {count} Folder{'s' if count != 1 else ''}")
        else:
            self.btn_create.configure(state="disabled", text="Create Folders")

    def _set_open(self, is_open, item=""):
        for child in self.tree.get_children(item):
            self.tree.item(child, open=is_open)
            self._set_open(is_open, child)

    def _selected(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    def _sibling_names(self, parent, exclude=None):
        return {
            self.tree.item(i, "text").lower()
            for i in self.tree.get_children(parent) if i != exclude
        }

    def _check_name(self, name, parent, exclude=None):
        """Validate a name for use under `parent`. Returns error or None."""
        error = validate_name(name)
        if error:
            return error
        if name.lower() in self._sibling_names(parent, exclude):
            return f"A folder named '{name}' already exists at this level."
        return None

    def _insert(self, parent, name):
        """Validate and insert one folder. Returns the new item id or None."""
        error = self._check_name(name, parent)
        if error:
            self._write_log(f"Not added: {error}")
            return None
        if parent:
            self.tree.item(parent, open=True)
        item = self.tree.insert(parent, "end", text=name)
        self.tree.see(item)
        return item

    def _path_of(self, item):
        parts = []
        while item:
            parts.append(self.tree.item(item, "text"))
            item = self.tree.parent(item)
        return Path(*reversed(parts))

    def report_callback_exception(self, exc_type, exc, tb):
        """An error inside a button/key handler: log it and keep the app open."""
        log_error(exc_type, exc, tb)
        self._write_log(f"Something went wrong: {exc}\n"
                        f"(Details saved to {ERROR_LOG.name} in the program folder.)")

    def _write_log(self, text, clear=False):
        self.log.configure(state="normal")
        if clear:
            self.log.delete("1.0", "end")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ---------- destination ----------

    def _target_dir(self) -> Path:
        if self.dest_mode.get() == "custom" and self.custom_dir:
            return self.custom_dir
        return Path.cwd()

    @staticmethod
    def _clean_path(text: str) -> str:
        """Tidy a pasted path: trim spaces and the quotes that Explorer's
        'Copy as path' adds, and expand ~ and %VARS%."""
        text = text.strip().strip('"').strip("'").strip()
        return os.path.expandvars(os.path.expanduser(text)) if text else ""

    def _set_dest_status(self, text, ok=None):
        colors = {True: ("#1e7a46", "#5cc98a"), False: ("#b23b3b", "#e06666"),
                  None: ("gray40", "gray60")}
        self.dest_status.configure(text=text, text_color=colors[ok])

    def _show_destination(self):
        self.dest_entry.delete(0, "end")
        if self.dest_mode.get() == "custom" and not self.custom_dir:
            self._set_dest_status("Paste or type a folder path, or click Browse…")
            return
        self.dest_entry.insert(0, str(self._target_dir()))
        self._set_dest_status("✓ Folder found" if self._target_dir().is_dir()
                              else "✗ No folder at this path", self._target_dir().is_dir())

    def _on_dest_typed(self):
        text = self._clean_path(self.dest_entry.get())
        if self.dest_mode.get() == "cwd" and text != str(Path.cwd()):
            self.dest_mode.set("custom")
        if not text:
            self._set_dest_status("Paste or type a folder path, or click Browse…")
        elif Path(text).is_dir():
            self._set_dest_status("✓ Folder found", True)
        else:
            self._set_dest_status("✗ No folder at this path", False)

    def _apply_typed_path(self):
        """Use whatever is in the path box. Returns True if it is a real folder."""
        if self.dest_mode.get() == "cwd":
            return True
        text = self._clean_path(self.dest_entry.get())
        if not text:
            self.custom_dir = None
            self._set_dest_status("Paste or type a folder path, or click Browse…")
            return False
        path = Path(text)
        if not path.is_dir():
            self.custom_dir = None
            self._set_dest_status("✗ No folder at this path", False)
            return False
        self.custom_dir = path.resolve()
        if self.dest_entry.get() != str(self.custom_dir):
            self.dest_entry.delete(0, "end")
            self.dest_entry.insert(0, str(self.custom_dir))
        self._set_dest_status("✓ Folder found", True)
        return True

    def _on_dest_change(self):
        self._show_destination()
        if self.dest_mode.get() == "custom" and not self.custom_dir:
            self.dest_entry.focus_set()

    def browse_destination(self):
        chosen = filedialog.askdirectory(
            parent=self, title="Choose where to create the folders",
            initialdir=str(self.custom_dir or Path.cwd()),
        )
        if chosen:
            self.custom_dir = Path(chosen).resolve()
            self.dest_mode.set("custom")
            self._show_destination()

    # ---------- actions ----------

    def add_folder(self):
        parent = self._add_target()
        if parent is None:
            self._write_log("Select a folder in the tree, or switch 'Add to' to Top level.")
            return
        name = self.name_entry.get().strip()
        if not name:
            self.name_entry.focus_set()
            return
        item = self._insert(parent, name)
        if not item:
            return
        # Inside mode keeps the parent selected so siblings can be added in a row;
        # top-level mode selects the new folder, ready to fill it next.
        self.tree.selection_set(parent or item)
        self.name_entry.delete(0, "end")
        self.name_entry.focus_set()
        self._update_buttons()

    def _menu_new_subfolder(self):
        parent = self._selected()
        if not parent:
            return
        dialog = ctk.CTkInputDialog(text=f"New folder inside '{self.tree.item(parent, 'text')}':",
                                    title="New Subfolder")
        name = (dialog.get_input() or "").strip()
        if name and self._insert(parent, name):
            self._update_buttons()

    def add_series(self, parent=None):
        """Add a numbered series under `parent` (default: the 'Add to' target)."""
        if parent is None:
            parent = self._add_target()
            if parent is None:
                return
        target = (f"Adding inside: {self._path_of(parent)}" if parent
                  else "Adding as top-level folders")
        dialog = SeriesDialog(self, target, lambda name: self._check_name(name, parent))
        self.wait_window(dialog)
        if not dialog.result:
            return
        if parent:
            self.tree.item(parent, open=True)
        for name in dialog.result:
            self.tree.insert(parent, "end", text=name)
        self._write_log(f"Added {len(dialog.result)} folders: "
                        f"{dialog.result[0]} … {dialog.result[-1]}")
        self._update_buttons()

    def rename_folder(self):
        item = self._selected()
        if not item:
            return
        old = self.tree.item(item, "text")
        dialog = ctk.CTkInputDialog(text=f"Rename '{old}' to:", title="Rename Folder")
        new = (dialog.get_input() or "").strip()
        if not new or new == old:
            return
        error = self._check_name(new, self.tree.parent(item), exclude=item)
        if error:
            self._write_log(f"Not renamed: {error}")
            return
        self.tree.item(item, text=new)
        self._update_buttons()

    def delete_folder(self):
        item = self._selected()
        if not item:
            return
        parent = self.tree.parent(item)
        self.tree.delete(item)
        if parent:
            self.tree.selection_set(parent)
        self._update_buttons()

    def create_folders(self):
        if not self._apply_typed_path():
            self._write_log("Can't create yet: the 'Create in' path isn't an existing "
                            "folder. Fix the path or click Browse…", clear=True)
            return
        base = self._target_dir()
        items = list(self._all_items())
        self._write_log(f"Creating in {base}", clear=True)
        if not items:
            self._write_log("Nothing to create. Add a folder first.")
            return
        if not base.is_dir():
            self._write_log("That location no longer exists. Choose another folder.")
            return

        created = existed = failed = 0
        for item in items:
            rel = self._path_of(item)
            target = base / rel
            try:
                if target.is_dir():
                    existed += 1
                    self._write_log(f"  exists   {rel}")
                else:
                    os.makedirs(target)
                    created += 1
                    self._write_log(f"  created  {rel}")
            except OSError as exc:
                failed += 1
                self._write_log(f"  FAILED   {rel}: {exc.strerror or exc}")

        self._write_log(
            f"Done: {created} created, {existed} already existed, {failed} failed."
        )


if __name__ == "__main__":
    ctk.set_appearance_mode("System")
    ctk.set_default_color_theme("blue")
    ScaffoldApp().mainloop()

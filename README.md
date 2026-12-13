# Scaffold

Plan a tree of folders in a simple window, then create the whole structure with one click.

<!-- Add a screenshot here: drag an image into this editor on GitHub and it adds the link for you -->
<img width="500" alt="scaffold" src="https://github.com/user-attachments/assets/255afb1e-1a53-47e0-a63e-5cd18d3ccded" />

## Why

Setting up the same kind of folder layout again and again, like a new project, a school term or a photo shoot, means a lot of right-click, New Folder, type a name. Scaffold lets you lay out the whole tree first, check it, and build it in one go.

## Features

- **Build a folder tree visually.** Add folders at the top level or inside any folder, then rename, delete, expand or collapse them.
- **Numbered series.** Type a pattern and Scaffold makes the whole run of folders, with a live preview before anything is added:

  | Pattern | Makes |
  | --- | --- |
  | `Week 1-12` | Week 1, Week 2, … Week 12 |
  | `Chapter 01-20` | Chapter 01 … Chapter 20 (keeps the zero padding) |
  | `Take 10 to 1` | Take 10, Take 9, … Take 1 |
  | `2024-11 to 2025-02` | 2024-11, 2024-12, 2025-01, 2025-02 |

- **Catches bad names before they cause trouble.** Characters Windows won't allow, names ending in a space or period, reserved names like `CON` or `AUX`, and duplicates at the same level.
- **Create anywhere.** Use the current folder, browse for one, or paste a path. Quotes from Explorer's *Copy as path* are cleaned up for you.
- **Clear report.** After creating, it lists which folders were created, which already existed, and any that failed.
- **Light and dark themes.**

## Getting started

Requires **Python 3.10 or newer**.

```bash
pip install customtkinter
python scaffolding.py
```

Tip: run it with `pythonw scaffolding.py` to open it without a console window. If something goes wrong, details are saved to `scaffold_errors.log` next to the script.

## Open it right from File Explorer

Scaffold builds in the folder it was started from. Pair that with File Explorer's address bar and you can launch it exactly where you need it:

1. Save this as `scaffold.bat` in a folder that's on your PATH, and set `PROJECT_ROOT` to where `scaffolding.py` lives:

   ```bat
   @echo off
   set "PROJECT_ROOT=C:\path\to\scaffold"

   if not exist "%PROJECT_ROOT%\scaffolding.py" (
     echo Could not find "%PROJECT_ROOT%\scaffolding.py"
     pause
     exit /b 1
   )

   start "" pythonw "%PROJECT_ROOT%\scaffolding.py"
   ```

2. In File Explorer, open the folder you want to fill, like a brand-new project folder.
3. Click the address bar, type `scaffold`, and press **Enter**.

Scaffold opens with **Current folder** set to that folder, so the tree you build is created right there. The batch file deliberately doesn't change folders, and `start` lets its window close straight away.

## How to use it

1. Type a folder name and press **Enter**. Use **Add to: Inside selected** to put folders inside the one you've selected.
2. Click **Series…** to add a numbered run of folders.
3. Right-click any folder for more options. **F2** renames, **Delete** removes.
4. Choose where to create the folders under **Create in**.
5. Click **Create Folders**.

Folders that already exist are left alone, so running it twice is safe.

## Built with

Python · [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) · tkinter

Build a new standalone project in a new folder named LotteryTracker_v2.
Do not reuse or repair any earlier project.

Phase 1: Android app using Kivy, built into an APK by GitHub Actions, installed on an Android phone.
Phase 2 (later): Windows laptop version using Tkinter, reusing the same logic.

Platform: Python 3.10+. SQLite. Fully offline. No third-party packages except Kivy.
Data saved locally in lottery.db.

Features the app must have:
- Add, view, edit, delete a draw: a date (YYYY-MM-DD) plus a six-digit result.
- Store results as TEXT so leading zeros survive: 004281 must stay 004281.
- Reject results that are not exactly six digits.
- If the draw date already exists, do not silently overwrite. Show Replace / Keep dialog.
- Statistics: total draws, digit counts overall (0-9), digit counts per position (1-6), five newest results.
- One button generates a random six-digit suggestion, with a clear message that it is NOT a prediction and cannot improve or guarantee winning chances.
- Export to CSV with leading zeros preserved (tab prefix so Excel keeps them).

Deliverables: main.py, buildozer.spec, .github/workflows/build.yml, README.md.
Must-prove case: 004281 stays 004281 after save, reopen, and CSV export.
Do not claim "tested" unless test output is pasted and passing.

=====================================================================
SECTION 2 — GITHUB STEPS
=====================================================================

Part 1 — Create account (skip if you have one)
1. Go to github.com
2. Sign up with email, password, username
3. Verify email code

Part 2 — Create repository
1. Log in. Click + (top right) → New repository
2. Name: LotteryTracker_v2
3. Select Public
4. Tick "Add a README file"
5. Click Create repository

Part 3 — Add each file
1. On the repo page, click Add file → Create new file
2. Type the exact filename
3. Paste the code into the big box
4. Scroll down → Commit changes → Commit changes
5. Repeat for the next file

Part 4 — Run the build
1. Click the Actions tab
2. If asked, click "I understand my workflows, go ahead and enable them"
3. Click "Build APK" on the left
4. Click Run workflow (right) → green Run workflow button
5. Wait 15–25 min for the first build. Refresh to check.
6. Green tick = success. Red X = failed (copy the log, send it to the AI).

Part 5 — Download the APK
1. On the green build page, scroll to Artifacts
2. Click LotteryTracker-v2-apk (downloads a .zip)
3. Unzip on your laptop. Inside is the .apk file.

Part 6 — Install on Android phone
1. Send the .apk to your phone (email, Google Drive, or USB)
2. Open the file on the phone
3. Android warns about unknown sources → tap Settings → allow "Install unknown apps" for the app you used to open the file
4. Go back and tap Install
5. Open the app

If the build fails: click the failed run → click the build job → copy the last ~40 red lines → send them to the AI.

=====================================================================
SECTION 3 — FILE 1 OF 3: main.py
=====================================================================
On GitHub: Add file → Create new file → filename: main.py → paste → Commit.

--- BEGIN main.py ---
import os
import csv
import random
import sqlite3
from datetime import date

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lottery.db")

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS draws (
            draw_date TEXT PRIMARY KEY,
            result TEXT NOT NULL
        )
    """)
    conn.commit()
    return conn

def is_valid(result):
    return isinstance(result, str) and len(result) == 6 and result.isdigit()

def export_csv(conn, path):
    rows = conn.execute(
        "SELECT draw_date, result FROM draws ORDER BY draw_date DESC"
    ).fetchall()
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["draw_date", "result"])
        for d, r in rows:
            w.writerow([d, "\t" + r])

class LotteryApp(App):
    def build(self):
        self.conn = connect()
        root = BoxLayout(orientation="vertical", padding=8, spacing=6)

        self.date_in = TextInput(text=date.today().isoformat(), multiline=False, size_hint_y=None, height=44)
        self.result_in = TextInput(hint_text="6 digits (e.g. 004281)", multiline=False, size_hint_y=None, height=44)

        root.add_widget(Label(text="Draw date (YYYY-MM-DD)", size_hint_y=None, height=24))
        root.add_widget(self.date_in)
        root.add_widget(Label(text="Result (6 digits)", size_hint_y=None, height=24))
        root.add_widget(self.result_in)

        row = BoxLayout(size_hint_y=None, height=48, spacing=4)
        for label, cb in (
            ("Add", self.on_add), ("Edit", self.on_edit),
            ("Delete", self.on_delete), ("Suggest", self.on_suggest),
        ):
            b = Button(text=label)
            b.bind(on_release=cb)
            row.add_widget(b)
        root.add_widget(row)

        self.stats_label = Label(text="", size_hint_y=None, height=180, halign="left", valign="top")
        self.stats_label.bind(size=lambda *a: setattr(self.stats_label, "text_size", self.stats_label.size))
        root.add_widget(self.stats_label)

        self.list_layout = GridLayout(cols=2, size_hint_y=None, spacing=2)
        self.list_layout.bind(minimum_height=self.list_layout.setter("height"))
        sv = ScrollView()
        sv.add_widget(self.list_layout)
        root.add_widget(sv)

        export_btn = Button(text="Export CSV", size_hint_y=None, height=44)
        export_btn.bind(on_release=self.on_export)
        root.add_widget(export_btn)

        self.refresh()
        return root

    def popup(self, title, msg):
        p = Popup(title=title, content=Label(text=msg), size_hint=(0.85, 0.4))
        p.open()
        return p

    def read_form(self):
        d = self.date_in.text.strip()
        r = self.result_in.text.strip()
        try:
            date.fromisoformat(d)
        except ValueError:
            self.popup("Invalid date", "Use YYYY-MM-DD")
            return None
        if not is_valid(r):
            self.popup("Invalid result", "Result must be exactly 6 digits")
            return None
        return d, r

    def on_add(self, *_):
        pair = self.read_form()
        if not pair:
            return
        d, r = pair
        row = self.conn.execute("SELECT result FROM draws WHERE draw_date = ?", (d,)).fetchone()
        if row:
            self.confirm_replace(d, r, row[0])
        else:
            self.conn.execute("INSERT INTO draws (draw_date, result) VALUES (?, ?)", (d, r))
            self.conn.commit()
            self.refresh()

    def confirm_replace(self, d, new_r, old_r):
        box = BoxLayout(orientation="vertical", spacing=4)
        box.add_widget(Label(text="Date " + d + " already exists.\nSaved: " + old_r + "\nNew: " + new_r))
        row = BoxLayout(size_hint_y=None, height=44, spacing=4)
        popup = Popup(title="Duplicate date", content=box, size_hint=(0.9, 0.45))

        def replace(_):
            self.conn.execute("UPDATE draws SET result = ? WHERE draw_date = ?", (new_r, d))
            self.conn.commit()
            popup.dismiss()
            self.refresh()

        def keep(_):
            popup.dismiss()

        row.add_widget(Button(text="Replace", on_release=replace))
        row.add_widget(Button(text="Keep existing", on_release=keep))
        box.add_widget(row)
        popup.open()

    def on_edit(self, *_):
        pair = self.read_form()
        if not pair:
            return
        d, r = pair
        cur = self.conn.execute("UPDATE draws SET result = ? WHERE draw_date = ?", (r, d))
        self.conn.commit()
        if cur.rowcount == 0:
            self.popup("Not found", "No draw saved for " + d)
        else:
            self.refresh()

    def on_delete(self, *_):
        d = self.date_in.text.strip()
        cur = self.conn.execute("DELETE FROM draws WHERE draw_date = ?", (d,))
        self.conn.commit()
        if cur.rowcount == 0:
            self.popup("Not found", "No draw saved for " + d)
        else:
            self.refresh()

    def on_suggest(self, *_):
        s = "".join(str(random.randint(0, 9)) for _ in range(6))
        self.popup("Speculative suggestion",
                   s + "\n\nThis is a random 6-digit number.\nIt is NOT a prediction and cannot improve\nor guarantee your chances of winning.")

    def on_export(self, *_):
        path = os.path.join(os.path.dirname(DB_PATH), "lottery_export.csv")
        export_csv(self.conn, path)
        self.popup("Exported", "Saved to:\n" + path + "\n\nLeading zeros are kept\nin the file.")

    def refresh(self):
        rows = self.conn.execute("SELECT draw_date, result FROM draws ORDER BY draw_date DESC").fetchall()
        results = [r for _, r in rows]

        overall = {str(i): 0 for i in range(10)}
        by_pos = [{str(i): 0 for i in range(10)} for _ in range(6)]
        for r in results:
            if is_valid(r):
                for i, ch in enumerate(r):
                    overall[ch] += 1
                    by_pos[i][ch] += 1

        lines = ["Total draws: " + str(len(results)), "", "Overall digit counts:"]
        lines.append("  " + "  ".join(d + ":" + str(overall[d]) for d in "0123456789"))
        lines.append("")
        for i in range(6):
            lines.append("Pos " + str(i+1) + ": " + " ".join(d + ":" + str(by_pos[i][d]) for d in "0123456789"))
        lines.append("")
        lines.append("Five newest:")
        for d, r in rows[:5]:
            lines.append("  " + d + "  " + r)
        self.stats_label.text = "\n".join(lines)

        self.list_layout.clear_widgets()
        for d, r in rows:
            self.list_layout.add_widget(Label(text=d, size_hint_y=None, height=28))
            self.list_layout.add_widget(Label(text=r, size_hint_y=None, height=28))

if __name__ == "__main__":
    LotteryApp().run()
--- END main.py ---

=====================================================================
SECTION 4 — FILE 2 OF 3: buildozer.spec
=====================================================================
On GitHub: Add file → Create new file → filename: buildozer.spec → paste → Commit.

--- BEGIN buildozer.spec ---
[app]
title = LotteryTracker_v2
package.name = lotterytracker
package.domain = org.example
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
version = 0.1
requirements = python3,kivy
orientation = portrait
fullscreen = 0
android.permissions = WRITE_EXTERNAL_STORAGE
android.api = 30
android.minapi = 21
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True
android.accept_sdk_license = True
p4a.branch = master
--- END buildozer.spec ---

=====================================================================
SECTION 5 — FILE 3 OF 3: .github/workflows/build.yml
=====================================================================
On GitHub: Add file → Create new file.
In the filename box type EXACTLY (with the slashes):
.github/workflows/build.yml
GitHub will create the folders automatically.
Paste the code below, then Commit.

--- BEGIN build.yml ---
name: Build APK

on:
  workflow_dispatch:
  push:
    branches: [ main ]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install system dependencies
        run: |
          sudo apt-get update
          sudo apt-get install -y git zip unzip openjdk-17-jdk python3-pip autoconf libtool pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev

      - name: Install Buildozer
        run: |
          python -m pip install --upgrade pip
          pip install buildozer cython virtualenv

      - name: Build APK
        run: |
          yes | buildozer -v android debug

      - name: Upload APK
        uses: actions/upload-artifact@v4
        with:
          name: LotteryTracker-v2-apk
          path: bin/*.apk
--- END build.yml ---



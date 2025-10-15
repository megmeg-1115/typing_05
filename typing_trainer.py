# typing_trainer.py
# 英語タイピング（コンパクト・水色UI）
# - タイピングを始めたらスタート
# - 20秒 x 全10問（1プレイ内で重複なし）
# - 全文一致なら Enter で即次へ（20秒でも自動で次へ）
# - 入力反映を <KeyRelease> で即ハイライト（遅延ゼロ）
# - 入力欄を濃い水色枠で強調
# - ウィンドウ小さめ、問題欄は4行

import tkinter as tk
from tkinter import ttk, messagebox
import random, time

# ===== レベル別お題（各10文） =====
SENTENCES_EASY = [
    "Practice makes progress, not perfection.",
    "Small steps lead to big changes.",
    "Breathe slowly and keep your rhythm.",
    "Focus on one thing at a time.",
    "Type with calm hands and clear mind.",
    "Tiny wins add up to success.",
    "Keep going. You are doing fine.",
    "Make it simple and start now.",
    "Good posture helps you type better.",
    "Stay relaxed and trust the process.",
]
SENTENCES_MED = [
    "Consistency is more powerful than intensity over time.",
    "Deliberate practice builds reliable muscle memory.",
    "A relaxed posture improves both speed and accuracy.",
    "Sustainable habits grow from realistic daily goals.",
    "Clarity comes from writing, testing, and refining.",
    "Progress follows patience, even on quiet days.",
    "Steady rhythm reduces unnecessary errors and stress.",
    "Short feedback loops accelerate meaningful learning.",
    "Focus deeply, then rest briefly for balance.",
    "Track your pace to improve with intention.",
]
SENTENCES_HARD = [
    "Precision emerges from mindful repetition and careful review.",
    "Incremental improvement compounds into meaningful mastery.",
    "Intentional focus minimizes cognitive switching costs.",
    "Systematic feedback loops accelerate skill acquisition.",
    "Resilience grows when setbacks are framed as data.",
    "Meticulous attention transforms practice into performance.",
    "Calibrated difficulty sustains motivation without burnout.",
    "Cumulative progress arises from disciplined constraints.",
    "Consistent iteration clarifies goals and strengthens methods.",
    "Deliberate experimentation reveals the next best step.",
]

def compute_stats(target, typed):
    correct = sum(1 for i, c in enumerate(typed) if i < len(target) and c == target[i])
    mistakes = max(0, len(typed) - correct)
    return correct, mistakes

def colored_compare(widget, target, typed):
    for tag in ("correct", "wrong", "pending"):
        try: widget.tag_delete(tag)
        except tk.TclError: pass
    widget.tag_config("correct", foreground="#15803d")
    widget.tag_config("wrong", foreground="#dc2626")
    widget.tag_config("pending", foreground="#64748b")
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    for i, ch in enumerate(target):
        if i < len(typed):
            widget.insert("end", ch, "correct" if typed[i] == ch else "wrong")
        else:
            widget.insert("end", ch, "pending")
    widget.configure(state="disabled")

class TypingTrainer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("英語タイピング")
        self.geometry("760x560")          # 小さめ
        self.configure(bg="#e6f5ff")      # 全体水色
        self.resizable(True, True)

        # 状態
        self.duration = 20
        self.num_questions = 10
        self.level = tk.StringVar(value="Easy")     # Easy / Medium / Hard
        self.q_index = 0
        self.started = False
        self.start_time = 0
        self.timer_job = None

        self.target_text = ""
        self.question_bank = []

        self.total_correct = 0
        self.total_typed = 0
        self.total_mistakes = 0

        # 色
        card_bg, text_bg, input_bg, border_color = "#f2f9ff", "#f7fbff", "#e0f0ff", "#7cb8ff"

        # スタイル
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Card.TFrame", background=card_bg)
        style.configure("Big.TLabel", background=card_bg, font=("Segoe UI", 18, "bold"))
        style.configure("Small.TLabel", background=card_bg, font=("Segoe UI", 10))
        style.configure("Stat.TLabel", background=card_bg, font=("Segoe UI", 11, "bold"))

        wrap = ttk.Frame(self, style="Card.TFrame")
        wrap.place(relx=0.5, rely=0.5, anchor="center", width=700, height=500)

        ttk.Label(wrap, text="英語タイピング（20秒 x 10問）", style="Big.TLabel").pack(pady=(15,5))
        ttk.Label(
            wrap,
            text="タイピングを始めたらスタート／全文一致なら Enter で次へ（20秒でも自動）",
            style="Small.TLabel"
        ).pack()

        # 問題表示（4行）
        self.target_view = tk.Text(wrap, height=4, wrap="word", bg=text_bg, fg="#0f172a",
                                   relief="flat", font=("Consolas", 16))
        self.target_view.pack(fill="x", padx=30, pady=10)
        self.target_view.configure(state="disabled")

        # 入力欄（濃い水色の枠で強調）
        frame = tk.Frame(wrap, bg=border_color, bd=3)
        frame.pack(fill="x", padx=30, pady=5)
        self.input_box = tk.Text(frame, height=4, wrap="word", bg=input_bg, fg="#0f172a",
                                 relief="flat", font=("Consolas", 15), insertbackground="#2563eb")
        self.input_box.pack(fill="x", padx=4, pady=4)
        self.input_box.bind("<KeyPress>", self.on_keypress_start)     # 開始
        self.input_box.bind("<KeyRelease>", self.on_keyrelease_update) # 即時ハイライト
        self.input_box.bind("<Return>", self.on_return)               # Enterで次へ（一致時）

        # 統計
        stat = ttk.Frame(wrap, style="Card.TFrame")
        stat.pack(pady=10)
        self.q_var, self.time_var = tk.StringVar(), tk.StringVar()
        self.wpm_var, self.acc_var = tk.StringVar(), tk.StringVar()
        self.correct_var, self.miss_var = tk.StringVar(), tk.StringVar()
        for v in [self.q_var, self.time_var, self.wpm_var, self.acc_var, self.correct_var, self.miss_var]:
            ttk.Label(stat, textvariable=v, style="Stat.TLabel").pack(side="left", padx=8)

        # レベル選択＆リセット
        ctrl = ttk.Frame(wrap, style="Card.TFrame")
        ctrl.pack(pady=(0,6))
        ttk.Label(ctrl, text="Level:", style="Small.TLabel").pack(side="left", padx=(0,6))
        level_cmb = ttk.Combobox(ctrl, state="readonly",
                                 values=["Easy", "Medium", "Hard"], width=10, textvariable=self.level)
        level_cmb.pack(side="left")
        level_cmb.bind("<<ComboboxSelected>>", lambda e: self.next_task(True))
        ttk.Button(ctrl, text="リセット", command=lambda: self.next_task(True)).pack(side="left", padx=8)

        self.next_task(True)

    # ---------- ロジック ----------
    def get_pool(self):
        if self.level.get() == "Easy":   return SENTENCES_EASY[:]
        if self.level.get() == "Medium": return SENTENCES_MED[:]
        return SENTENCES_HARD[:]

    def build_question_bank(self):
        pool = self.get_pool()
        random.shuffle(pool)
        self.question_bank = pool[:self.num_questions]

    def next_task(self, reset_progress=True):
        if reset_progress:
            self.q_index = 0
            self.total_correct = self.total_typed = self.total_mistakes = 0
            self.build_question_bank()
        self.target_text = self.question_bank[self.q_index]
        colored_compare(self.target_view, self.target_text, "")
        self.input_box.config(state="normal")
        self.input_box.delete("1.0", "end")
        self.started, self.start_time = False, 0
        self.update_stats(self.duration, 0, 100, 0, 0)
        self.q_var.set(f"Q: {self.q_index+1}/{self.num_questions}")

    def on_keypress_start(self, _):
        if not self.started:
            self.started = True
            self.start_time = time.time()
            self.tick()

    def on_keyrelease_update(self, _):
        typed = self.input_box.get("1.0", "end-1c")
        colored_compare(self.target_view, self.target_text, typed)
        c, m = compute_stats(self.target_text, typed)
        elapsed = max(time.time() - self.start_time, 0.001) if self.started else 0.001
        wpm = int((c / 5) / (elapsed / 60))
        acc = int((c / max(1, len(typed))) * 100)
        self.update_stats(self.remaining_time(), wpm, acc, c, m)

    def on_return(self, _):
        if self.input_box.get("1.0", "end-1c") == self.target_text:
            self.finish_question()
        return "break"   # 改行を入れない

    def remaining_time(self):
        return max(0, self.duration - int(time.time() - self.start_time)) if self.started else self.duration

    def tick(self):
        r = self.remaining_time()
        self.time_var.set(f"残り: {r}s")
        if r <= 0:
            self.finish_question()
            return
        self.timer_job = self.after(1000, self.tick)

    def finish_question(self):
        typed = self.input_box.get("1.0", "end-1c")
        c, m = compute_stats(self.target_text, typed)
        self.total_correct += c
        self.total_mistakes += m
        self.total_typed += len(typed)

        self.q_index += 1
        if self.q_index >= self.num_questions:
            self.end_game(); return

        # 次の問題
        self.target_text = self.question_bank[self.q_index]
        colored_compare(self.target_view, self.target_text, "")
        self.input_box.delete("1.0", "end")
        self.started, self.start_time = True, time.time()
        self.q_var.set(f"Q: {self.q_index+1}/{self.num_questions}")
        self.update_stats(self.duration, 0, 100, 0, 0)
        if self.timer_job: self.after_cancel(self.timer_job)
        self.timer_job = self.after(1000, self.tick)

    def end_game(self):
        minutes_total = (self.num_questions * self.duration) / 60
        total_wpm = int((self.total_correct / 5) / max(minutes_total, 1e-6))
        acc = int((self.total_correct / max(1, self.total_typed)) * 100)
        self.input_box.config(state="disabled")
        if self.timer_job: self.after_cancel(self.timer_job)
        messagebox.showinfo("結果",
            f"WPM: {total_wpm}\n正確率: {acc}%\n正解: {self.total_correct}\nミス: {self.total_mistakes}\n\n"
            f"もう一度プレイするには「リセット」を押してください。")

    def update_stats(self, remain, wpm, acc, c, m):
        self.time_var.set(f"残り: {remain}s")
        self.wpm_var.set(f"WPM: {wpm}")
        self.acc_var.set(f"正確率: {acc}%")
        self.correct_var.set(f"正解: {c}")
        self.miss_var.set(f"ミス: {m}")

if __name__ == "__main__":
    app = TypingTrainer()
    app.mainloop()

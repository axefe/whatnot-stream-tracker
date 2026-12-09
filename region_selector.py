"""Fensterlose Regionsauswahl: Nutzer zieht ein Rechteck um den Auktionsbereich."""
import tkinter as tk
from tkinter import messagebox


def select_region():
    root = tk.Tk()
    root.title("Auktionsbereich auswählen")
    root.attributes("-fullscreen", True)
    root.attributes("-alpha", 0.25)
    root.attributes("-topmost", True)
    root.configure(cursor="crosshair", bg="black")

    canvas = tk.Canvas(root, bg="black", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    canvas.create_text(
        root.winfo_screenwidth() // 2,
        60,
        text="Ziehe mit der Maus ein Rechteck um den Auktionsbereich.\nESC = abbrechen",
        fill="white",
        font=("Segoe UI", 20, "bold"),
    )

    state = {"x": 0, "y": 0, "rect": None}
    result = {"region": None}

    def press(e):
        state["x"], state["y"] = e.x, e.y

    def drag(e):
        if state["rect"] is not None:
            canvas.delete(state["rect"])
        state["rect"] = canvas.create_rectangle(
            state["x"], state["y"], e.x, e.y, outline="#ff2d55", width=3
        )

    def release(e):
        x1, y1 = state["x"], state["y"]
        x2, y2 = e.x, e.y
        x, y = min(x1, x2), min(y1, y2)
        w, h = abs(x2 - x1), abs(y2 - y1)
        if w < 10 or h < 10:
            messagebox.showwarning("Zu klein", "Bereich zu klein – bitte größer ziehen.")
            return
        result["region"] = (x, y, w, h)
        root.destroy()

    def cancel(_e):
        root.destroy()

    canvas.bind("<ButtonPress-1>", press)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", release)
    root.bind("<Escape>", cancel)

    root.mainloop()
    return result["region"]


if __name__ == "__main__":
    print(select_region())

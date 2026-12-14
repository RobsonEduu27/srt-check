"""Desktop viewer for SRT Check. Scans are always read-only."""

import locale
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import srt_check as s


def scan(paths: list[Path]) -> list[s.Report]:
    files, errors = s.discover(paths, recursive=True)
    return errors + [s.check_file(path) for path in files]


PT = {
    "number": "Use um número de legenda positivo.",
    "duplicate": "Número de legenda repetido.",
    "incomplete": "Faltam os horários e o texto da legenda.",
    "text": "Falta o texto da legenda.",
    "separator": "Horário dentro do texto. Confira a linha em branco entre os blocos.",
    "timing": "Use HH:MM:SS,mmm --> HH:MM:SS,mmm.",
    "reversed": "O fim vem antes do início.",
    "zero": "A legenda tem duração zero.",
    "order": "A legenda começa antes da anterior.",
    "empty": "Arquivo sem legendas.",
    "overlap": "Sobreposição de legendas. Confira se é intencional.",
    "encoding": "Use UTF-8 ou UTF-16 com BOM.",
    "read": "Não foi possível ler o arquivo.",
    "directory": "Pasta inacessível ou sem arquivos .srt.",
    "backup": "Já existe um backup. Guarde-o antes de tentar novamente.",
    "repair": "Não foi possível concluir o reparo.",
}


class Viewer:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.pt = (locale.getlocale()[0] or "").lower().startswith(("pt", "portuguese"))
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.results: list[s.Report] = []
        self.busy = False
        root.title(f"SRT Check  ·  {s.__version__}")
        root.geometry("955x570")
        root.minsize(740, 430)
        root.configure(background="#f3f6fa")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            "Treeview", rowheight=31, background="white", fieldbackground="white", borderwidth=0
        )
        style.configure("Treeview.Heading", padding=7, background="#e2e9f1", foreground="#23364e")
        style.map(
            "Treeview", background=[("selected", "#164b5a")], foreground=[("selected", "white")]
        )
        style.configure("TButton", padding=(14, 8))
        style.configure("Primary.TButton", background="#0b695e", foreground="white")
        style.map("Primary.TButton", background=[("active", "#125249"), ("disabled", "#82948f")])
        top = tk.Frame(root, bg="#122539", padx=22, pady=17)
        top.pack(fill="x")
        tk.Label(
            top, text="SRT Check", font=("Segoe UI", 19, "bold"), bg="#122539", fg="white"
        ).pack(side="left")
        self.language = ttk.Button(top, command=self.switch)
        self.language.pack(side="right")
        self.subtitle = tk.Label(top, bg="#122539", fg="#a1e8d6", padx=20)
        self.subtitle.pack(side="left")
        actions = tk.Frame(root, bg="#f3f6fa")
        actions.pack(fill="x", padx=22, pady=(18, 8))
        self.files = ttk.Button(actions, command=self.open_files, style="Primary.TButton")
        self.files.pack(side="left")
        self.folder = ttk.Button(actions, command=self.open_folder)
        self.folder.pack(side="left", padx=10)
        self.fix = ttk.Button(actions, command=self.repair, state="disabled")
        self.fix.pack(side="right")
        self.stats = tk.Label(
            root, bg="#f3f6fa", fg="#20365b", font=("Segoe UI", 11, "bold"), anchor="w"
        )
        self.stats.pack(fill="x", padx=22, pady=(2, 10))
        frame = tk.Frame(root)
        frame.pack(expand=True, fill="both", padx=22)
        self.table = ttk.Treeview(
            frame,
            columns=("status", "file", "line", "detail"),
            show="headings",
            selectmode="browse",
        )
        for col, width in zip(self.table["columns"], (94, 240, 60, 430)):
            self.table.column(col, width=width, minwidth=55, stretch=col in ("file", "detail"))
        bar = ttk.Scrollbar(frame, command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.table.tag_configure("error", foreground="#a7362c")
        self.table.tag_configure("warning", foreground="#805715")
        self.table.tag_configure("ok", foreground="#116051")
        self.table.bind("<<TreeviewSelect>>", self.selected)
        self.note = tk.Label(
            root, anchor="w", justify="left", wraplength=690, fg="#36495e", bg="#f3f6fa"
        )
        self.note.pack(fill="x", padx=22, pady=14)
        self.refresh()

    def t(self, en, pt):
        return pt if self.pt else en

    def switch(self):
        self.pt = not self.pt
        self.refresh()

    def open_files(self):
        names = filedialog.askopenfilenames(filetypes=[("SubRip", "*.srt")])
        if names:
            self.start([Path(p) for p in names])

    def open_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.start([Path(folder)])

    def start(self, paths):
        self.busy = True
        self.refresh()
        future = self.worker.submit(scan, paths)

        def poll():
            if not future.done():
                self.root.after(80, poll)
                return
            self.busy = False
            try:
                self.results = future.result()
            except Exception as exc:
                messagebox.showerror("SRT Check", str(exc))
            self.refresh()

        poll()

    def current(self):
        sel = self.table.selection()
        return int(sel[0].split("-")[0]) if sel else None

    def selected(self, event=None):
        index = self.current()
        self.fix.configure(state="disabled")
        if index is None:
            self.note.configure(
                text=self.t(
                    "Select a row to see its file path. Folders include subfolders.",
                    "Selecione uma linha para ver o caminho do arquivo. A busca inclui subpastas.",
                )
            )
            return
        r = self.results[index]
        self.note.configure(text=r.path)
        if not self.busy and r.issues and all(i.code == "zero" for i in r.issues):
            self.fix.configure(state="normal")

    def repair(self):
        index = self.current()
        if index is None or self.busy:
            return
        path = Path(self.results[index].path)
        prompt = self.t(
            "Try to repair all zero-duration cues in this file? A .bak copy is required. Review the timing afterwards.",
            "Tentar corrigir todas as durações zero deste arquivo? Será criada uma cópia .bak. Revise os tempos depois.",
        )
        if not messagebox.askyesno("SRT Check", f"{prompt}\n\n{path}", default="no"):
            return
        result = s.check_file(path, fix_zero=True)
        self.results[index] = result
        self.refresh()
        if result.repaired:
            messagebox.showinfo(
                "SRT Check",
                self.t("Repaired lines", "Linhas corrigidas")
                + f" {result.repaired}\nBackup: {result.backup}",
            )
        else:
            messagebox.showwarning(
                "SRT Check",
                self.t(
                    "No edits made. Check available space before the next cue and backup status.",
                    "Nada foi alterado. Confira o intervalo até a próxima legenda e o backup.",
                ),
            )

    def refresh(self):
        self.language.configure(text=self.t("PT-BR", "English"))
        self.subtitle.configure(
            text=self.t("Offline subtitle checks", "Verificação local de legendas")
        )
        self.files.configure(text=self.t("Open files", "Abrir arquivos"))
        self.folder.configure(text=self.t("Scan folder", "Verificar pasta"))
        self.fix.configure(text=self.t("Repair selected file…", "Corrigir arquivo selecionado…"))
        for btn in (self.files, self.folder):
            btn.configure(state="disabled" if self.busy else "normal")
        for col, label in zip(
            self.table["columns"],
            self.t(
                ("Status", "File", "Line", "Details"), ("Status", "Arquivo", "Linha", "Detalhes")
            ),
        ):
            self.table.heading(col, text=label, anchor="w")
        self.table.delete(*self.table.get_children())
        self.selected()
        if self.busy:
            self.stats.configure(text=self.t("Checking subtitles…", "Verificando legendas…"))
            return
        if not self.results:
            self.stats.configure(
                text=self.t(
                    "Choose .srt files or a folder to begin.",
                    "Escolha arquivos .srt ou uma pasta para começar.",
                )
            )
            return
        stats = s.summary(self.results)
        labels = self.t(
            ("inputs", "cues", "errors", "warnings"), ("entradas", "legendas", "erros", "avisos")
        )
        self.stats.configure(
            text="    ·    ".join(
                f"{stats[k]} {label}"
                for k, label in zip(("inputs", "cues", "errors", "warnings"), labels)
            )
        )
        for i, r in enumerate(self.results):
            name = Path(r.path).name
            if not r.issues:
                self.table.insert(
                    "",
                    "end",
                    iid=f"{i}-ok",
                    values=("OK", name, "—", str(r.cues) + self.t(" cues", " legendas")),
                    tags=("ok",),
                )
            for j, issue in enumerate(r.issues):
                label = (
                    self.t("Error", "Erro")
                    if issue.level == "error"
                    else self.t("Warning", "Aviso")
                )
                detail = PT.get(issue.code, issue.message) if self.pt else issue.message
                self.table.insert(
                    "",
                    "end",
                    iid=f"{i}-{j}",
                    values=(label, name, issue.line, detail),
                    tags=(issue.level,),
                )


def main():
    root = tk.Tk()
    Viewer(root)
    root.mainloop()


if __name__ == "__main__":
    main()

import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import ttk

import pandas as pd
from dotenv import load_dotenv

from src.pipeline import run_pipeline


load_dotenv()


SUPPORTED_FILES = [
    ("Arquivos de dados", "*.csv *.xlsx *.xlsm *.xlsb *.xls"),
    ("CSV", "*.csv"),
    ("Excel", "*.xlsx *.xlsm *.xlsb *.xls"),
    ("Todos", "*.*"),
]


class ChurnInsightsApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Churn Insights (Local)")
        self.geometry("820x420")
        self.resizable(False, False)

        self.input_path: str | None = None
        self.output_dir: str | None = None
        self.columns: list[str] = []

        self.auto_detect_var = tk.BooleanVar(value=True)
        self.target_col_var = tk.StringVar()

        self.path_var = tk.StringVar(value="Nenhum arquivo selecionado.")
        self.out_var = tk.StringVar(value="Pasta de saída: mesma pasta do arquivo")
        self.status_var = tk.StringVar(value="Status: pronto.")

        self._build_ui()

    def _build_ui(self):
        tk.Label(self, text="Churn Insights (Local)", font=("Segoe UI", 16, "bold")).pack(pady=10)

        tk.Label(self, textvariable=self.path_var, wraplength=780).pack(pady=4)

        btns = tk.Frame(self)
        btns.pack(pady=6)

        tk.Button(btns, text="Selecionar arquivo", width=18, command=self.select_file).grid(row=0, column=0, padx=6)
        tk.Button(btns, text="Pasta de saída (opcional)", width=22, command=self.select_output).grid(row=0, column=1, padx=6)
        tk.Button(btns, text="Gerar Relatório", width=18, command=self.run).grid(row=0, column=2, padx=6)

        tk.Label(self, textvariable=self.out_var, wraplength=780).pack(pady=4)

        box = ttk.LabelFrame(self, text="Configuração do churn")
        box.pack(padx=16, pady=12, fill="x")

        ttk.Checkbutton(
            box,
            text="Detectar coluna automaticamente",
            variable=self.auto_detect_var,
            command=self._sync,
        ).grid(row=0, column=0, sticky="w", padx=8, pady=6)

        ttk.Label(box, text="Coluna de churn:").grid(row=1, column=0, sticky="w", padx=8)
        self.combo = ttk.Combobox(box, textvariable=self.target_col_var, state="disabled", width=55)
        self.combo.grid(row=1, column=1, padx=8, pady=6)

        tip = tk.Label(
            self,
            text="Dica: deixe a detecção automática ligada. Se quiser, escolha manualmente a coluna alvo.",
            fg="#7a7a7a",
        )
        tip.pack(pady=2)

        tk.Label(self, textvariable=self.status_var).pack(fill="x", padx=16, pady=10)

    def _sync(self):
        self.combo.configure(
            state="disabled" if self.auto_detect_var.get() else "readonly"
        )

    def select_file(self):
        path = filedialog.askopenfilename(filetypes=SUPPORTED_FILES)
        if not path:
            return

        self.input_path = path
        self.path_var.set(path)

        try:
            cols = self._read_columns(path)
            self.columns = cols
            self.combo.configure(values=cols)
            self.target_col_var.set(cols[0] if cols else "")
        except Exception as e:
            messagebox.showerror("Erro", str(e))

        self._sync()

    def _read_columns(self, path: str) -> list[str]:
        ext = os.path.splitext(path)[1].lower().strip()

        if ext == ".csv":
            try:
                return pd.read_csv(path, nrows=0).columns.tolist()
            except UnicodeDecodeError:
                return pd.read_csv(path, nrows=0, encoding="latin-1").columns.tolist()

        if ext in {".xlsx", ".xlsm"}:
            return pd.read_excel(path, nrows=0, engine="openpyxl").columns.tolist()

        if ext == ".xlsb":
            return pd.read_excel(path, nrows=0, engine="pyxlsb").columns.tolist()

        if ext == ".xls":
            # tenta ler; se falhar, pede pra salvar como xlsx
            try:
                return pd.read_excel(path, nrows=0).columns.tolist()
            except Exception as e:
                raise RuntimeError(f"Falha ao ler .xls. Sugestão: salve como .xlsx. Detalhes: {e}")

        raise ValueError("Formato não suportado. Use CSV ou Excel.")

    def select_output(self):
        path = filedialog.askdirectory()
        if path:
            self.output_dir = path
            self.out_var.set(f"Pasta de saída: {path}")

    def run(self):
        if not self.input_path:
            messagebox.showwarning("Atenção", "Selecione um arquivo (CSV ou Excel).")
            return

        out_dir = self.output_dir or os.path.dirname(self.input_path)
        target = None if self.auto_detect_var.get() else self.target_col_var.get()

        self.status_var.set("Status: processando…")

        def job():
            try:
                result = run_pipeline(
                    input_path=self.input_path,
                    output_dir=out_dir,
                    target_column=target,
                    positive_values={"yes", "true", "1", "sim", "cancelled", "canceled"},
                    max_category_cardinality=20,
                )
                self.status_var.set("Status: concluído ✅")
                messagebox.showinfo("Pronto", f"Relatório gerado:\n{result.output_file}")
            except Exception as e:
                self.status_var.set("Status: erro ❌")
                messagebox.showerror("Erro", str(e))

        threading.Thread(target=job, daemon=True).start()


if __name__ == "__main__":
    app = ChurnInsightsApp()
    app.mainloop()

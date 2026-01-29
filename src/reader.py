import os
import pandas as pd


SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xlsm", ".xlsb", ".xls"}


def read_file_safely(path: str) -> pd.DataFrame:
    if not path or not os.path.isfile(path):
        raise FileNotFoundError("Arquivo não encontrado.")

    ext = os.path.splitext(path)[1].lower().strip()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Formato não suportado: {ext}. Use CSV ou Excel (.xlsx, .xlsm, .xlsb)."
        )

    try:
        if ext == ".csv":
            # tenta utf-8, se falhar tenta latin-1
            try:
                return pd.read_csv(path)
            except UnicodeDecodeError:
                return pd.read_csv(path, encoding="latin-1")

        # Excel
        if ext in {".xlsx", ".xlsm"}:
            return pd.read_excel(path, engine="openpyxl")

        if ext == ".xlsb":
            # requer pyxlsb
            return pd.read_excel(path, engine="pyxlsb")

        if ext == ".xls":
            # tentativa: algumas instalações suportam via engine padrão; se falhar, instruímos
            return pd.read_excel(path)

        raise ValueError(f"Formato não suportado: {ext}")

    except Exception as e:
        raise RuntimeError(f"Falha ao ler o arquivo ({ext}). Detalhes: {e}")

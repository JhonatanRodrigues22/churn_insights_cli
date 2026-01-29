import pandas as pd
import numpy as np


def _normalize_str(s: pd.Series) -> pd.Series:
    return s.astype("string").fillna("").str.strip()


def basic_cleaning(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpeza básica:
    - remove colunas totalmente vazias
    - trim em colunas string
    - tenta converter colunas numéricas onde fizer sentido
    """
    df = df.copy()

    # drop colunas 100% vazias
    df = df.dropna(axis=1, how="all")

    # padroniza nomes de colunas
    df.columns = [c.strip() for c in df.columns]

    # strings: trim
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = _normalize_str(df[col])

    # tenta converter numéricos onde tiver cara de número
    for col in df.columns:
        if df[col].dtype.name in ("string", "object"):
            # tenta converter; se converter pouco, ignora
            as_num = pd.to_numeric(df[col].replace("", np.nan), errors="coerce")
            if as_num.notna().mean() >= 0.80:  # 80% convertível
                df[col] = as_num

    return df

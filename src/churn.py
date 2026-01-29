import pandas as pd


CANDIDATE_TARGET_NAMES = [
    "churn",
    "cancel",
    "canceled",
    "cancelled",
    "is_churn",
    "churned",
    "status",
    "customer_status",
]


def detect_target_column(df: pd.DataFrame) -> str | None:
    cols = {c.lower(): c for c in df.columns}
    for cand in CANDIDATE_TARGET_NAMES:
        if cand in cols:
            return cols[cand]

    # heurística: contém palavras
    for c in df.columns:
        lc = c.lower()
        if "churn" in lc or "cancel" in lc:
            return c
    return None


def build_churn_flag(df: pd.DataFrame, target_column: str, positive_values: set[str]) -> pd.DataFrame:
    """
    Cria coluna __churn__ booleana baseada em:
    - valores textuais (yes/no etc.)
    - valores numéricos (1/0)
    """
    df = df.copy()

    s = df[target_column]

    # numérico
    if str(s.dtype).startswith(("int", "float")):
        df["__churn__"] = s.fillna(0).astype(float).astype(int).eq(1)
        return df

    # string/categórico
    s_norm = s.astype("string").fillna("").str.strip().str.lower()

    # casos comuns de status: "cancelled", "active"
    df["__churn__"] = s_norm.isin(positive_values)

    # se ficou tudo False, tenta detectar se tem "yes"/"no" ou "true"/"false" etc.
    # (sem inventar: apenas tenta padrões óbvios)
    if df["__churn__"].mean() == 0 and s_norm.nunique() <= 10:
        # se existir "yes" ou "true" ou "sim"
        common = {"yes", "true", "sim", "1", "cancelled", "canceled"}
        df["__churn__"] = s_norm.isin(common)

    return df

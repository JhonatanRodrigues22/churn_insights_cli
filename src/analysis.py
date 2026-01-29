import pandas as pd
import numpy as np


def churn_overview(df: pd.DataFrame) -> dict:
    churn_rate = float(df["__churn__"].mean()) if len(df) else 0.0
    return {
        "rows": int(len(df)),
        "churned": int(df["__churn__"].sum()),
        "not_churned": int((~df["__churn__"]).sum()),
        "churn_rate": churn_rate,
    }


def churn_by_segments(df: pd.DataFrame, max_category_cardinality: int = 20) -> dict[str, pd.DataFrame]:
    """
    Para colunas categóricas com baixa cardinalidade, calcula:
    - total
    - churned
    - churn_rate
    """
    results: dict[str, pd.DataFrame] = {}

    # escolhe candidatas: object/string e também categorias "curtas"
    for col in df.columns:
        if col in ("__churn__",):
            continue

        if pd.api.types.is_numeric_dtype(df[col]):
            continue

        # cardinalidade
        nunique = df[col].nunique(dropna=True)
        if nunique < 2 or nunique > max_category_cardinality:
            continue

        grp = (
            df.groupby(col, dropna=False)["__churn__"]
            .agg(total="count", churned="sum")
            .reset_index()
        )
        grp["churn_rate"] = (grp["churned"] / grp["total"]).fillna(0.0)
        grp = grp.sort_values("churn_rate", ascending=False)
        results[col] = grp

    return results


def numeric_signal(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """
    Para colunas numéricas, compara churn vs não-churn:
    - média, mediana, diferença
    """
    results: dict[str, pd.DataFrame] = {}

    numeric_cols = [c for c in df.columns if c not in ("__churn__",) and pd.api.types.is_numeric_dtype(df[c])]
    if not numeric_cols:
        return results

    churn_df = df[df["__churn__"]]
    ok_df = df[~df["__churn__"]]

    rows = []
    for c in numeric_cols:
        a = churn_df[c].dropna()
        b = ok_df[c].dropna()
        if len(a) < 5 or len(b) < 5:
            continue

        rows.append({
            "column": c,
            "mean_churned": float(a.mean()),
            "mean_not_churned": float(b.mean()),
            "median_churned": float(a.median()),
            "median_not_churned": float(b.median()),
            "mean_diff": float(a.mean() - b.mean()),
            "median_diff": float(a.median() - b.median()),
        })

    if rows:
        t = pd.DataFrame(rows).sort_values("mean_diff", ascending=False, key=lambda s: s.abs())
        results["numeric_summary"] = t

    return results

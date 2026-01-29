import os
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.io as pio
from plotly.offline import get_plotlyjs


DASH_COLORS = {
    "bg": "#0b1220",
    "card": "rgba(18, 27, 46, 0.72)",
    "text": "#e7ecff",
    "muted": "#aab4d6",
    "line": "rgba(255,255,255,0.10)",
    "grid": "rgba(255,255,255,0.08)",
    "accent": "#7aa2ff",
}


def _kpi_card(label: str, value: str) -> str:
    return f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
    </div>
    """


def _df_html_table(df: pd.DataFrame, max_rows: int = 12) -> str:
    d = df.head(max_rows).copy()
    return d.to_html(index=False, classes="table", border=0)


def _plot_to_div(fig) -> str:
    return pio.to_html(
        fig,
        full_html=False,
        include_plotlyjs=False,
        config={
            "displayModeBar": False,
            "responsive": True,
            "scrollZoom": True,
        },
    )


def _apply_dark_theme(fig, title: str | None = None, *, compact: bool = False):
    if title:
        fig.update_layout(title=title)

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.02)",
        font=dict(
            family="Inter, system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif",
            color=DASH_COLORS["text"],
            size=13,
        ),
        title_font=dict(size=17, color=DASH_COLORS["text"]),
        margin=dict(l=20, r=20, t=56, b=34),
        showlegend=False,
        transition=dict(duration=650, easing="cubic-in-out"),
    )

    fig.update_xaxes(
        gridcolor="rgba(0,0,0,0)",
        zerolinecolor=DASH_COLORS["grid"],
        tickfont=dict(color=DASH_COLORS["muted"]),
        title_font=dict(color=DASH_COLORS["muted"]),
    )
    fig.update_yaxes(
        gridcolor=DASH_COLORS["grid"],
        zerolinecolor=DASH_COLORS["grid"],
        tickfont=dict(color=DASH_COLORS["muted"]),
        title_font=dict(color=DASH_COLORS["muted"]),
    )

    fig.update_traces(
        marker=dict(
            color=DASH_COLORS["accent"],
            line=dict(color="rgba(255,255,255,0.30)", width=1.2),
        ),
        opacity=0.95,
        hoverlabel=dict(
            bgcolor="rgba(15, 23, 48, 0.92)",
            font_color=DASH_COLORS["text"],
        ),
    )

    if compact:
        fig.update_layout(height=280)
        fig.update_yaxes(title_text="")
        fig.update_xaxes(title_text="")

    return fig


def _safe_float(x, default=None):
    try:
        return float(x)
    except Exception:
        return default


def _build_recommendations_html(
    *,
    overview: dict,
    segment_tables: dict[str, pd.DataFrame],
    numeric_tables: dict[str, pd.DataFrame],
) -> str:
    """
    Gera ações recomendadas baseadas SOMENTE nos números calculados.
    Sem inventar causalidade. Só padrões + ações plausíveis.
    """
    overall = _safe_float(overview.get("churn_rate", 0.0), 0.0)
    overall_pct = overall * 100.0

    drivers = []
    actions = []

    # 1) Numéricas (sinal): procurar "tenure" e "MonthlyCharges" se existirem
    ns = numeric_tables.get("numeric_summary")
    if isinstance(ns, pd.DataFrame) and not ns.empty:
        ns2 = ns.copy()
        # Esperado: column, mean_diff, median_diff, mean_churned, mean_not_churned, etc.
        # Ordenar pelo abs(mean_diff) (força de sinal)
        if "mean_diff" in ns2.columns:
            ns2["abs_mean_diff"] = ns2["mean_diff"].abs()
            ns2 = ns2.sort_values("abs_mean_diff", ascending=False)

        # tenure
        tenure_row = ns2[ns2["column"].astype(str).str.lower() == "tenure"]
        if not tenure_row.empty:
            r = tenure_row.iloc[0]
            mean_c = _safe_float(r.get("mean_churned"))
            mean_nc = _safe_float(r.get("mean_not_churned"))
            med_c = _safe_float(r.get("median_churned"))
            med_nc = _safe_float(r.get("median_not_churned"))
            if mean_c is not None and mean_nc is not None:
                drivers.append(
                    f"<b>Tempo de casa (tenure)</b> é um forte sinal: churned média <b>{mean_c:.2f}</b> vs não churned <b>{mean_nc:.2f}</b>."
                )
                actions.append(
                    "<b>Ação:</b> reforçar onboarding e retenção nos primeiros 30/60/90 dias (mensagens guiadas, tutoriais, ofertas de permanência)."
                )
            elif med_c is not None and med_nc is not None:
                drivers.append(
                    f"<b>Tempo de casa (tenure)</b> sugere churn cedo: mediana churned <b>{med_c:.2f}</b> vs não churned <b>{med_nc:.2f}</b>."
                )
                actions.append(
                    "<b>Ação:</b> criar jornada de ativação (primeiras semanas) e métricas de “momento aha” para reduzir churn inicial."
                )

        # monthly charges
        mc_row = ns2[ns2["column"].astype(str).str.lower() == "monthlycharges"]
        if not mc_row.empty:
            r = mc_row.iloc[0]
            mean_c = _safe_float(r.get("mean_churned"))
            mean_nc = _safe_float(r.get("mean_not_churned"))
            if mean_c is not None and mean_nc is not None:
                drivers.append(
                    f"<b>Preço (MonthlyCharges)</b> aparece associado: churned média <b>{mean_c:.2f}</b> vs não churned <b>{mean_nc:.2f}</b>."
                )
                actions.append(
                    "<b>Ação:</b> revisar custo-benefício dos planos caros, oferecer downgrade inteligente e benefícios claros para faixas premium."
                )

    # 2) Segmentos: procurar colunas e categorias com churn_rate muito acima do geral
    # Regra simples e defensável: churn_rate >= overall + 10pp (0.10) e volume mínimo
    threshold_pp = 0.10
    min_total = 200

    hot_segments = []
    for col, t in segment_tables.items():
        if not isinstance(t, pd.DataFrame) or t.empty:
            continue
        if col not in t.columns:
            continue
        if "churn_rate" not in t.columns or "total" not in t.columns:
            continue

        tt = t.copy()
        tt = tt[tt["total"] >= min_total]
        tt["churn_rate"] = tt["churn_rate"].astype(float)
        tt = tt.sort_values("churn_rate", ascending=False)

        if tt.empty:
            continue

        top = tt.iloc[0]
        top_rate = float(top["churn_rate"])
        if top_rate >= overall + threshold_pp:
            hot_segments.append(
                (col, str(top[col]), int(top["total"]), top_rate)
            )

    # Pegar os 2 piores segmentos mais relevantes
    hot_segments = sorted(hot_segments, key=lambda x: x[3], reverse=True)[:2]
    for col, cat, total, rate in hot_segments:
        drivers.append(
            f"<b>Segmento crítico</b>: <b>{col} = {cat}</b> com churn <b>{rate*100:.2f}%</b> (n={total}), vs geral <b>{overall_pct:.2f}%</b>."
        )
        # ação genérica, mas coerente com o que o dado diz
        actions.append(
            f"<b>Ação:</b> investigar {col}={cat}: qualidade do serviço, suporte, preço e concorrência nesse recorte; testar intervenção específica para esse grupo."
        )

    # fallback se não achou sinais fortes
    if not drivers:
        drivers.append(
            "Não foi possível destacar drivers fortes automaticamente com os dados disponíveis."
        )
    if not actions:
        actions.append(
            "Sugestão: aumentar o nível de análise (mais colunas categóricas, histórico temporal, motivo de cancelamento quando existir)."
        )

    drivers_html = "".join([f"<li>{d}</li>" for d in drivers])
    actions_html = "".join([f"<li>{a}</li>" for a in actions])

    return f"""
    <div class="card">
      <div class="card-title">Ações recomendadas (automático)</div>
      <div class="rec-grid">
        <div class="rec-col">
          <div class="rec-subtitle">O que o dado sugere</div>
          <ul class="rec-list">{drivers_html}</ul>
        </div>
        <div class="rec-col">
          <div class="rec-subtitle">O que fazer agora</div>
          <ul class="rec-list">{actions_html}</ul>
        </div>
      </div>
      <div class="rec-foot">
        Nota: recomendações são baseadas em associação estatística do dataset, não prova de causalidade.
      </div>
    </div>
    """


def generate_html_report(
    *,
    df: pd.DataFrame,
    csv_path: str,
    target_column: str,
    overview: dict,
    segment_tables: dict[str, pd.DataFrame],
    numeric_tables: dict[str, pd.DataFrame],
    output_path: str,
    plotly_js_mode: str = "inline",
) -> str:
    churn_pct = float(overview["churn_rate"]) * 100.0
    file_name = os.path.basename(csv_path)
    generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")

    # Plotly.js
    mode = (plotly_js_mode or "inline").strip().lower()
    if mode == "cdn":
        plotly_js_tag = "<script src='https://cdn.plot.ly/plotly-2.30.0.min.js'></script>"
    else:
        plotly_js_tag = f"<script>{get_plotlyjs()}</script>"

    # Main chart (2 barras -> compacto)
    fig_main = px.bar(
        x=["Churned", "Not churned"],
        y=[overview["churned"], overview["not_churned"]],
        labels={"x": "", "y": "Clientes"},
    )
    fig_main.update_layout(bargap=0.55, bargroupgap=0.10)
    fig_main.update_traces(width=0.45)
    fig_main = _apply_dark_theme(fig_main, "Churn vs Not Churn", compact=True)
    main_div = _plot_to_div(fig_main)

    # Quick highlights (curto)
    highlights = []
    for col, t in list(segment_tables.items())[:3]:
        if isinstance(t, pd.DataFrame) and not t.empty and col in t.columns and "churn_rate" in t.columns:
            top = t.iloc[0]
            cat = str(top[col])
            rate = float(top["churn_rate"] * 100.0)
            highlights.append(f"<li><b>{col} = {cat}</b>: churn <b>{rate:.2f}%</b></li>")
    highlights_html = (
        "<ul class='insights'>" + "".join(highlights) + "</ul>"
        if highlights
        else ""
    )

    # Segment blocks
    segment_blocks = []
    for col, t in list(segment_tables.items())[:6]:
        if not isinstance(t, pd.DataFrame) or t.empty:
            continue

        tt = t.head(10).copy()
        if col not in tt.columns or "churn_rate" not in tt.columns:
            continue

        x_vals = tt[col].astype(str).tolist()
        y_vals = (tt["churn_rate"] * 100.0).tolist()

        fig_seg = px.bar(
            x=x_vals,
            y=y_vals,
            labels={"x": col, "y": "Churn (%)"},
        )
        fig_seg.update_layout(bargap=0.35)
        fig_seg.update_traces(width=0.55)
        fig_seg = _apply_dark_theme(fig_seg, f"Churn (%) por {col}")
        fig_seg.update_layout(height=320)

        seg_div = _plot_to_div(fig_seg)
        seg_table = _df_html_table(t, max_rows=12)

        segment_blocks.append(f"""
        <div class="card inner">
          <div class="card-title">{col}</div>
          <div class="grid-2">
            <div class="plot glass">{seg_div}</div>
            <div class="table-wrap">{seg_table}</div>
          </div>
        </div>
        """)

    # Numeric block
    numeric_block = ""
    ns = numeric_tables.get("numeric_summary")
    if isinstance(ns, pd.DataFrame) and not ns.empty:
        ns2 = ns.head(12).copy()
        if "mean_diff" in ns2.columns:
            ns2["abs_mean_diff"] = ns2["mean_diff"].abs()
            ns2 = ns2.sort_values("abs_mean_diff", ascending=False)

        fig_num = px.bar(
            ns2,
            x="column",
            y="abs_mean_diff" if "abs_mean_diff" in ns2.columns else "mean_diff",
            labels={"column": "Variável", "abs_mean_diff": "|Diferença|", "mean_diff": "Diferença"},
        )
        fig_num.update_layout(bargap=0.35)
        fig_num.update_traces(width=0.55)
        fig_num = _apply_dark_theme(fig_num, "Sinal numérico (|diferença de médias|)")
        fig_num.update_layout(height=320)

        num_div = _plot_to_div(fig_num)
        num_table = _df_html_table(ns2.drop(columns=["abs_mean_diff"], errors="ignore"), max_rows=12)

        numeric_block = f"""
        <div class="card">
          <div class="card-title">Variáveis numéricas</div>
          <div class="grid-2">
            <div class="plot glass">{num_div}</div>
            <div class="table-wrap">{num_table}</div>
          </div>
          <details class="details">
            <summary>Nota técnica</summary>
            <div class="details-body">Mostra associação (padrões), não prova causalidade.</div>
          </details>
        </div>
        """

    # Recommendations block
    rec_block = _build_recommendations_html(
        overview=overview,
        segment_tables=segment_tables,
        numeric_tables=numeric_tables,
    )

    html = f"""<!DOCTYPE html>
<html lang="pt-br">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Churn Insights Dashboard</title>

{plotly_js_tag}

<style>
:root {{
  --bg: {DASH_COLORS["bg"]};
  --card: {DASH_COLORS["card"]};
  --text: {DASH_COLORS["text"]};
  --muted: {DASH_COLORS["muted"]};
  --line: {DASH_COLORS["line"]};
}}

body {{
  margin: 0;
  font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif;
  background: radial-gradient(1200px 600px at 20% 0%, rgba(122,162,255,0.22), transparent 60%),
              radial-gradient(900px 500px at 80% 10%, rgba(255,92,122,0.18), transparent 60%),
              var(--bg);
  color: var(--text);
}}

.container {{
  max-width: 1200px;
  margin: 0 auto;
  padding: 26px 16px 60px 16px;
}}

.header {{
  margin-bottom: 18px;
}}

.header h1 {{
  font-size: 30px;
  margin: 0 0 6px 0;
  letter-spacing: .2px;
}}

.meta {{
  color: var(--muted);
  font-size: 14px;
}}

.kpis {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 14px;
  margin: 18px 0 18px 0;
}}

.kpi-card {{
  background: linear-gradient(180deg, rgba(255,255,255,0.06), rgba(255,255,255,0.03));
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 16px;
  box-shadow: 0 18px 38px rgba(0,0,0,0.35);
}}

.kpi-label {{
  color: var(--muted);
  font-size: 13px;
}}

.kpi-value {{
  margin-top: 6px;
  font-size: 38px;
  font-weight: 900;
}}

.grid {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
}}

.card {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 16px;
  box-shadow: 0 18px 38px rgba(0,0,0,0.35);
}}

.card.inner {{
  padding: 14px;
  margin-top: 12px;
  background: rgba(15, 23, 48, 0.55);
}}

.card-title {{
  font-size: 16px;
  font-weight: 800;
  margin-bottom: 12px;
}}

.grid-2 {{
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 14px;
}}

@media (max-width: 980px) {{
  .grid-2 {{ grid-template-columns: 1fr; }}
}}

.plot {{
  border-radius: 14px;
  overflow: hidden;
}}

.glass {{
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.10);
  box-shadow:
    inset 0 1px 0 rgba(255,255,255,0.06),
    0 20px 60px rgba(0,0,0,0.40);
}}

.table-wrap {{
  overflow-x: auto;
}}

.table {{
  width: 100%;
  border-collapse: collapse;
  border-radius: 12px;
  overflow: hidden;
}}

.table th, .table td {{
  border-bottom: 1px solid rgba(255,255,255,0.08);
  padding: 10px 10px;
  text-align: left;
  font-size: 13px;
}}

.table th {{
  background: rgba(255,255,255,0.05);
  color: var(--muted);
  font-weight: 800;
}}

.insights {{
  margin: 10px 0 0 0;
  padding-left: 18px;
  color: var(--muted);
  font-size: 14px;
}}

.details {{
  margin-top: 12px;
  color: var(--muted);
  font-size: 13px;
}}

.details summary {{
  cursor: pointer;
  font-weight: 700;
}}

.details-body {{
  margin-top: 10px;
  line-height: 1.4;
}}

.rec-grid {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}}

@media (max-width: 980px) {{
  .rec-grid {{ grid-template-columns: 1fr; }}
}}

.rec-subtitle {{
  color: var(--muted);
  font-weight: 800;
  margin-bottom: 8px;
}}

.rec-list {{
  margin: 0;
  padding-left: 18px;
  color: var(--text);
}}

.rec-list li {{
  margin: 8px 0;
  line-height: 1.35;
}}

.rec-foot {{
  margin-top: 10px;
  color: var(--muted);
  font-size: 12.5px;
}}

.footer {{
  margin-top: 20px;
  color: var(--muted);
  font-size: 13px;
  text-align: center;
}}
</style>
</head>

<body>
<div class="container">

  <div class="header">
    <h1>Churn Insights Dashboard</h1>
    <div class="meta">
      Arquivo: <b>{file_name}</b> · Coluna alvo: <b>{target_column}</b> · Gerado em {generated_at}
    </div>
  </div>

  <div class="kpis">
    {_kpi_card("Clientes totais", f'{overview["rows"]}')}
    {_kpi_card("Cancelamentos (churn)", f'{overview["churned"]}')}
    {_kpi_card("Churn rate", f"{churn_pct:.2f}%")}
  </div>

  <div class="grid">

    <div class="card">
      <div class="card-title">Visão geral</div>
      <div class="plot glass">{main_div}</div>
      {highlights_html}
    </div>

    {rec_block}

    <div class="card">
      <div class="card-title">Churn por segmento</div>
      {"".join(segment_blocks) if segment_blocks else "<div class='meta'>Nenhuma coluna categórica elegível encontrada.</div>"}
    </div>

    {numeric_block if numeric_block else ""}

    <div class="footer">
      Relatório gerado automaticamente · Dashboard interativo
    </div>

  </div>
</div>
</body>
</html>
"""

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    return output_path

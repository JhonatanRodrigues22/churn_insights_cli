import os
from dataclasses import dataclass
from dotenv import load_dotenv

from src.reader import read_file_safely
from src.cleaning import basic_cleaning
from src.churn import detect_target_column, build_churn_flag
from src.analysis import churn_overview, churn_by_segments, numeric_signal
from src.reporting import generate_html_report

load_dotenv()


@dataclass
class PipelineResult:
    output_file: str


def run_pipeline(
    *,
    input_path: str,
    output_dir: str,
    target_column: str | None,
    positive_values: set[str],
    max_category_cardinality: int,
) -> PipelineResult:
    df = read_file_safely(input_path)
    df = basic_cleaning(df)

    chosen_target = target_column or detect_target_column(df)
    if not chosen_target:
        raise ValueError("Não foi possível detectar a coluna de churn automaticamente.")

    df = build_churn_flag(df, chosen_target, positive_values)

    overview = churn_overview(df)
    seg_tables = churn_by_segments(df, max_category_cardinality)
    num_tables = numeric_signal(df)

    output_file = os.path.join(output_dir, "churn_report.html")

    plotly_js_mode = os.getenv("PLOTLY_JS", "inline").strip().lower() or "inline"

    generate_html_report(
        df=df,
        csv_path=input_path,  # mantemos o nome do parâmetro pra mostrar no relatório
        target_column=chosen_target,
        overview=overview,
        segment_tables=seg_tables,
        numeric_tables=num_tables,
        output_path=output_file,
        plotly_js_mode=plotly_js_mode,
    )

    return PipelineResult(output_file=output_file)

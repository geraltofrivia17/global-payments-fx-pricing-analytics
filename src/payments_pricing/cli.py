"""Command line for the whole project: payments-pricing <step>."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from .config import DBT_DIR, HEADLINE_PERIOD, RELEASE, ROOT, WAREHOUSE, get_logger

log = get_logger("pipeline")


def dbt(*arguments: str) -> None:
    executable = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    WAREHOUSE.parent.mkdir(parents=True, exist_ok=True)
    environment = os.environ | {"PAYMENTS_WAREHOUSE": str(WAREHOUSE)}
    result = subprocess.run(
        [
            str(executable),
            *arguments,
            "--profiles-dir",
            ".",
            "--vars",
            f"headline_period: {HEADLINE_PERIOD}",
        ],
        cwd=DBT_DIR,
        env=environment,
    )
    if result.returncode:
        raise SystemExit(
            f"dbt {arguments[0]} failed. Read the messages above; the first error is usually the cause."
        )


def power_bi() -> None:
    from . import powerbi_data

    powerbi_data.run()
    for script in ("build_model.py", "build_report.py"):
        subprocess.run([sys.executable, script], cwd=ROOT / "powerbi" / "build", check=True)


def step(module: str):
    def action() -> None:
        from importlib import import_module

        outcome = import_module(f"payments_pricing.{module}").run()
        if module == "reconcile" and outcome:
            raise SystemExit(f"{outcome} reconciliation checks failed. See docs/reconciliation.md.")

    return action


def worded(module: str):
    """Outputs with sentences about one quarter. A new quarter needs the words read again first."""

    def action() -> None:
        reviewed = json.loads(RELEASE.read_text(encoding="utf-8"))["text_reviewed_for"]
        if reviewed != HEADLINE_PERIOD:
            raise SystemExit(
                f"The text in {module}.py was written for {reviewed}, and the data now ends at {HEADLINE_PERIOD}. "
                "Read the text against the new results, then update text_reviewed_for in config/release.json."
            )
        step(module)()

    return action


def refresh(arguments: argparse.Namespace) -> None:
    from . import refresh as module

    if module.run(arguments.file)["status"] in ("Rejected", "Source unavailable"):
        raise SystemExit(1)


def rollback(arguments: argparse.Namespace) -> None:
    from . import refresh as module

    module.rollback()


STEPS = {
    "ingest": ("Download if needed, verify and load the source files", step("ingest")),
    "build": ("Build the dbt models and run every data test", lambda: dbt("build")),
    "stats": ("Statistical analysis", step("stats")),
    "opportunity": ("Opportunity scores under alternative weights", step("opportunity")),
    "backtest": ("Test the opportunity score on past surveys", step("backtest")),
    "regression": ("Multivariate and panel models", step("regression")),
    "providers": ("Provider competitiveness over time", step("provider_history")),
    "affordability": ("Cost by income group of the receiving country", step("affordability")),
    "facts": ("Collect every number the documents quote", step("facts")),
    "powerbi": ("Export Power BI data and write the model and report", power_bi),
    "excel": ("Build and calculate the Excel model", worded("excel_model")),
    "dashboard": ("Build the browser demonstration", worded("dashboard")),
    "documents": ("Write the memo, slides and findings report", worded("documents")),
    "report": ("Print the static executive report", worded("static_report")),
    "docs": (
        "Write the generated documentation",
        lambda: (step("reference")(), step("technical_docs")()),
    ),
    "reconcile": ("Check the results against an independent calculation", step("reconcile")),
}
# Everything that can follow a new release without a person reading it first
OUTPUTS = ["stats", "opportunity", "backtest", "regression", "providers", "affordability", "facts", "powerbi", "docs"]  # fmt: skip
EXTRA = {
    "sql": ("Run the eleven-query SQL library", step("sql_library")),
    "benchmark": ("Measure speed and prove that rebuilds are identical", step("benchmark")),
    "dbt-docs": ("Generate the browsable dbt documentation", lambda: dbt("docs", "generate")),
}


GROUPS = {
    "all": ("Every step below, in order", list(STEPS)),
    "outputs": ("Only the results that follow a refreshed warehouse", OUTPUTS),
}
RELEASES = {
    "refresh": ("Look for a new World Bank release, check it and load it safely", refresh),
    "rollback": ("Go back to the release before the last refresh", rollback),
}


def run() -> None:
    parser = argparse.ArgumentParser(prog="payments-pricing", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="steps:\n" + "\n".join(f"  {name:<12} {text}" for name, (text, _) in (GROUPS | STEPS | EXTRA | RELEASES).items()))  # fmt: skip
    parser.add_argument("step", choices=[*GROUPS, *STEPS, *EXTRA, *RELEASES], metavar="step")
    parser.add_argument("--file", type=Path, help="refresh only: a workbook downloaded by hand")
    arguments = parser.parse_args()
    chosen = arguments.step
    if chosen in RELEASES:
        RELEASES[chosen][1](arguments)
        return
    for name in GROUPS[chosen][1] if chosen in GROUPS else [chosen]:
        text, action = (STEPS | EXTRA)[name]
        log.info("%s: %s", name, text)
        started = time.perf_counter()
        action()
        log.info("%s finished in %.1f s", name, time.perf_counter() - started)


def main() -> None:
    """Run the step. Problems a reader can fix end with one sentence, not a stack trace."""
    try:
        run()
    except ModuleNotFoundError as error:
        raise SystemExit(
            f"The package {error.name} is not installed. Run: pip install -r requirements.lock -e ."
        ) from error
    except FileNotFoundError as error:
        raise SystemExit(f"File not found: {error.filename or error}") from error
    except Exception as error:
        kind = type(error).__name__
        if kind == "SourceError":
            raise SystemExit(str(error)) from error
        if kind in ("IOException", "CatalogException") and "duckdb" in type(error).__module__:
            raise SystemExit(
                f"The warehouse {WAREHOUSE} is missing or not finished: {str(error).splitlines()[0]}\n"
                "Run: payments-pricing all"
            ) from error
        raise


if __name__ == "__main__":
    main()

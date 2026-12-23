# Zippto Night Owl

Is midnight-to-4 AM delivery worth it? See `report/Zippto_Night_Owl_report.pdf` (CFO memo on page 1).

## Run
    pip install -r requirements.txt
    # put the dataset CSVs in ./data
    python run_pipeline.py            # cleaning, 12 answers, unit economics, dashboard data
    python analysis/experiment.py     # experiment, habit test, break-even, forecast
    python make_report.py             # PDF report
    streamlit run app.py              # dashboard

SQL is in `sql/` (DuckDB). Outputs are in `results/`.

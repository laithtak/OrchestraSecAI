# Versioned synthetic GRC evaluation

`fixtures/synthetic_grc_v1.json` contains two English and two Arabic cases with reference evidence and expected status. It is a contract fixture, not a qualified regulatory benchmark. No model response is bundled or implied.

Run `python tests/evaluation/evaluate_predictions.py predictions.json` from `apps/api`. A predictions file needs `dataset_version`, `model_id`, `model_version`, and one item per case with `case_id`, `ranked`, `latency_ms`, and an optional `proposal`. A proposal supplies `mapped`, `cited`, `status`, `abstained`, `valid`, and optional `cost_microusd`. The runner rejects a version mismatch or incomplete case set and reports separate English and Arabic sample sizes and metrics. Retain the predictions and model configuration with the output for reproducibility.

The fixture has four cases, two per language. That sample is too small for commercial accuracy claims. The existing PostgreSQL retrieval test exercises synthetic lexical ranking and tenant isolation. Independent expert labels, representative bilingual documents, configured model runs, prompt-injection cases, private-only routing, unauthorized tools, latency and cost measurements are still needed before applying the provisional release gates in the PRD.

# ExprDAG Optimizer — UI Screenshots

This directory contains real screenshots captured from the running Streamlit web application interface across all 6 primary tabs, preset examples, and error diagnostics.

## Screenshot Index

| Screenshot File | Tab / View | Description |
| :--- | :--- | :--- |
| `01_tokens_tab.png` | **Tokens** | Lexical analysis table showing token index, token type, original lexeme, line, column, and numeric values with token metric counters. |
| `02_parse_tree_tab.png` | **Parse Tree** | Abstract Syntax Tree (AST) visualization showing unshared tree structure with node types and python AST repr expander. |
| `03_dag_tab.png` | **DAG** | Dual-view comparison: Original Value-Numbered DAG vs Optimized DAG, showing shared subexpression nodes highlighted in amber/gold with Orange borders, variable badges, and legend. |
| `04_optimization_steps_tab.png` | **Optimization Steps** | Step-by-step scrubber slider and Prev/Next buttons navigating discrete optimizer transformations. |
| `04b_step_detail.png` | **Optimization Steps** | Close-up of step banner showing transformation rule, explanation rationale, and intermediate DAG state. |
| `05_optimized_code_tab.png` | **Optimized Code** | Before vs After comparison table, normalized statements with minimal parentheses, and Three-Address Code (3AC) with temporaries. |
| `06_report_tab.png` | **Report** | Optimization metrics (Ops Before, Ops After, Saved, Reduction %), CSE breakdown table, and Markdown/Plain-Text download buttons. |
| `08_syntax_error.png` | **Diagnostic Handling** | Clear syntax diagnostic for malformed input (`a = (b +`) with exact line and column reporting without crashing. |
| `09_div_zero_warning.png` | **Division-by-Zero Guard** | Compiler warning notice preserving expression when division by zero (`10 / 0`) is detected during constant folding. |
| `10_div_zero_steps.png` | **Division-by-Zero Steps** | Step-by-step audit log showing warning notice and unchanged expression. |

## Instructions to Recapture Screenshots

To recapture or refresh screenshots locally:
1. Run the app: `streamlit run app.py`
2. Open `http://localhost:8501` in your browser.
3. Capture screenshots for each tab and save them in this `screenshots/` directory.

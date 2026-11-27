"""ExprDAG Optimizer: Streamlit Web Application.

Interactive Compiler-Design Educational Mini-Project (Code Optimization Phase)
providing Lexical Analysis, Recursive Descent Parsing, Value-Numbered DAGs,
Multi-pass Step-by-Step Optimization, 3AC generation, and Graphviz visualizer.
"""

from typing import Dict, List, Optional
import streamlit as st
import pandas as pd

from exprdag.codegen import (
    format_normal_form,
    generate_3ac_from_dag,
    generate_comparison_table,
)
from exprdag.dag import DAG, build_dag_from_ast
from exprdag.lexer import Lexer, LexerError, TokenType
from exprdag.optimizer import Optimizer, OptimizationResult
from exprdag.parser import ParseError, parse_source
from exprdag.report import ReportGenerator
from exprdag.visualizer import generate_ast_dot, generate_dag_dot, is_graphviz_installed


# ============================================================================
# Preset Example Programs (Master Prompt Section 14)
# ============================================================================

EXAMPLES: Dict[str, Dict[str, str]] = {
    "Example 1 — Common subexpression elimination": {
        "code": "a = b + c * 2\nd = b + c * 2\ne = a + d",
        "description": "Repeated subexpression 'c * 2' and 'b + c * 2' are shared in the DAG and eliminated from generated code."
    },
    "Example 2 — Constant folding": {
        "code": "x = 3 * 4 + y * 1",
        "description": "Evaluates constants compile-time ('3 * 4' -> '12') and applies algebraic identity ('y * 1' -> 'y')."
    },
    "Example 3 — Algebraic identities": {
        "code": "a = x + 0\nb = y * 1\nc = z - 0\nd = w / 1\ne = q - q",
        "description": "Applies compiler algebraic identities: x+0 -> x, y*1 -> y, z-0 -> z, w/1 -> w, q-q -> 0."
    },
    "Example 4 — Reassignment": {
        "code": "a = b + c\nb = 5\nd = b + c",
        "description": "Variable reassignment: reassigning b to 5 prevents subsequent 'b + c' from illegally merging with the earlier 'b + c'."
    },
    "Example 5 — Syntax error": {
        "code": "a = (b +",
        "description": "Demonstrates diagnostic error handling with accurate line and column for unclosed parentheses without crashing."
    }
}


def configure_page():
    st.set_page_config(
        page_title="ExprDAG Optimizer",
        page_icon="⚡",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    st.markdown("""
        <style>
        .main-header {
            font-size: 2.2rem;
            font-weight: 700;
            color: #0D47A1;
            margin-bottom: 0.2rem;
        }
        .sub-header {
            font-size: 1.05rem;
            color: #455A64;
            margin-bottom: 1.2rem;
        }
        .step-banner {
            background: linear-gradient(90deg, #E3F2FD 0%, #FFFFFF 100%);
            border-left: 5px solid #1E88E5;
            padding: 14px 18px;
            border-radius: 6px;
            margin-bottom: 16px;
        }
        .legend-pill {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.85rem;
            font-weight: 600;
            margin-right: 8px;
            margin-bottom: 6px;
        }
        </style>
    """, unsafe_allow_html=True)


def main():
    configure_page()

    # Title & Subtitle (Section 13)
    st.markdown('<div class="main-header">ExprDAG Optimizer</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sub-header">Expression Simplification, Common Subexpression Elimination and Step-by-Step DAG Visualization</div>',
        unsafe_allow_html=True
    )

    # Initialize session state for code editor and step navigation
    default_preset = list(EXAMPLES.keys())[0]
    if "editor_input" not in st.session_state:
        st.session_state.editor_input = EXAMPLES[default_preset]["code"]
    if "step_idx" not in st.session_state:
        st.session_state.step_idx = 0

    # Callbacks executed BEFORE widget instantiation to safely mutate session state
    def on_preset_change():
        chosen = st.session_state.get("preset_selector", default_preset)
        st.session_state.editor_input = EXAMPLES[chosen]["code"]
        st.session_state.step_idx = 0

    def on_load_example_click():
        chosen = st.session_state.get("preset_selector", default_preset)
        st.session_state.editor_input = EXAMPLES[chosen]["code"]
        st.session_state.step_idx = 0

    def on_reset_click():
        chosen = st.session_state.get("preset_selector", default_preset)
        st.session_state.editor_input = EXAMPLES[chosen]["code"]
        st.session_state.step_idx = 0

    # Sidebar: Preset selector & options
    with st.sidebar:
        st.header("⚙️ Settings & Presets")
        preset_choice = st.selectbox(
            "Select Built-in Example Program:",
            options=list(EXAMPLES.keys()),
            index=0,
            key="preset_selector",
            on_change=on_preset_change
        )
        preset_info = EXAMPLES[preset_choice]
        st.info(f"💡 **Description**: {preset_info['description']}")

        st.button("Load Selected Example", on_click=on_load_example_click, use_container_width=True)

        st.markdown("---")
        st.markdown("### 📘 Compiler Phases")
        st.markdown("""
        - **Lexical Analysis** (`lexer.py`)
        - **Syntax Analysis** (`parser.py`)
        - **Intermediate Rep (DAG)** (`dag.py`)
        - **Code Optimization** (`optimizer.py`)
        - **Code Generation** (`codegen.py`)
        - **Graph Visualization** (`visualizer.py`)
        - **Optimization Reporting** (`report.py`)
        - **User Interface** (`app.py`)
        """)

        if not is_graphviz_installed():
            st.caption("ℹ️ System `dot` binary not found on PATH; graphs render via WebAssembly in browser.")

    # Input editor & Controls
    st.markdown("### 📝 Input Program")
    user_input = st.text_area(
        label="Enter assignment statements or standalone expressions (one per line or semicolon-separated):",
        height=130,
        key="editor_input",
        help="Supports numbers, variables, +, -, *, /, ^, parentheses, unary minus, and assignments (=)"
    )

    col_btn1, col_btn2, _ = st.columns([1.5, 1.2, 5])
    with col_btn1:
        run_opt = st.button("🚀 Run Optimization", type="primary", use_container_width=True)
    with col_btn2:
        st.button("🔄 Reset", on_click=on_reset_click, use_container_width=True)

    if not user_input.strip():
        st.warning("⚠️ Input is empty. Please enter or load statements above to optimize.")
        return

    # Process compilation pipeline
    tokens: List = []
    lex_error: Optional[LexerError] = None
    parse_error: Optional[ParseError] = None
    ast_stmts: List = []
    opt_result: Optional[OptimizationResult] = None

    # Step 1: Lexing
    try:
        lexer = Lexer(user_input)
        tokens = lexer.tokenize()
    except LexerError as le:
        lex_error = le

    # Step 2: Parsing
    if not lex_error:
        try:
            ast_stmts = parse_source(user_input)
        except ParseError as pe:
            parse_error = pe

    # Step 3 & 4: Optimization & DAG
    if not lex_error and not parse_error and ast_stmts:
        try:
            optimizer = Optimizer(ast_stmts)
            opt_result = optimizer.optimize()
        except Exception as e:
            st.error(f"Optimization pipeline error: {e}")
            return

    # Display Syntax/Lexer diagnostics prominently
    if lex_error:
        st.error(f"🛑 **Lexical Error** (Line {lex_error.line}, Column {lex_error.col}): {lex_error.message}")
        st.info("The application interface is preserved. Fix the syntax above to generate optimized output.")
    elif parse_error:
        st.error(f"🛑 **Syntax Error** (Line {parse_error.line}, Column {parse_error.col}): {parse_error.message}")
        st.info("The application interface is preserved. Fix the syntax above to generate optimized output.")

    # Primary Tabs (Exactly 6: Section 13)
    tabs = st.tabs([
        "Tokens",
        "Parse Tree",
        "DAG",
        "Optimization Steps",
        "Optimized Code",
        "Report"
    ])

    # -------------------------------------------------------------------------
    # TAB 1: Tokens
    # -------------------------------------------------------------------------
    with tabs[0]:
        st.markdown("#### Lexical Token Stream")
        if tokens:
            token_data = []
            for idx, tok in enumerate(tokens):
                token_data.append({
                    "Index": idx + 1,
                    "Token Type": tok.type.name,
                    "Original Lexeme": tok.lexeme if tok.lexeme != "" else "[EOF]",
                    "Line": tok.line,
                    "Column": tok.col,
                    "Numeric Value": tok.numeric_value if tok.numeric_value is not None else "—"
                })
            df_tokens = pd.DataFrame(token_data)
            st.dataframe(df_tokens, use_container_width=True)

            c1, c2, c3 = st.columns(3)
            with c1:
                st.metric("Total Tokens", len(tokens))
            with c2:
                num_idents = sum(1 for t in tokens if t.type == TokenType.IDENT)
                st.metric("Identifiers", num_idents)
            with c3:
                num_ops = sum(1 for t in tokens if t.type == TokenType.OPERATOR)
                st.metric("Operators", num_ops)
        elif lex_error:
            st.warning("Tokens could not be completely scanned due to a lexical error.")

    # -------------------------------------------------------------------------
    # TAB 2: Parse Tree
    # -------------------------------------------------------------------------
    with tabs[1]:
        st.markdown("#### Abstract Syntax Tree (AST)")
        if ast_stmts:
            st.caption("Traditional unshared expression tree constructed by the recursive-descent parser.")
            ast_dot = generate_ast_dot(ast_stmts, title="Abstract Syntax Tree (Unshared)")
            st.graphviz_chart(ast_dot, use_container_width=True)

            with st.expander("🔍 View AST Node Structural Hierarchy"):
                for s in ast_stmts:
                    st.code(repr(s), language="python")
        else:
            st.info("No valid AST available. Enter valid statements to view the parse tree.")

    # -------------------------------------------------------------------------
    # TAB 3: DAG
    # -------------------------------------------------------------------------
    with tabs[2]:
        st.markdown("#### Directed Acyclic Graph (DAG) with Value Numbering")
        if opt_result:
            # Legend
            st.markdown("""
            <div style="margin-bottom: 12px;">
                <span class="legend-pill" style="background:#FFE082; color:#BF360C; border:1px solid #E65100;">⭐ Shared Subexpression (CSE)</span>
                <span class="legend-pill" style="background:#E3F2FD; color:#0D47A1; border:1px solid #1E88E5;">⚪ Operator Node (+ - * / ^)</span>
                <span class="legend-pill" style="background:#E8F5E9; color:#1B5E20; border:1px solid #43A047;">🟩 Numeric Constant</span>
                <span class="legend-pill" style="background:#EDE7F6; color:#311B92; border:1px solid #5E35B1;">🟪 Variable Leaf</span>
                <span class="legend-pill" style="background:#FFFFFF; color:#212121; border:1px solid #B0BEC5;">[var] Assigned Alias</span>
            </div>
            """, unsafe_allow_html=True)

            col_dag1, col_dag2 = st.columns(2)

            with col_dag1:
                st.markdown("##### 1. Original Value-Numbered DAG")
                dag_dot1 = generate_dag_dot(opt_result.initial_dag, title="Original DAG (Identical Nodes Shared)")
                st.graphviz_chart(dag_dot1, use_container_width=True)
                st.caption(f"Original Nodes: {len(opt_result.initial_dag.nodes)} | Shared Nodes: {len(opt_result.initial_dag.get_shared_nodes())}")

            with col_dag2:
                st.markdown("##### 2. Final Optimized DAG")
                dag_dot2 = generate_dag_dot(opt_result.optimized_dag, title="Optimized DAG (After All Passes)")
                st.graphviz_chart(dag_dot2, use_container_width=True)
                st.caption(f"Optimized Nodes: {len(opt_result.optimized_dag.nodes)} | Shared Nodes: {len(opt_result.optimized_dag.get_shared_nodes())}")
        else:
            st.info("DAG will appear here once valid statements are entered.")

    # -------------------------------------------------------------------------
    # TAB 4: Optimization Steps
    # -------------------------------------------------------------------------
    with tabs[3]:
        st.markdown("#### Step-by-Step Optimization Visualizer")
        if opt_result and opt_result.steps:
            total_steps = len(opt_result.steps) - 1

            if "step_idx" not in st.session_state:
                st.session_state.step_idx = 0
            if st.session_state.step_idx > total_steps:
                st.session_state.step_idx = total_steps

            if total_steps > 0:
                col_btn_p, col_sl, col_btn_n = st.columns([1, 6, 1])

                with col_btn_p:
                    if st.button("◀ Prev Step", disabled=(st.session_state.step_idx == 0), use_container_width=True):
                        st.session_state.step_idx -= 1
                        st.rerun()

                with col_sl:
                    st.session_state.step_idx = st.slider(
                        "Scrub through optimization steps:",
                        min_value=0,
                        max_value=total_steps,
                        value=st.session_state.step_idx,
                        help="Slide to view the DAG snapshot at each discrete optimization transformation"
                    )

                with col_btn_n:
                    if st.button("Next Step ▶", disabled=(st.session_state.step_idx >= total_steps), use_container_width=True):
                        st.session_state.step_idx += 1
                        st.rerun()
            else:
                st.session_state.step_idx = 0
                st.info("ℹ️ Baseline Program: No further optimization reductions apply to these statements.")

            curr_step = opt_result.steps[st.session_state.step_idx]

            st.markdown(f"""
            <div class="step-banner">
                <div style="font-size: 0.85rem; font-weight:700; color: #1565C0; text-transform: uppercase;">
                    Step {curr_step.step_num} / {total_steps}: {curr_step.phase}
                </div>
                <div style="font-size: 1.15rem; font-weight: 600; color: #0D47A1; margin: 4px 0;">
                    {curr_step.explanation}
                </div>
                <div style="font-size: 0.95rem; color: #37474F;">
                    Rule Applied: <code>{curr_step.rule}</code> &nbsp;|&nbsp;
                    Transformation: <code>{curr_step.before_expr}</code> &rarr; <code>{curr_step.after_expr}</code>
                </div>
            </div>
            """, unsafe_allow_html=True)

            if curr_step.warning:
                st.warning(f"⚠️ {curr_step.warning}")

            step_dot = generate_dag_dot(curr_step.dag_snapshot, title=f"DAG Snapshot at Step {curr_step.step_num}")
            st.graphviz_chart(step_dot, use_container_width=True)

            with st.expander("📋 View Complete Optimization Audit Log"):
                audit_data = []
                for s in opt_result.steps:
                    audit_data.append({
                        "Step": s.step_num,
                        "Phase": s.phase,
                        "Rule": s.rule,
                        "Before": s.before_expr,
                        "After": s.after_expr,
                        "Rationale": s.explanation
                    })
                st.dataframe(pd.DataFrame(audit_data), use_container_width=True)
        else:
            st.info("No optimization steps available.")

    # -------------------------------------------------------------------------
    # TAB 5: Optimized Code
    # -------------------------------------------------------------------------
    with tabs[4]:
        st.markdown("#### Code Generation & Output Comparison")
        if opt_result:
            # Metrics Row (Section 13)
            reporter = ReportGenerator(opt_result)
            metrics = reporter.generate_metrics()

            m1, m2, m3, m4 = st.columns(4)
            with m1:
                st.metric("Operations Before", metrics["ops_before"])
            with m2:
                st.metric("Operations After", metrics["ops_after"])
            with m3:
                st.metric("Operations Saved", metrics["ops_saved"])
            with m4:
                st.metric("Percentage Reduction", f"{metrics['pct_reduction']}%")

            st.markdown("---")
            # 1. Comparison table
            st.markdown("##### 1. Before vs After Comparison Table")
            comp_table = generate_comparison_table(opt_result.initial_ast, opt_result.optimized_ast)
            st.dataframe(pd.DataFrame(comp_table), use_container_width=True)

            col_code1, col_code2 = st.columns(2)

            with col_code1:
                st.markdown("##### 2. Optimized Statements (Normal Form)")
                normal_statements = [format_normal_form(s) for s in opt_result.optimized_ast]
                if normal_statements:
                    st.code("\n".join(normal_statements), language="python")
                else:
                    st.info("All statements were dead code and eliminated.")

            with col_code2:
                st.markdown("##### 3. Optimized Three-Address Code (3AC)")
                tac_code = generate_3ac_from_dag(opt_result.optimized_dag)
                if tac_code:
                    st.code("\n".join(tac_code), language="text")
                else:
                    st.info("No 3AC generated.")
        else:
            st.info("Optimized code output will appear here.")

    # -------------------------------------------------------------------------
    # TAB 6: Report
    # -------------------------------------------------------------------------
    with tabs[5]:
        st.markdown("#### Optimization Metrics & Downloadable Report")
        if opt_result:
            reporter = ReportGenerator(opt_result)
            metrics = reporter.generate_metrics()

            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.metric("Operations Before", metrics["ops_before"])
            with c2:
                st.metric("Operations After", metrics["ops_after"])
            with c3:
                st.metric("Operations Saved", metrics["ops_saved"])
            with c4:
                st.metric("Reduction %", f"{metrics['pct_reduction']}%")

            st.markdown("##### Common Subexpressions Eliminated")
            redundancies = reporter.get_redundant_expressions()
            if redundancies:
                red_data = [{
                    "Expression": r.expression,
                    "Occurrences": r.occurrences,
                    "Operations Saved": r.operations_saved,
                    "Compiler Reason": r.reason
                } for r in redundancies]
                st.dataframe(pd.DataFrame(red_data), use_container_width=True)
            else:
                st.caption("No duplicate subexpressions were detected in this program.")

            if opt_result.warnings:
                st.markdown("##### ⚠️ Compiler Diagnostic Notices")
                for w in opt_result.warnings:
                    st.warning(w)

            st.markdown("---")
            st.markdown("##### 📥 Export Optimization Report")

            md_content = reporter.to_markdown()
            txt_content = reporter.to_plain_text()

            col_dl1, col_dl2 = st.columns(2)
            with col_dl1:
                st.download_button(
                    label="📄 Download Report (Markdown .md)",
                    data=md_content,
                    file_name="exprdag_optimization_report.md",
                    mime="text/markdown",
                    use_container_width=True
                )
            with col_dl2:
                st.download_button(
                    label="📝 Download Report (Plain Text .txt)",
                    data=txt_content,
                    file_name="exprdag_optimization_report.txt",
                    mime="text/plain",
                    use_container_width=True
                )
        else:
            st.info("Report will be generated when valid statements are compiled.")


if __name__ == "__main__":
    main()

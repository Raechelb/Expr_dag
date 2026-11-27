"""Integration tests for ExprDAG Optimizer application pipeline and built-in examples.

Verifies:
- All 5 built-in preset example programs compile properly
- Example 1: CSE shares nodes and generates 3AC
- Example 2: Constant folding and simplification (x = 12 + y)
- Example 3: Algebraic identities applied across expressions
- Example 4: Variable reassignment prevents incorrect merging
- Example 5: Syntax error reported gracefully without crashing
- Empty input pipeline handling
- End-to-end report generation for all presets
"""

import pytest
from exprdag.app import EXAMPLES
from exprdag.codegen import format_normal_form, generate_3ac_from_dag
from exprdag.dag import build_dag_from_ast
from exprdag.lexer import Lexer, LexerError
from exprdag.optimizer import Optimizer
from exprdag.parser import ParseError, parse_source
from exprdag.report import ReportGenerator


def test_preset_example_1_cse():
    """Verify built-in Example 1: CSE produces shared nodes and eliminates redundant arithmetic."""
    code = EXAMPLES["Example 1 — Common subexpression elimination"]["code"]
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    # Shared nodes must exist
    shared = res.initial_dag.get_shared_nodes()
    assert len(shared) >= 1
    tac = generate_3ac_from_dag(res.optimized_dag)
    assert len(tac) > 0


def test_preset_example_2_constant_folding():
    """Verify built-in Example 2: x = 3 * 4 + y * 1 evaluates to x = 12 + y."""
    code = EXAMPLES["Example 2 — Constant folding"]["code"]
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    assert len(res.optimized_ast) == 1
    norm = format_normal_form(res.optimized_ast[0])
    assert norm == "x = 12 + y" or norm == "x = (12 + y)"
    assert res.ops_before > res.ops_after


def test_preset_example_3_algebraic_identities():
    """Verify built-in Example 3: Algebraic identities reduce all expressions."""
    code = EXAMPLES["Example 3 — Algebraic identities"]["code"]
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    results = {s.target: format_normal_form(s.expr) for s in res.optimized_ast}
    assert results["a"] == "x"
    assert results["b"] == "y"
    assert results["c"] == "z"
    assert results["d"] == "w"
    assert results["e"] == "0"


def test_preset_example_4_reassignment():
    """Verify built-in Example 4: Reassignment preserves distinct expression values."""
    code = EXAMPLES["Example 4 — Reassignment"]["code"]
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    first_node = res.initial_dag.statements[0].node
    third_node = res.initial_dag.statements[2].node
    assert first_node is not third_node


def test_preset_example_5_syntax_error_graceful():
    """Verify built-in Example 5: Syntax error raises ParseError with line and col."""
    code = EXAMPLES["Example 5 — Syntax error"]["code"]
    with pytest.raises(ParseError) as exc_info:
        parse_source(code)
    assert exc_info.value.line == 1
    assert exc_info.value.col >= 7


def test_empty_input_handling():
    """Verify empty input returns empty tokens and statements without crashing."""
    tokens = Lexer("").tokenize()
    assert len(tokens) == 1  # Only EOF
    stmts = parse_source("")
    assert stmts == []


def test_end_to_end_report_generation():
    """Verify report generation produces non-empty Markdown and plain-text outputs for all valid presets."""
    for key, data in EXAMPLES.items():
        if "Syntax error" in key:
            continue
        stmts = parse_source(data["code"])
        res = Optimizer(stmts).optimize()
        reporter = ReportGenerator(res)

        md = reporter.to_markdown()
        txt = reporter.to_plain_text()
        assert len(md) > 100
        assert len(txt) > 100
        assert "Report" in md

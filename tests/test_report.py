"""Comprehensive unit tests for the Report Generator module.

Verifies:
- Accurate operation counts before and after optimization
- Zero division safety when operations before equals zero
- Percentage reduction formula (100 * (before - after) / before)
- Common subexpression elimination (CSE) redundancy discovery
- Markdown report payload structure and syntax
- Plain-text report payload structure
"""

import pytest
from exprdag.optimizer import Optimizer
from exprdag.parser import parse_source
from exprdag.report import ReportGenerator


def test_report_metrics_calculation():
    """Verify metrics calculation for Case B: x = 3 * 4 + y * 1."""
    stmts = parse_source("x = 3 * 4 + y * 1")
    opt = Optimizer(stmts)
    res = opt.optimize()

    reporter = ReportGenerator(res)
    metrics = reporter.generate_metrics()

    assert metrics["ops_before"] == 3
    assert metrics["ops_after"] == 1
    assert metrics["ops_saved"] == 2
    assert metrics["pct_reduction"] == 66.7
    assert metrics["step_count"] >= 2


def test_report_zero_operations_before():
    """Verify zero operations before produces 0.0% reduction without ZeroDivisionError."""
    stmts = parse_source("x = 5")
    opt = Optimizer(stmts)
    res = opt.optimize()

    reporter = ReportGenerator(res)
    metrics = reporter.generate_metrics()

    assert metrics["ops_before"] == 0
    assert metrics["ops_after"] == 0
    assert metrics["ops_saved"] == 0
    assert metrics["pct_reduction"] == 0.0


def test_report_redundancy_info_case_a():
    """Verify redundant subexpressions are discovered and reported."""
    code = """
    a = b + c * 2
    d = b + c * 2
    """
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    reporter = ReportGenerator(res)
    redundancies = reporter.get_redundant_expressions()

    assert len(redundancies) >= 1
    exprs = [r.expression for r in redundancies]
    # Root addition or multiplication is identified
    assert any("+" in e or "*" in e for e in exprs)
    assert redundancies[0].operations_saved >= 1


def test_report_markdown_and_plain_text_export():
    """Verify Markdown and plain-text export strings are properly formatted."""
    code = "a = b + c * 2; d = b + c * 2"
    opt = Optimizer(parse_source(code))
    res = opt.optimize()

    reporter = ReportGenerator(res)
    md = reporter.to_markdown()
    txt = reporter.to_plain_text()

    assert "# ExprDAG Optimizer - Compiler Optimization Report" in md
    assert "## 1. Executive Summary & Metrics" in md
    assert "## 4. Optimized Code Output" in md
    assert "Three-Address Code (3AC)" in md

    assert "EXPRDAG OPTIMIZER - COMPILER OPTIMIZATION REPORT" in txt
    assert "Operations Before :" in txt
    assert "Percentage Saved  :" in txt

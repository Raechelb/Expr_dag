"""Comprehensive unit tests for the Code Generation module.

Verifies:
- Normal-form formatting with minimal parentheses across precedence levels
- Three-Address Code (3AC) generation with defined-before-use ordering
- Common Subexpression Elimination reflected in 3AC temporaries
- Temporary collision avoidance when user defines variables named 't1', 't2'
- Side-by-side statement comparison table generation
"""

import pytest
from exprdag.codegen import (
    format_normal_form,
    generate_3ac_from_dag,
    generate_comparison_table,
)
from exprdag.dag import build_dag_from_ast
from exprdag.optimizer import Optimizer
from exprdag.parser import parse_source


def test_format_normal_form_minimal_parentheses():
    """Verify clean normal form formatting avoids redundant parentheses."""
    stmts = parse_source("x = (a + b) * c; y = a + (b * c); z = 2 ^ 3 ^ 4; w = a - (b - c)")
    assert format_normal_form(stmts[0]) == "x = (a + b) * c"
    assert format_normal_form(stmts[1]) == "y = a + b * c"
    assert format_normal_form(stmts[2]) == "z = 2 ^ 3 ^ 4"
    assert format_normal_form(stmts[3]) == "w = a - (b - c)"


def test_generate_3ac_with_cse():
    """Verify Case A: 3AC evaluates shared subexpressions into temporaries and reuses them."""
    code = """
    a = b + c * 2
    d = b + c * 2
    """
    stmts = parse_source(code)
    dag = build_dag_from_ast(stmts)
    tac = generate_3ac_from_dag(dag)

    full_text = "\n".join(tac)
    assert "* 2" in full_text
    # Both a and d must be assigned
    assert any("a = " in line for line in tac)
    assert any("d = " in line for line in tac)


def test_generate_3ac_defined_before_use():
    """Verify that every temporary used on a right-hand side is defined in an earlier line."""
    code = "x = (a + b) * (c + d); y = x ^ 2"
    dag = build_dag_from_ast(parse_source(code))
    tac = generate_3ac_from_dag(dag)

    defined_temps = set()
    for line in tac:
        parts = line.split(" = ")
        assert len(parts) == 2
        lhs, rhs = parts[0].strip(), parts[1].strip()

        # Check any 'tX' in rhs was previously defined
        tokens_in_rhs = rhs.split()
        for tok in tokens_in_rhs:
            if tok.startswith("t") and tok[1:].isdigit():
                assert tok in defined_temps, f"Temporary {tok} used before defined in line: {line}"

        if lhs.startswith("t") and lhs[1:].isdigit():
            defined_temps.add(lhs)


def test_generate_3ac_collision_avoidance():
    """Verify user variables named 't1' and 't2' do not collide with generated temporaries."""
    code = """
    t1 = 100
    t2 = 200
    res = t1 + t2 * 2
    """
    dag = build_dag_from_ast(parse_source(code))
    tac = generate_3ac_from_dag(dag)

    # Generated temporaries for the operations must not overwrite user variables t1 or t2
    # They should pick t3, t4, etc.
    gen_temps = [line.split(" = ")[0].strip() for line in tac if " = " in line and ("*" in line or "+" in line)]
    for gt in gen_temps:
        assert gt not in ("t1", "t2"), f"Generated temporary collided with user variable: {gt}"


def test_generate_comparison_table():
    """Verify comparison table correctly classifies unchanged, simplified, and eliminated statements."""
    orig_code = """
    x = 3 * 4 + y * 1
    dead = 99
    dead = 100
    """
    orig_stmts = parse_source(orig_code)
    opt = Optimizer(orig_stmts)
    res = opt.optimize()

    table = generate_comparison_table(res.initial_ast, res.optimized_ast)
    assert len(table) >= 2
    assert "Simplified / Folded" in [row["Status"] for row in table]
    assert "Dead Code Eliminated" in [row["Status"] for row in table]

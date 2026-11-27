"""Comprehensive unit tests for the Optimizer module.

Verifies:
- Prompt Case A: Common Subexpression Elimination (multiline and semicolon syntax)
- Prompt Case B: Constant folding and algebraic simplification (x = 3 * 4 + y * 1 -> x = 12 + y)
- Prompt Case C: Variable reassignment does not incorrectly merge expressions
- Prompt Case D: Self-subtraction identity (a = x - x -> a = 0)
- Prompt Case E: Division-by-zero guard (warning emitted, expression preserved)
- Fixed-point multi-pass convergence (e.g. (2 - 2) * y -> 0)
- All individual algebraic identities (0, 1, self-cancellation, powers, double negation)
- Dead-Code Elimination (pruning overwritten assignments while preserving outputs)
- Optimization stability and step snapshot immutability
"""

import pytest
from exprdag.optimizer import Optimizer, count_ast_operations
from exprdag.parser import parse_source


def test_optimizer_case_a_cse_multiline_and_semicolon():
    """Verify Case A: CSE works for multiline and semicolon-separated statements."""
    code_multiline = """
    a = b + c * 2
    d = b + c * 2
    """
    res1 = Optimizer(parse_source(code_multiline)).optimize()
    assert res1.initial_dag.statements[0].node is res1.initial_dag.statements[1].node
    cse_steps = [s for s in res1.steps if s.phase == "Common Subexpression Elimination"]
    assert len(cse_steps) >= 1

    code_semicolon = "a = b + c * 2; d = b + c * 2"
    res2 = Optimizer(parse_source(code_semicolon)).optimize()
    assert res2.initial_dag.statements[0].node is res2.initial_dag.statements[1].node


def test_optimizer_case_b_folding_and_algebraic():
    """Verify Case B: 'x = 3 * 4 + y * 1' simplifies to 'x = 12 + y'."""
    stmts = parse_source("x = 3 * 4 + y * 1")
    opt = Optimizer(stmts)
    res = opt.optimize()

    assert len(res.optimized_ast) == 1
    final_stmt = res.optimized_ast[0]
    out_str = final_stmt.to_string()
    assert "12" in out_str and "y" in out_str and "*" not in out_str
    assert res.ops_before == 3  # (3*4) + (y*1)
    assert res.ops_after == 1   # 12 + y


def test_optimizer_case_c_reassignment_isolation():
    """Verify Case C: 'a = b + c; b = 5; d = b + c' preserves independence of expressions."""
    code = """
    a = b + c
    b = 5
    d = b + c
    """
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    # In the initial DAG, first and third additions are distinct nodes
    first_node = res.initial_dag.statements[0].node
    third_node = res.initial_dag.statements[2].node
    assert first_node is not third_node


def test_optimizer_case_d_self_subtraction():
    """Verify Case D: 'a = x - x' simplifies to 'a = 0'."""
    stmts = parse_source("a = x - x")
    opt = Optimizer(stmts)
    res = opt.optimize()

    assert len(res.optimized_ast) == 1
    assert res.optimized_ast[0].to_string() == "a = 0"
    assert res.ops_after == 0


def test_optimizer_case_e_division_by_zero_guard():
    """Verify Case E: 'x = 10 / 0' emits a compiler warning and does not fold."""
    stmts = parse_source("x = 10 / 0")
    opt = Optimizer(stmts)
    res = opt.optimize()

    assert len(res.warnings) > 0
    assert any("Division by zero" in w for w in res.warnings)
    assert res.optimized_ast[0].to_string() == "x = (10 / 0)"
    assert res.ops_after == 1


def test_optimizer_fixed_point_chain():
    """Verify fixed-point passes simplify cascading expressions: x = (5 - 5) * y -> 0."""
    stmts = parse_source("x = (5 - 5) * y")
    opt = Optimizer(stmts)
    res = opt.optimize()

    assert res.optimized_ast[0].to_string() == "x = 0"
    assert res.ops_after == 0


def test_optimizer_algebraic_identities_full():
    """Verify all algebraic identities: +0, 0+, -0, 0-x, *1, 1*, *0, 0*, /1, ^1, ^0, 1^, -(-x)."""
    code = """
    a = x + 0
    b = 0 + y
    c = z - 0
    d = 0 - k
    e = w * 1
    f = 1 * m
    g = n * 0
    h = 0 * p
    i = q / 1
    j = r ^ 1
    k = s ^ 0
    l = 1 ^ t
    m = -(-u)
    n = +(v)
    """
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    out = {s.target: s.expr.to_string() for s in res.optimized_ast}
    assert out["a"] == "x"
    assert out["b"] == "y"
    assert out["c"] == "z"
    assert out["d"] == "-k"
    assert out["e"] == "w"
    assert out["f"] == "m"
    assert out["g"] == "0"
    assert out["h"] == "0"
    assert out["i"] == "q"
    assert out["j"] == "r"
    assert out["k"] == "1"
    assert out["l"] == "1"
    assert out["m"] == "u"
    assert out["n"] == "v"


def test_optimizer_dead_code_elimination():
    """Verify dead-code elimination removes overwritten assignments but preserves dependencies."""
    code = """
    x = 10 + 20
    x = 5
    y = x + 1
    """
    stmts = parse_source(code)
    opt = Optimizer(stmts)
    res = opt.optimize()

    # The first assignment `x = 10 + 20` was overwritten without being read, so it is pruned
    targets = [s.target for s in res.optimized_ast]
    assert targets.count("x") == 1
    assert targets == ["x", "y"]


def test_optimizer_snapshot_immutability():
    """Verify earlier optimization step snapshots remain unaltered by later mutations."""
    code = "a = 3 * 4; b = a + 0"
    opt = Optimizer(parse_source(code))
    res = opt.optimize()

    # Step 0 (baseline) must have the original 3 * 4 operator node
    step0_ops = res.steps[0].dag_snapshot.count_operations()
    final_ops = res.optimized_dag.count_operations()
    assert step0_ops > final_ops


def test_optimizer_empty_program():
    """Verify empty program optimizes without errors."""
    opt = Optimizer([])
    res = opt.optimize()
    assert res.ops_before == 0
    assert res.ops_after == 0
    assert len(res.steps) == 0

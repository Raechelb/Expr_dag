"""Comprehensive unit tests for the Parser module.

Verifies:
- Simple and complex assignments
- Operator precedence (*, / over +, -; ^ over *, /)
- Left-associativity for subtraction and division
- Right-associativity for exponentiation (^)
- Unary minus and parentheses
- Mathematical interaction of unary minus and exponentiation (-2^2 vs (-2)^2)
- Multi-statement programs (newlines and semicolons)
- Diagnostic error reporting with line and col (unclosed parens, unexpected tokens)
- Invalid assignment detection (5 = 10, a + 2 = 5)
- Recursion / excessive nesting depth guard
- Empty program handling
"""

import pytest
from exprdag.parser import (
    AssignNode,
    BinOpNode,
    NumNode,
    ParseError,
    UnaryOpNode,
    VarNode,
    parse_source,
)


def test_parse_simple_assignment():
    """Verify parsing of simple assignment statement."""
    stmts = parse_source("a = b + 5")
    assert len(stmts) == 1
    assert isinstance(stmts[0], AssignNode)
    assert stmts[0].target == "a"
    expr = stmts[0].expr
    assert isinstance(expr, BinOpNode)
    assert expr.op == "+"
    assert isinstance(expr.left, VarNode) and expr.left.name == "b"
    assert isinstance(expr.right, NumNode) and expr.right.value == 5


def test_parse_precedence_mul_over_add():
    """Verify multiplication has higher precedence than addition: a + b * c."""
    stmts = parse_source("x = a + b * c")
    expr = stmts[0].expr
    assert expr.op == "+"
    assert isinstance(expr.left, VarNode) and expr.left.name == "a"
    assert isinstance(expr.right, BinOpNode)
    assert expr.right.op == "*"
    assert expr.right.left.name == "b"
    assert expr.right.right.name == "c"


def test_parse_left_associativity_sub_and_div():
    """Verify left-associativity: a - b - c is (a - b) - c; a / b / c is (a / b) / c."""
    stmts_sub = parse_source("x = a - b - c")
    expr_sub = stmts_sub[0].expr
    assert expr_sub.op == "-"
    assert isinstance(expr_sub.left, BinOpNode) and expr_sub.left.op == "-"
    assert isinstance(expr_sub.right, VarNode) and expr_sub.right.name == "c"

    stmts_div = parse_source("y = a / b / c")
    expr_div = stmts_div[0].expr
    assert expr_div.op == "/"
    assert isinstance(expr_div.left, BinOpNode) and expr_div.left.op == "/"
    assert isinstance(expr_div.right, VarNode) and expr_div.right.name == "c"


def test_parse_power_right_associativity():
    """Verify exponentiation is right-associative: 2 ^ 3 ^ 4 is 2 ^ (3 ^ 4)."""
    stmts = parse_source("x = 2 ^ 3 ^ 4")
    expr = stmts[0].expr
    assert expr.op == "^"
    assert expr.left.value == 2
    assert isinstance(expr.right, BinOpNode)
    assert expr.right.op == "^"
    assert expr.right.left.value == 3
    assert expr.right.right.value == 4


def test_parse_unary_minus_and_exponentiation_convention():
    """Verify mathematical convention: -2^2 is -(2^2) while (-2)^2 has -2 as base."""
    # 1. -2 ^ 2
    stmts1 = parse_source("x = -2 ^ 2")
    expr1 = stmts1[0].expr
    assert isinstance(expr1, UnaryOpNode)
    assert expr1.op == "-"
    assert isinstance(expr1.operand, BinOpNode)
    assert expr1.operand.op == "^"
    assert expr1.operand.left.value == 2
    assert expr1.operand.right.value == 2

    # 2. (-2) ^ 2
    stmts2 = parse_source("y = (-2) ^ 2")
    expr2 = stmts2[0].expr
    assert isinstance(expr2, BinOpNode)
    assert expr2.op == "^"
    assert isinstance(expr2.left, UnaryOpNode) and expr2.left.op == "-"
    assert expr2.right.value == 2


def test_parse_unary_minus_negative_exponent():
    """Verify 2 ^ -2 parses correctly as 2 ^ (-2)."""
    stmts = parse_source("x = 2 ^ -2")
    expr = stmts[0].expr
    assert isinstance(expr, BinOpNode)
    assert expr.op == "^"
    assert expr.left.value == 2
    assert isinstance(expr.right, UnaryOpNode) and expr.right.op == "-"
    assert expr.right.operand.value == 2


def test_parse_multiple_statements_newlines_and_semicolons():
    """Verify parsing multiple statements delimited by newlines and semicolons."""
    code = """
    a = b + c * 2
    d = b + c * 2; e = 10
    """
    stmts = parse_source(code)
    assert len(stmts) == 3
    assert [s.target for s in stmts] == ["a", "d", "e"]


def test_parse_malformed_unclosed_parenthesis():
    """Verify prompt Case E: a = (b + displays diagnostic with line and column."""
    with pytest.raises(ParseError) as exc_info:
        parse_source("a = (b + ")
    err = str(exc_info.value)
    assert "Syntax error" in err
    assert exc_info.value.line == 1
    assert exc_info.value.col >= 7


def test_parse_unexpected_closing_paren():
    """Verify unexpected closing parenthesis raises diagnostic error."""
    with pytest.raises(ParseError) as exc_info:
        parse_source("x = a + )")
    assert "Unexpected ')'" in str(exc_info.value)
    assert exc_info.value.line == 1


def test_parse_invalid_assignment():
    """Verify invalid assignment targets (e.g. literals or complex expressions) are rejected."""
    with pytest.raises(ParseError) as exc_info1:
        parse_source("5 = 10")
    assert "Invalid assignment target" in str(exc_info1.value)

    with pytest.raises(ParseError) as exc_info2:
        parse_source("a + 2 = 5")
    assert "Invalid assignment target" in str(exc_info2.value)


def test_parse_excessive_nesting_depth_guard():
    """Verify parser rejects excessive nesting gracefully instead of Python RecursionError."""
    # Construct 120 layers of parentheses
    deep_expr = "(" * 120 + "x" + ")" * 120
    with pytest.raises(ParseError) as exc_info:
        parse_source(deep_expr)
    assert "Maximum expression nesting depth" in str(exc_info.value)


def test_parse_empty_source():
    """Verify empty source returns empty list of statements."""
    assert parse_source("") == []
    assert parse_source("   \n\n  ; ; \n") == []

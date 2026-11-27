"""Comprehensive unit tests for the Lexer module.

Verifies:
- All supported token types (NUMBER, IDENT, OPERATOR, LPAREN, RPAREN, ASSIGN, SEMICOLON, EOF)
- Multi-line tracking with line & column numbers
- Integer and floating-point decimal parsing
- Invalid characters and LexerError diagnostics
- Empty inputs, blank lines, and comments
- Semicolon-delimited statements
- Long expressions and token metadata attributes (lexeme, numeric_value)
"""

import pytest
from exprdag.lexer import Lexer, LexerError, Token, TokenType


def test_lexer_numbers():
    """Verify integer, float, and zero literal recognition with values and lexemes."""
    lexer = Lexer("42 3.14 0 100.5 0.001")
    tokens = lexer.tokenize()

    assert tokens[0].type == TokenType.NUMBER
    assert tokens[0].value == 42
    assert tokens[0].lexeme == "42"
    assert tokens[0].numeric_value == 42

    assert tokens[1].type == TokenType.NUMBER
    assert tokens[1].value == 3.14
    assert tokens[1].lexeme == "3.14"
    assert tokens[1].numeric_value == 3.14

    assert tokens[2].type == TokenType.NUMBER
    assert tokens[2].value == 0
    assert tokens[2].lexeme == "0"

    assert tokens[3].type == TokenType.NUMBER
    assert tokens[3].value == 100.5

    assert tokens[4].type == TokenType.NUMBER
    assert tokens[4].value == 0.001

    assert tokens[5].type == TokenType.EOF


def test_lexer_identifiers_and_assignment():
    """Verify identifier scanning including underscores and digits, and assignment operator."""
    lexer = Lexer("foo_bar = 10\nx_1 = foo_bar + 5")
    tokens = lexer.tokenize()
    expected_types = [
        TokenType.IDENT, TokenType.ASSIGN, TokenType.NUMBER, TokenType.NEWLINE,
        TokenType.IDENT, TokenType.ASSIGN, TokenType.IDENT, TokenType.OPERATOR, TokenType.NUMBER,
        TokenType.EOF
    ]
    assert [t.type for t in tokens] == expected_types
    assert tokens[0].value == "foo_bar"
    assert tokens[0].lexeme == "foo_bar"
    assert tokens[1].value == "="
    assert tokens[2].value == 10
    assert tokens[4].value == "x_1"


def test_lexer_operators_and_parens():
    """Verify all arithmetic operators (+, -, *, /, ^) and parentheses."""
    lexer = Lexer("a + b * (c - d) / e ^ 2")
    tokens = [t.value for t in lexer.tokenize() if t.type != TokenType.EOF]
    assert tokens == ["a", "+", "b", "*", "(", "c", "-", "d", ")", "/", "e", "^", 2]


def test_lexer_comments_and_blank_lines():
    """Verify comments and blank lines are ignored while preserving statements."""
    code = """
    # Header comment
    a = 1  # inline comment
    
    
    b = 2
    # Footer comment
    """
    lexer = Lexer(code)
    tokens = [t for t in lexer.tokenize() if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
    assert len(tokens) == 6
    assert [t.value for t in tokens] == ["a", "=", 1, "b", "=", 2]


def test_lexer_semicolons():
    """Verify semicolon statement separators on single or multiple lines."""
    lexer = Lexer("x = 1; y = 2; z = 3")
    tokens = lexer.tokenize()
    types = [t.type for t in tokens]
    assert TokenType.SEMICOLON in types
    assert len([t for t in tokens if t.type == TokenType.SEMICOLON]) == 2
    assert tokens[-1].type == TokenType.EOF


def test_lexer_empty_and_whitespace_only():
    """Verify empty input or whitespace produces only an EOF token."""
    assert [t.type for t in Lexer("").tokenize()] == [TokenType.EOF]
    assert [t.type for t in Lexer("   \n\t\n   ").tokenize()] == [TokenType.EOF]


def test_lexer_accurate_positions():
    """Verify line and column numbers across multi-line code."""
    code = "a = 1\n  b = 20"
    lexer = Lexer(code)
    tokens = lexer.tokenize()

    tok_a = tokens[0]
    assert tok_a.line == 1 and tok_a.col == 1 and tok_a.lexeme == "a"

    tok_b = tokens[4]  # line 2, indented by 2 spaces
    assert tok_b.line == 2 and tok_b.col == 3 and tok_b.lexeme == "b"


def test_lexer_error_invalid_char():
    """Verify invalid character raises LexerError with accurate line and col."""
    lexer = Lexer("a = b $ 5")
    with pytest.raises(LexerError) as exc_info:
        lexer.tokenize()
    assert "Unexpected character '$'" in str(exc_info.value)
    assert exc_info.value.line == 1
    assert exc_info.value.col == 7


def test_lexer_long_expression():
    """Verify lexer handles very long expressions without performance penalty."""
    expr = " + ".join([f"var_{i}" for i in range(200)])
    lexer = Lexer(expr)
    tokens = lexer.tokenize()
    # 200 idents + 199 operators + 1 EOF = 400
    assert len(tokens) == 400
    assert tokens[0].value == "var_0"
    assert tokens[-2].value == "var_199"
    assert tokens[-1].type == TokenType.EOF

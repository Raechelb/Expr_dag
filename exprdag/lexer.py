"""Lexer module for ExprDAG Optimizer.

Converts raw input text into a sequence of lexical tokens.
Tracks line and column numbers for precise syntax error reporting.
"""

from dataclasses import dataclass
from enum import Enum, auto
from typing import List, Optional, Union


class TokenType(Enum):
    NUMBER = auto()
    IDENT = auto()
    OPERATOR = auto()
    ASSIGN = auto()
    LPAREN = auto()
    RPAREN = auto()
    NEWLINE = auto()
    SEMICOLON = auto()
    EOF = auto()


@dataclass
class Token:
    """Represents a lexical token with source location and value metadata."""
    type: TokenType
    value: Union[int, float, str]
    line: int
    col: int
    lexeme: str = ""
    numeric_value: Optional[Union[int, float]] = None

    def __post_init__(self):
        if not self.lexeme:
            self.lexeme = str(self.value)
        if self.numeric_value is None and isinstance(self.value, (int, float)):
            self.numeric_value = self.value

    def __repr__(self) -> str:
        return f"Token({self.type.name}, lexeme={self.lexeme!r}, val={self.value!r}, line={self.line}, col={self.col})"


class LexerError(Exception):
    """Raised when an unrecognized character or lexical violation is encountered."""
    def __init__(self, message: str, line: int, col: int):
        super().__init__(f"Lexer error at line {line}, col {col}: {message}")
        self.message = message
        self.line = line
        self.col = col


class Lexer:
    """Scans arithmetic and assignment statements into tokens."""

    VALID_OPERATORS = set("+-*/^")

    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.line = 1
        self.col = 1
        self.length = len(text)

    def current_char(self) -> Optional[str]:
        if self.pos < self.length:
            return self.text[self.pos]
        return None

    def peek(self, offset: int = 1) -> Optional[str]:
        idx = self.pos + offset
        if idx < self.length:
            return self.text[idx]
        return None

    def advance(self) -> Optional[str]:
        ch = self.current_char()
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def skip_whitespace_and_comments(self) -> None:
        """Skip horizontal whitespace and comments (# ...). Newlines are preserved."""
        while self.current_char() is not None:
            ch = self.current_char()
            if ch in " \t\r":
                self.advance()
            elif ch == "#":
                # Comment line: consume until newline or EOF
                while self.current_char() is not None and self.current_char() != "\n":
                    self.advance()
            else:
                break

    def read_number(self) -> Token:
        """Scans an integer or floating-point number literal."""
        start_col = self.col
        start_line = self.line
        num_str = ""
        has_dot = False

        while self.current_char() is not None:
            ch = self.current_char()
            if ch.isdigit():
                num_str += ch
                self.advance()
            elif ch == "." and not has_dot:
                # Check if followed by digit
                nxt = self.peek()
                if nxt is not None and nxt.isdigit():
                    has_dot = True
                    num_str += ch
                    self.advance()
                else:
                    break
            else:
                break

        val: Union[int, float] = float(num_str) if has_dot else int(num_str)
        return Token(
            type=TokenType.NUMBER,
            value=val,
            line=start_line,
            col=start_col,
            lexeme=num_str,
            numeric_value=val
        )

    def read_identifier(self) -> Token:
        """Scans variable identifiers starting with [a-zA-Z_]."""
        start_col = self.col
        start_line = self.line
        ident_str = ""

        while self.current_char() is not None:
            ch = self.current_char()
            if ch.isalnum() or ch == "_":
                ident_str += ch
                self.advance()
            else:
                break

        return Token(
            type=TokenType.IDENT,
            value=ident_str,
            line=start_line,
            col=start_col,
            lexeme=ident_str
        )

    def tokenize(self) -> List[Token]:
        """Converts the entire input text into a list of tokens ending with EOF."""
        tokens: List[Token] = []

        while self.current_char() is not None:
            self.skip_whitespace_and_comments()
            ch = self.current_char()
            if ch is None:
                break

            cur_line = self.line
            cur_col = self.col

            if ch == "\n":
                # Emit a newline token only if previous token was not already a statement delimiter
                if tokens and tokens[-1].type not in (TokenType.NEWLINE, TokenType.SEMICOLON):
                    tokens.append(Token(TokenType.NEWLINE, "\n", cur_line, cur_col, lexeme="\n"))
                self.advance()
            elif ch == ";":
                if tokens and tokens[-1].type not in (TokenType.NEWLINE, TokenType.SEMICOLON):
                    tokens.append(Token(TokenType.SEMICOLON, ";", cur_line, cur_col, lexeme=";"))
                self.advance()
            elif ch.isdigit():
                tokens.append(self.read_number())
            elif ch.isalpha() or ch == "_":
                tokens.append(self.read_identifier())
            elif ch == "=":
                tokens.append(Token(TokenType.ASSIGN, "=", cur_line, cur_col, lexeme="="))
                self.advance()
            elif ch == "(":
                tokens.append(Token(TokenType.LPAREN, "(", cur_line, cur_col, lexeme="("))
                self.advance()
            elif ch == ")":
                tokens.append(Token(TokenType.RPAREN, ")", cur_line, cur_col, lexeme=")"))
                self.advance()
            elif ch in self.VALID_OPERATORS:
                tokens.append(Token(TokenType.OPERATOR, ch, cur_line, cur_col, lexeme=ch))
                self.advance()
            else:
                raise LexerError(f"Unexpected character '{ch}'", cur_line, cur_col)

        # Remove trailing statement delimiters if present before EOF
        while tokens and tokens[-1].type in (TokenType.NEWLINE, TokenType.SEMICOLON):
            tokens.pop()

        tokens.append(Token(TokenType.EOF, "", self.line, self.col, lexeme=""))
        return tokens

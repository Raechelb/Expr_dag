"""Parser module for ExprDAG Optimizer.

Recursive-descent parser that constructs an Abstract Syntax Tree (AST)
from a stream of tokens. Supports operator precedence, unary minus,
exponentiation, assignment, nesting depth limits, and descriptive syntax errors.
"""

from dataclasses import dataclass
from typing import List, Optional, Union

from exprdag.lexer import Lexer, Token, TokenType


class ParseError(Exception):
    """Raised when syntax parsing encounters an invalid construct."""
    def __init__(self, message: str, line: int, col: int):
        super().__init__(f"Syntax error at line {line}, col {col}: {message}")
        self.message = message
        self.line = line
        self.col = col


# ============================================================================
# AST Node Classes
# ============================================================================

class ASTNode:
    """Base class for all AST nodes."""
    line: int
    col: int

    def to_string(self) -> str:
        raise NotImplementedError


@dataclass
class NumNode(ASTNode):
    value: Union[int, float]
    line: int
    col: int

    def to_string(self) -> str:
        return str(self.value)

    def __repr__(self) -> str:
        return f"NumNode({self.value})"


@dataclass
class VarNode(ASTNode):
    name: str
    line: int
    col: int

    def to_string(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"VarNode({self.name})"


@dataclass
class UnaryOpNode(ASTNode):
    op: str
    operand: ASTNode
    line: int
    col: int

    def to_string(self) -> str:
        inner = self.operand.to_string()
        if isinstance(self.operand, BinOpNode):
            return f"{self.op}({inner})"
        return f"{self.op}{inner}"

    def __repr__(self) -> str:
        return f"UnaryOpNode({self.op!r}, {self.operand!r})"


@dataclass
class BinOpNode(ASTNode):
    op: str
    left: ASTNode
    right: ASTNode
    line: int
    col: int

    def to_string(self) -> str:
        return f"({self.left.to_string()} {self.op} {self.right.to_string()})"

    def __repr__(self) -> str:
        return f"BinOpNode({self.op!r}, {self.left!r}, {self.right!r})"


@dataclass
class AssignNode(ASTNode):
    target: str
    expr: ASTNode
    line: int
    col: int

    def to_string(self) -> str:
        return f"{self.target} = {self.expr.to_string()}"

    def __repr__(self) -> str:
        return f"AssignNode({self.target!r}, {self.expr!r})"


# ============================================================================
# Recursive Descent Parser
# ============================================================================

class Parser:
    """Parses token stream into AST statement nodes using recursive descent."""

    MAX_DEPTH = 100

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.depth = 0

    @property
    def current_token(self) -> Token:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]

    def peek(self, offset: int = 1) -> Token:
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return self.tokens[-1]

    def advance(self) -> Token:
        tok = self.current_token
        if self.pos < len(self.tokens):
            self.pos += 1
        return tok

    def match(self, token_type: TokenType, value: Optional[str] = None) -> bool:
        """Check if current token matches type and optional value."""
        tok = self.current_token
        if tok.type != token_type:
            return False
        if value is not None and tok.value != value:
            return False
        return True

    def consume(self, token_type: TokenType, value: Optional[str] = None, error_msg: Optional[str] = None) -> Token:
        """Consume current token if matching, else raise ParseError."""
        tok = self.current_token
        if self.match(token_type, value):
            return self.advance()
        msg = error_msg or f"Expected token {token_type.name} (got {tok.type.name} '{tok.value}')"
        raise ParseError(msg, tok.line, tok.col)

    def parse(self) -> List[ASTNode]:
        """Parses a full program containing zero or more statements."""
        statements: List[ASTNode] = []

        # Skip leading delimiters
        while self.match(TokenType.NEWLINE) or self.match(TokenType.SEMICOLON):
            self.advance()

        while not self.match(TokenType.EOF):
            stmt = self.parse_statement()
            statements.append(stmt)

            # Consume delimiters between statements
            delim_found = False
            while self.match(TokenType.NEWLINE) or self.match(TokenType.SEMICOLON):
                delim_found = True
                self.advance()

            # If not EOF and no delimiter was consumed, that's a syntax error
            if not self.match(TokenType.EOF) and not delim_found:
                tok = self.current_token
                raise ParseError(
                    f"Unexpected token '{tok.value}'. Statements must be separated by newlines or semicolons.",
                    tok.line,
                    tok.col
                )

        return statements

    def parse_statement(self) -> ASTNode:
        """Parse an assignment statement or standalone expression."""
        tok = self.current_token

        # Check for assignment starting with '=' without identifier
        if tok.type == TokenType.ASSIGN:
            raise ParseError("Missing variable identifier before '=' in assignment", tok.line, tok.col)

        # Check for assignment: IDENT followed by ASSIGN ('=')
        if tok.type == TokenType.IDENT and self.peek().type == TokenType.ASSIGN:
            var_tok = self.advance()  # consume IDENT
            self.advance()            # consume '='
            expr = self.parse_expr()
            return AssignNode(target=str(var_tok.value), expr=expr, line=var_tok.line, col=var_tok.col)

        # Standalone expression or invalid assignment
        expr = self.parse_expr()

        # Check if an illegal '=' follows an expression, e.g. a + 2 = 5
        if self.match(TokenType.ASSIGN):
            assign_tok = self.current_token
            raise ParseError(
                f"Invalid assignment target at line {assign_tok.line}, col {assign_tok.col}: left-hand side must be a single variable name",
                assign_tok.line,
                assign_tok.col
            )

        return expr

    def parse_expr(self) -> ASTNode:
        """Entry point for expression parsing (lowest precedence: addition/subtraction)."""
        if self.depth > self.MAX_DEPTH:
            tok = self.current_token
            raise ParseError(
                f"Maximum expression nesting depth ({self.MAX_DEPTH}) exceeded; nesting is too deep.",
                tok.line,
                tok.col
            )
        self.depth += 1
        try:
            return self.parse_additive()
        finally:
            self.depth -= 1

    def parse_additive(self) -> ASTNode:
        """Additive: left-associative + and -"""
        node = self.parse_multiplicative()

        while self.match(TokenType.OPERATOR, "+") or self.match(TokenType.OPERATOR, "-"):
            op_tok = self.advance()
            right = self.parse_multiplicative()
            node = BinOpNode(op=str(op_tok.value), left=node, right=right, line=op_tok.line, col=op_tok.col)

        return node

    def parse_multiplicative(self) -> ASTNode:
        """Multiplicative: left-associative * and /"""
        node = self.parse_unary()

        while self.match(TokenType.OPERATOR, "*") or self.match(TokenType.OPERATOR, "/"):
            op_tok = self.advance()
            right = self.parse_unary()
            node = BinOpNode(op=str(op_tok.value), left=node, right=right, line=op_tok.line, col=op_tok.col)

        return node

    def parse_unary(self) -> ASTNode:
        """Unary operators: + and -"""
        if self.match(TokenType.OPERATOR, "+") or self.match(TokenType.OPERATOR, "-"):
            op_tok = self.advance()
            operand = self.parse_unary()
            return UnaryOpNode(op=str(op_tok.value), operand=operand, line=op_tok.line, col=op_tok.col)

        return self.parse_power()

    def parse_power(self) -> ASTNode:
        """Exponentiation: right-associative ^"""
        node = self.parse_primary()

        if self.match(TokenType.OPERATOR, "^"):
            op_tok = self.advance()
            # Right-associativity via recursive call to parse_unary
            right = self.parse_unary()
            return BinOpNode(op="^", left=node, right=right, line=op_tok.line, col=op_tok.col)

        return node

    def parse_primary(self) -> ASTNode:
        """Primary expressions: numbers, identifiers, and parenthesized expressions."""
        tok = self.current_token

        if tok.type == TokenType.NUMBER:
            self.advance()
            return NumNode(value=tok.value, line=tok.line, col=tok.col)

        if tok.type == TokenType.IDENT:
            self.advance()
            return VarNode(name=str(tok.value), line=tok.line, col=tok.col)

        if tok.type == TokenType.LPAREN:
            lparen_tok = self.advance()
            expr = self.parse_expr()
            if not self.match(TokenType.RPAREN):
                curr = self.current_token
                if curr.type == TokenType.EOF:
                    raise ParseError(
                        f"Unexpected end of input at line {curr.line}, col {curr.col}: expected ')' to close '(' from line {lparen_tok.line}, col {lparen_tok.col}.",
                        curr.line,
                        curr.col
                    )
                else:
                    raise ParseError(
                        f"Expected ')' to close '(' from line {lparen_tok.line}, col {lparen_tok.col}, but got '{curr.value}'",
                        curr.line,
                        curr.col
                    )
            self.advance()  # consume ')'
            return expr

        if tok.type == TokenType.RPAREN:
            raise ParseError(f"Unexpected ')' at line {tok.line}, col {tok.col}", tok.line, tok.col)

        if tok.type == TokenType.EOF:
            raise ParseError(f"Unexpected end of input at line {tok.line}, col {tok.col}: expected an expression or operand.", tok.line, tok.col)

        if tok.type == TokenType.OPERATOR:
            raise ParseError(f"Unexpected operator '{tok.value}' without left operand", tok.line, tok.col)

        raise ParseError(f"Unexpected token '{tok.value}'", tok.line, tok.col)


def parse_source(source_code: str) -> List[ASTNode]:
    """Helper function to tokenize and parse source string."""
    tokens = Lexer(source_code).tokenize()
    parser = Parser(tokens)
    return parser.parse()

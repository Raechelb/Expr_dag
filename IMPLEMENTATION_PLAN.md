# ExprDAG Optimizer — Implementation Plan & Technical Specification

> **Project Name:** ExprDAG Optimizer: Expression Simplifier and Optimizer with Step-by-Step DAG Visualization  
> **Subject Domain:** Compiler Design — Code Optimization Phase  
> **Target Audience:** Students, Instructors, Viva Examiners, and Software Engineers  
> **Status:** Pending User Approval (Phase 1)

---

## 1. Executive Summary & Architectural Overview

The **ExprDAG Optimizer** is an educational, production-grade compiler optimization workbench designed to demonstrate intermediate code generation, value numbering, Directed Acyclic Graph (DAG) construction, classical machine-independent optimizations, and Three-Address Code (3AC) synthesis.

The system is constructed **from first principles** in pure Python 3.10+ without relying on black-box evaluation tools (`eval()`, `exec()`, `ast`, `sympy`). Every phase of the compiler pipeline—Lexical Analysis, Recursive Descent Parsing, DAG Construction, Discrete Optimization Passes, and Target Code Emission—is explicitly implemented and documented for clarity during academic demonstrations and vivas.

```mermaid
flowchart TD
    subgraph Frontend ["Frontend (Analysis)"]
        A["Source Code String<br><code>a = b + c * 2; ...</code>"] -->|Scanner| B["Lexer (lexer.py)<br>Token Stream with Line & Col"]
        B -->|Recursive Descent| C["Parser (parser.py)<br>Abstract Syntax Tree (AST)"]
    end

    subgraph Midend ["Midend (IR & Optimization)"]
        C -->|Hash-Consing & Versioning| D["DAG Builder (dag.py)<br>Value-Numbered DAG"]
        D -->|Discrete Passes| E["Optimizer Engine (optimizer.py)"]
        E -->|Pass 1| E1["Constant Folding<br>(Zero-div guarded)"]
        E1 -->|Pass 2| E2["Algebraic Simplification<br>(Identities for 0, 1, self-sub)"]
        E2 -->|Pass 3| E3["Common Subexpression<br>Elimination (CSE)"]
        E3 -->|Pass 4| E4["Dead-Code Elimination<br>(Liveness Analysis)"]
        E4 -->|Immutable Snapshots| F["Optimization History<br>Step-by-Step Audit Trail"]
    end

    subgraph Backend ["Backend & Presentation"]
        E4 -->|Topological Walk| G["Code Generator (codegen.py)<br>• Three-Address Code (3AC)<br>• Minimal-Parentheses Normal Form"]
        F -->|DOT Generation| H["Visualizer (visualizer.py)<br>• AST Tree Graph<br>• Value-Numbered DAG Graph<br>• Step Snapshots"]
        G -->|Metrics & Savings| I["Reporter (report.py)<br>Markdown & Plain-Text Export"]
        H --> J["Streamlit Web App (app.py)<br>6 Interactive Educational Tabs"]
        I --> J
    end
```

---

## 2. Module Responsibilities & System Architecture

| Module | File Path | Phase Responsibility | Core Public APIs / Data Structures |
| :--- | :--- | :--- | :--- |
| **Lexer** | `exprdag/lexer.py` | Lexical Analysis | `Token`, `TokenType`, `Lexer`, `LexerError` |
| **Parser** | `exprdag/parser.py` | Syntax Analysis & AST | `ASTNode`, `NumNode`, `VarNode`, `BinOpNode`, `UnaryOpNode`, `AssignNode`, `Parser`, `parse_source`, `ParseError` |
| **DAG** | `exprdag/dag.py` | Intermediate Representation & Value Numbering | `DAGNode`, `DAG`, `StatementRef`, `build_dag_from_ast` |
| **Optimizer** | `exprdag/optimizer.py` | Machine-Independent Optimizations | `Optimizer`, `OptimizationStep`, `OptimizationResult`, `count_ast_operations` |
| **Codegen** | `exprdag/codegen.py` | Code Generation (3AC & Normal Form) | `generate_3ac_from_dag`, `format_normal_form`, `generate_comparison_table` |
| **Visualizer** | `exprdag/visualizer.py` | Graphviz DOT Visualization | `generate_ast_dot`, `generate_dag_dot`, `escape_dot` |
| **Reporter** | `exprdag/report.py` | Metrics & Audit Reporting | `ReportGenerator`, `RedundancyInfo` |
| **Web UI** | `exprdag/app.py` | User Interface & State Management | Streamlit interactive reactive dashboard with 6 tabs & 5 presets |

---

## 3. Data Structures & Language Specification

### 3.1 Input Language Grammar

The language accepts straight-line assignment statements and standalone expressions separated by newlines or semicolons:

```ebnf
program        ::= ( statement ( ( '\n' | ';' )+ statement )* )? ( '\n' | ';' )* EOF
statement      ::= assignment | expr
assignment     ::= IDENT '=' expr
expr           ::= additive
additive       ::= multiplicative ( ( '+' | '-' ) multiplicative )*
multiplicative ::= unary ( ( '*' | '/' ) unary )*
unary          ::= ( '+' | '-' ) unary | power
power          ::= primary ( '^' unary )?
primary        ::= NUMBER | IDENT | '(' expr ')'
```

#### Operator Precedence and Associativity Table

| Precedence | Operators | Associativity | Description | Example Resolution |
| :---: | :---: | :---: | :--- | :--- |
| **1 (Highest)** | `( ... )` | Non-associative | Explicit grouping | `(a + b) * c` |
| **2** | `^` | **Right-associative** | Exponentiation | `2 ^ 3 ^ 4` $\to$ `2 ^ (3 ^ 4)` |
| **3** | Unary `+`, `-` | Prefix / Right | Negation & identity | `-2 ^ 2` $\to$ `-(2 ^ 2) = -4`, `(-2)^2` $\to$ `4` |
| **4** | `*`, `/` | **Left-associative** | Multiplication & division | `a / b * c` $\to$ `(a / b) * c` |
| **5 (Lowest)** | `+`, `-` | **Left-associative** | Addition & subtraction | `a - b - c` $\to$ `(a - b) - c` |

### 3.2 Token Representation (`lexer.py`)

Each token contains full source location metadata:
```python
@dataclass
class Token:
    type: TokenType
    value: Union[int, float, str]  # Lexeme or parsed literal
    line: int                      # 1-indexed source line
    col: int                       # 1-indexed source column
```
Supported token types: `NUMBER`, `IDENT`, `OPERATOR`, `LPAREN`, `RPAREN`, `ASSIGN`, `NEWLINE`, `SEMICOLON`, `EOF`.

### 3.3 Abstract Syntax Tree Nodes (`parser.py`)

Nodes derive from `ASTNode` and provide `line`, `col`, and `to_string()`:
- `NumNode(value: int | float)`
- `VarNode(name: str)`
- `UnaryOpNode(op: str, operand: ASTNode)`
- `BinOpNode(op: str, left: ASTNode, right: ASTNode)`
- `AssignNode(target: str, expr: ASTNode)`

### 3.4 Value-Numbered DAG Nodes (`dag.py`)

```python
@dataclass
class DAGNode:
    id: str                                         # Unique identifier (e.g. "N1", "N2")
    op: Optional[str] = None                        # Operator symbol ('+', '*', '-', '/', '^') or None for leaves
    value: Optional[Union[int, float, str]] = None  # Literal numeric value or initial variable identifier
    children: List[DAGNode] = field(default_factory=list) # Ordered child references (left, right)
    labels: List[str] = field(default_factory=list) # Variable names currently pointing to this node
    parents: List[DAGNode] = field(default_factory=list) # References from parent expressions
```

---

## 4. Deep-Dive: Core Compiler Algorithms

### 4.1 Value Numbering & Commutative Canonicalization

Value numbering associates every distinct computed value with a unique graph node:
1. **Constant Value Numbering**:
   - Signature: `("CONST", value)`
   - Numeric normalization: If a float represents an exact integer (e.g., `5.0`), it is canonicalized to `5` so `5` and `5.0` share the identical node.
2. **Variable Leaf Value Numbering**:
   - Signature: `("VAR_INIT", var_name)`
   - Represents the initial/input state of a variable prior to assignment.
3. **Operator Node Value Numbering (Hash Consing)**:
   - For commutative operators (`+`, `*`): Children are canonicalized by node ID:
     $$\text{if } left.id > right.id \implies \text{swap}(left, right)$$
     Thus, `a + b` and `b + a` produce the identical signature `("BINOP", "+", N_a, N_b)` and resolve to the exact same node.
   - For non-commutative operators (`-`, `/`, `^`): Operand order is strictly preserved.
   - Unary operators: Signature `("UNARY", op, operand.id)`.

### 4.2 Variable Reassignment & Versioning (Mandatory Correctness)

A common flaw in naive DAG builders is associating expressions by variable name rather than value version.

**The Problem:**
```text
a = b + c
b = 5
d = b + c
```
If subexpressions were keyed by variable name `("b", "+", "c")`, the second `b + c` would incorrectly merge with the first, yielding $d = a$, which is mathematically false because $b$ changed to $5$.

**The ExprDAG Invalidation & Versioning Solution:**
1. **Active Symbol Table (`var_table: Dict[str, DAGNode]`)**:
   - Maps each variable name to the `DAGNode` representing its **current** active value.
2. **Variable Lookup**:
   - When variable $v$ is read in an expression, the builder queries `var_table[v]`.
   - If $v$ was assigned previously, it returns the node $v$ currently evaluates to.
   - If $v$ was never assigned, an initial input leaf node $N_{init}$ is fetched/created.
3. **Variable Assignment & Label Invalidation**:
   - When statement `v = expr` is processed:
     a. `expr` is evaluated into node $N_{expr}$.
     b. If $v$ previously pointed to a node $N_{old}$, $v$ is **removed** from $N_{old}.labels$.
     c. $v$ is **appended** to $N_{expr}.labels$.
     d. `var_table[v]` is updated to $N_{expr}$.
4. **Resulting Soundness**:
   - In statement 1: `b` $\to N_1(\text{"b"})$, `c` $\to N_2(\text{"c"})$. `a` $\to N_3(+ \text{ with children } N_1, N_2)$.
   - In statement 2: `b = 5` updates `var_table["b"]` to $N_4(5)$.
   - In statement 3: `b + c` queries `var_table["b"]` ($N_4$) and `var_table["c"]` ($N_2$). Its signature is `("BINOP", "+", N_4, N_2)`.
   - Because $N_4 \ne N_1$, the signature does **not** match $N_3$. A new node $N_5$ is constructed. The reassignment is preserved with 100% mathematical correctness.

### 4.3 Common Subexpression Elimination (CSE)

- **Detection**: An operator node $N$ is a common subexpression if:
  $$\text{len}(N.parents) > 1 \quad \lor \quad \text{len}(N.labels) > 1$$
- **Target Emission**: During 3AC generation, shared nodes are evaluated exactly once into a temporary variable $t_k$. Subsequent uses reference $t_k$, completely eliminating redundant runtime arithmetic instructions.

### 4.4 Dead-Code Elimination (DCE)

- **Observable Results Specification**:
  In straight-line code without external side effects or function calls, the program's **observable output** is defined as the final computed value of every distinct variable assigned in the program (plus the expression value if the final statement is standalone).
- **Liveness Analysis Algorithm**:
  1. Let $AllTargets$ be the list of all variable targets assigned in the statements.
  2. The final assignment to each distinct target variable is marked **live at exit** ($LiveVars$).
  3. Scan the statements in **reverse chronological order** (bottom-to-top):
     - For statement $S: v = E$:
       - If $v \in LiveVars$:
         - Statement $S$ is **live**.
         - Remove $v$ from $LiveVars$ (as $S$ defines $v$).
         - Add all variables referenced in $E$ into $LiveVars$ (they are needed to compute $v$).
       - If $v \notin LiveVars$:
         - Statement $S$ is **dead code** (overwritten before being read, or never used).
         - Prune $S$ from the program.
         - Record a discrete DCE optimization step in the audit log.
  4. Repeat until no dead assignments remain.

### 4.5 Constant Folding & Algebraic Simplification

- **Constant Folding**:
  - Traverses AST bottom-up.
  - Computes binary operations on two `NumNode` leaves: `+`, `-`, `*`, `/`, `^`.
  - **Division by Zero Protection**: If $c_2 == 0$ in $c_1 / c_2$, constant folding is aborted for that node, a prominent compiler warning is logged, and the original expression is preserved.
  - Handles unary minus: `-c` $\to -c$.
- **Algebraic Identities**:
  - Additive: $x + 0 \to x$, $0 + x \to x$
  - Subtractive: $x - 0 \to x$, $x - x \to 0$ (verified via AST structural equality)
  - Multiplicative: $x \times 1 \to x$, $1 \times x \to x$, $x \times 0 \to 0$, $0 \times x \to 0$
  - Division: $x / 1 \to x$, $0 / x \to 0$ ($x \ne 0$), $x / x \to 1$ ($x \ne 0$)
  - Power: $x^1 \to x$, $x^0 \to 1$, $1^x \to 1$
  - Unary: $-(-x) \to x$, $+(x) \to x$

---

## 5. Technical Ambiguities & Proposed Resolutions

| # | Ambiguity / Edge Case | Potential Pitfall | Proposed Definitive Resolution |
| :---: | :--- | :--- | :--- |
| **1** | **Unary Minus vs. Exponentiation (`-2^2`)** | Simplistic parsing makes unary minus bind tighter than `^`, resulting in `(-2)^2 = 4`, contradicting mathematical convention. | Follow standard mathematical & Python grammar convention: `^` binds tighter to the operand than prefix `-`. Thus `-2^2` parses as `-(2^2) = -4`. If grouping is desired, `(-2)^2` must be written, evaluating to `4`. |
| **2** | **Observable Output in Dead-Code Elimination** | If intermediate assignments like `a = 5; a = 7` occur, should `a = 5` be removed? What if a variable is assigned once but never read later? | The final assignment to every assigned variable represents the variable's final observable state and is preserved. Any earlier assignment to the same variable without an intervening read is dead code and eliminated. |
| **3** | **Temporary Variable Collisions in 3AC** | Generated temporaries `t1, t2, ...` might collide with user variables named `t1`. | Codegen inspects all user variable identifiers in the program. If names like `t1`, `t2` exist in user code, codegen dynamically prefixes generated temporaries (e.g. `_t1`, `_t2` or `t_{max+1}`) to guarantee zero collisions. |
| **4** | **Operation Counting Convention** | Counting assignments as operations inflates metrics; double-counting folded operations misleads viva examiners. | **Strict Rule:** Count only executable arithmetic operators (`+`, `-`, `*`, `/`, `^`, unary `-`). Assignment `=` is an assignment/alias, NOT an arithmetic operator. Percentage reduction is $100 \times \frac{\text{ops\_before} - \text{ops\_after}}{\text{ops\_before}}$. If $\text{ops\_before} == 0$, reduction is `0.0%` with a clear explanation. |
| **5** | **Graphviz Binary Availability** | `graphviz` Python library fails if system binary `dot` is not installed or not in PATH. | 1. Streamlit's `st.graphviz_chart()` renders DOT strings natively in WebAssembly in modern browsers without needing the local `dot` binary.<br>2. In the visualizer and test suites, verify `dot` availability with fallback diagnostics and clear installation guidance. |
| **6** | **Excessive Recursion / Deep Nesting** | Deeply nested parentheses like `((((...a...))))` could trigger Python `RecursionError`. | Lexer and Parser implement a `MAX_DEPTH = 100` guard. If recursion depth exceeds the limit, a clean `ParseError("Maximum expression nesting depth exceeded")` is raised with line and column info. |

---

## 6. Implementation Milestones & Staged Rollout

```mermaid
flowchart LR
    M1["M1: Lexer & Lexer Tests"] --> M2["M2: Parser & AST Tests"]
    M2 --> M3["M3: DAG & Value-Numbering Tests"]
    M3 --> M4["M4: Optimizer Passes & Tests"]
    M4 --> M5["M5: 3AC & Codegen Tests"]
    M5 --> M6["M6: Visualizer & DOT Tests"]
    M6 --> M7["M7: Reporting & Streamlit UI"]
    M7 --> M8["M8: Full Suite & Regression"]
    M8 --> M9["M9: UI Run & Screenshots"]
```

### Detailed Milestone Breakdown

- **Milestone 1: Lexer (`exprdag/lexer.py`, `tests/test_lexer.py`)**
  - Implement full token scanner with line and column tracking.
  - Test all tokens, floating points, semicolons, comments, error diagnostics.
- **Milestone 2: Parser & AST (`exprdag/parser.py`, `tests/test_parser.py`)**
  - Implement recursive-descent parser for all precedence levels.
  - Enforce right-associativity of `^` and mathematical unary minus precedence.
  - Add nesting recursion guard. Test unclosed parentheses, missing operands, error positions.
- **Milestone 3: DAG & Value Numbering (`exprdag/dag.py`, `tests/test_dag.py`)**
  - Implement DAG node representation and hash-consing value table.
  - Implement commutative operand sorting (`+`, `*`).
  - Implement variable reassignment invalidation and versioning.
  - Add topological sort and immutable DAG cloning.
- **Milestone 4: Optimizer Passes (`exprdag/optimizer.py`, `tests/test_optimizer.py`)**
  - Implement discrete passes: Constant Folding, Algebraic Identities, CSE audit, DCE.
  - Division by zero warning guard.
  - Step-by-step history log with DAG snapshots.
- **Milestone 5: Three-Address Code & Normal Form (`exprdag/codegen.py`, `tests/test_codegen.py`)**
  - Implement 3AC emission with collision-free temporaries.
  - Implement normal-form expression formatter with minimal parentheses.
  - Generate statement comparison table.
- **Milestone 6: Graphviz Visualizer (`exprdag/visualizer.py`, `tests/test_visualizer.py`)**
  - Generate DOT definitions for AST and DAG.
  - Highlight shared nodes in amber/gold with Orange borders.
  - Show variable labels and badges.
- **Milestone 7: Reporting Engine & Streamlit UI (`exprdag/report.py`, `exprdag/app.py`, `tests/test_report.py`, `tests/test_app.py`)**
  - Implement Markdown and Plain-Text report exporters.
  - Construct 6 primary tabs in Streamlit with 5 preset programs.
  - Session state persistence for step navigation and inputs.
- **Milestone 8: Full Suite Testing & Bug Fixing**
  - Run all 8 test modules with `pytest -v`.
  - Fix any corner-case discrepancies. Ensure 100% test pass rate.
- **Milestone 9: UI Verification & Screenshot Capture**
  - Launch Streamlit application locally.
  - Verify all 6 tabs and 5 preset examples in the browser.
  - Capture real screenshots to `screenshots/` and update `README.md`.

---

## 7. Comprehensive Test Strategy & Verification Matrix

### 7.1 Required Master Prompt Test Cases

| Case ID | Input Code | Expected Behavior & Assertions |
| :---: | :--- | :--- |
| **Case A** | `a = b + c * 2`<br>`d = b + c * 2` | • Single shared node for `c * 2`<br>• Single shared node for `b + c * 2`<br>• 3AC: `t1 = c * 2; t2 = b + t1; a = t2; d = t2`<br>• Also test semicolon-separated syntax: `a = b + c * 2; d = b + c * 2` |
| **Case B** | `x = 3 * 4 + y * 1` | • Constant folded: `3 * 4` $\to 12$<br>• Algebraic identity: `y * 1` $\to y$<br>• Final normal form: `x = 12 + y`<br>• Operations reduced from 3 to 1 |
| **Case C** | `a = b + c`<br>`b = 5`<br>`d = b + c` | • First `b + c` uses initial variable `b`<br>• Second statement reassigns `b` to 5<br>• Third statement evaluates `5 + c`<br>• **Assert:** The two `b + c` expressions are NOT merged |
| **Case D** | `a = x - x` | • Self-subtraction identity applied: `x - x` $\to 0$<br>• Normal form: `a = 0`<br>• Operations reduced to 0 |
| **Case E** | `a = (b +` | • `ParseError` raised with line 1, col 7/8<br>• Clean diagnostic message stating unclosed `(` or unexpected EOF<br>• No unhandled Python crash or misleading output |

### 7.2 Extended Edge-Case Test Suite

1. **Division by Zero**: `x = 10 / 0` $\to$ Warning emitted, expression preserved, no crash.
2. **Dead-Code Overwrite**: `x = 10; x = 20` $\to$ First assignment removed by DCE.
3. **Dead-Code Preservation**: `x = 10 + 5; y = x * 2` $\to$ Both preserved as `y` depends on `x`.
4. **Exponentiation Convention**: `-2^2` evaluates to `-4`; `(-2)^2` evaluates to `4`; `2^3^2` parses as `2^(3^2) = 512`.
5. **Temporary Collision Avoidance**: `t1 = 10; a = b + c; d = b + c` $\to$ Generated temporary uses `t2` or `_t1`, avoiding collision with user variable `t1`.
6. **Empty & Blank Lines**: Empty string, comments `# ...`, multiple newlines $\to$ Gracefully handled without exception.
7. **Zero-Operation Inputs**: `x = 5` $\to$ Operations before = 0, operations after = 0, reduction = 0.0%, no ZeroDivisionError.
8. **DAG Immutability**: Modifying later optimizer steps does not mutate snapshots of earlier steps.

---

## 8. Streamlit UI Architecture & Tab Structure

### Tab Mapping (Exactly 6 Primary Tabs)

1. **Tokens (`🔤 Tokens`)**: Complete table of lexical tokens (`Index`, `Token Type`, `Lexeme / Value`, `Line`, `Column`) plus summary metrics.
2. **Parse Tree (`🌳 Parse Tree`)**: Unshared Abstract Syntax Tree graph rendered in Graphviz with AST node dump.
3. **DAG (`🕸️ DAG`)**: Side-by-side comparison of original unshared AST vs. value-numbered DAG with gold-highlighted shared subexpressions, variable labels, and legend.
4. **Optimization Steps (`👣 Optimization Steps`)**: Step-by-step interactive scrubber with Previous/Next buttons, slider, change banner, rule applied, and DAG snapshot at each state.
5. **Optimized Code (`💻 Optimized Code`)**:
   - Before vs. After comparison table
   - Clean normalized statements with minimal parentheses
   - Three-Address Code (3AC) with temporaries
6. **Report (`📊 Report`)**:
   - Operation count metrics (Before, After, Saved, % Reduction)
   - Redundant subexpression breakdown table
   - Compiler warnings & diagnostics
   - One-click Download buttons for Markdown (`.md`) and Plain Text (`.txt`) reports

---

## 9. Definition of Done & Acceptance Criteria

- [x] Detailed implementation plan approved by user (Phase 1).
- [ ] Handwritten Lexer with position tracking and tests passing.
- [ ] Handwritten Recursive-Descent Parser with precedence, associativity, and tests passing.
- [ ] Value-numbered DAG with hash-consing, commutativity normalization, and reassignment invalidation.
- [ ] 4 Discrete Optimizer passes (Constant Folding, Algebraic Identities, CSE, DCE) with step audit log.
- [ ] Code Generator emitting 3AC and minimal-parentheses normal form.
- [ ] Graphviz Visualizer rendering AST, DAG, shared highlights, and step snapshots.
- [ ] Streamlit UI with 6 required tabs and 5 built-in examples fully functional.
- [ ] 100% of unit and integration tests passing (`pytest -v`).
- [ ] README.md updated with complete compiler phase documentation, instructions, and screenshots.
- [ ] Zero usage of `eval()`, `exec()`, `ast`, or `sympy`.

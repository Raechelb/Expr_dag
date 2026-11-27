# ExprDAG Optimizer ⚡
> **Expression Simplifier and Optimizer with Step-by-Step DAG Visualization**  
> *A Compiler-Design Educational Mini-Project (Code Optimization Phase) for Students & Teachers*

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Web%20App-red.svg)](https://streamlit.io/)
[![Tests: 61 Passing](https://img.shields.io/badge/pytest-61%20Passed-brightgreen.svg)](https://pytest.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📖 1. Project Overview & Motivation

In compiler construction, the **Code Optimization** phase is crucial for eliminating redundant computations, reducing execution cycles, and transforming intermediate representations into efficient target code. However, abstract algorithms like **Directed Acyclic Graphs (DAGs)**, **Value Numbering (Hash-Consing)**, and **Common Subexpression Elimination (CSE)** are often taught purely through static textbook diagrams.

**ExprDAG Optimizer** is an interactive, production-quality educational workbench designed to bridge this pedagogical gap. It accepts arithmetic assignment programs, parses them into an Abstract Syntax Tree (AST), constructs a value-numbered DAG with commutativity normalization, applies machine-independent optimization passes with an audit trail, and renders step-by-step visual graph snapshots.

Strictly **zero black-box evaluation or parser libraries** (`eval()`, `exec()`, `ast`, `sympy`) are used. Every module—from regex-free scanning and recursive-descent parsing to DAG value numbering and Three-Address Code generation—is implemented from first principles in clean, documented Python 3.10+.

> **Scope Note:** This project processes **straight-line assignment programs and expressions**, not a general-purpose programming language. It focuses strictly on expression-level code optimization and basic block DAG transformations.

---

## 🎯 2. Features

1. **Handwritten Lexical Analyzer (`lexer.py`)**:
   - Tokenizes numbers (integers & decimals), variable identifiers, operators (`+`, `-`, `*`, `/`, `^`), parentheses, and assignments (`=`).
   - Tracks exact 1-indexed `line` and `col` numbers.
   - Preserves token lexeme and parsed numeric value.
   - Interactive Token stream inspection table with category metric counters.

2. **Recursive-Descent Parser & AST (`parser.py`)**:
   - Builds a clean Abstract Syntax Tree (`NumNode`, `VarNode`, `UnaryOpNode`, `BinOpNode`, `AssignNode`).
   - Strict operator precedence and associativity:
     - Exponentiation (`^`) is right-associative.
     - Unary minus follows mathematical convention: `-2^2` evaluates as `-(2^2) = -4`, while `(-2)^2 = 4`.
   - Recursion depth limit (`MAX_DEPTH = 100`) preventing Python `RecursionError` on nested inputs.
   - Clear syntax diagnostics with line and column markers.

3. **Value-Numbered DAG Construction (`dag.py`)**:
   - Hash-consing table mapping expression signatures to unique DAG nodes.
   - Commutative operator canonicalization: `a + b` and `b + a` (or `a * b` and `b * a`) resolve to identical graph nodes.
   - Non-commutative operators (`-`, `/`, `^`) strictly preserve operand order.
   - **Sound Variable Reassignment**: Reassigning a variable (`b = 5`) updates the active symbol table and detaches old labels, preventing subsequent expressions from illegally sharing nodes with stale versions.

4. **Multi-Pass Optimizer (`optimizer.py`)**:
   - **Constant Folding**: Compile-time arithmetic reduction with a division-by-zero safety guard and finite result validation.
   - **Algebraic Identities**: Neutral elements ($x \times 1 \to x$, $x + 0 \to x$), annihilating elements ($x \times 0 \to 0$), self-subtraction ($x - x \to 0$), division ($x / 1 \to x$), powers ($x^1 \to x$, $x^0 \to 1$, $1^x \to 1$), and double negation ($-(-x) \to x$).
   - **Common Subexpression Elimination (CSE)**: Discovers repeated computations and audits operations saved.
   - **Dead-Code Elimination (DCE)**: Prunes overwritten intermediate assignments (`a = 5; a = 7`) while protecting required program outputs.
   - **Fixed-Point Convergence**: Iterates until a stable state is achieved.

5. **Visual Step-by-Step Scrubber (`visualizer.py` & `app.py`)**:
   - Dual-view comparison: Original AST (unshared) vs Value-Numbered DAG (shared subexpressions highlighted in amber/gold with Orange borders).
   - Interactive scrubber: Slider and Prev/Next buttons to scrub forward and backward through every single optimization transformation.

6. **Target Code Emission & Reporting (`codegen.py` & `report.py`)**:
   - Normalized statements formatted with minimal parentheses.
   - Optimized Three-Address Code (3AC) with collision-free temporaries (`t1`, `t2`, ...).
   - Before vs After comparison table.
   - Downloadable optimization report in Markdown (`.md`) or Plain Text (`.txt`).

---

## 🗺️ 3. Compiler Phase Mapping

| Compiler Phase | Implementation File | Key Responsibilities |
| :--- | :--- | :--- |
| **Lexical analysis** | [`exprdag/lexer.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/lexer.py) | Tokenizes input into numbers, idents, operators, tracking `line` & `col`. |
| **Syntax analysis** | [`exprdag/parser.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/parser.py) | Builds AST using recursive descent; enforces operator precedence and associativity. |
| **Intermediate representation** | [`exprdag/dag.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/dag.py) | Value-numbering hash table, commutative node ordering, variable versioning/reassignment. |
| **Code optimization** | [`exprdag/optimizer.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/optimizer.py) | Discrete passes: Constant Folding, Algebraic Identities, CSE, and DCE. |
| **Code generation** | [`exprdag/codegen.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/codegen.py) | Generates Three-Address Code (3AC) and normal-form code with minimal parentheses. |
| **Visualization** | [`exprdag/visualizer.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/visualizer.py) | Emits Graphviz DOT definitions for AST, DAG, shared nodes, and step snapshots. |
| **Optimization reporting** | [`exprdag/report.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/report.py) | Calculates ops saved, percentage reductions, CSE occurrences, and exports reports. |
| **User interface** | [`exprdag/app.py`](file:///c:/Users/Raechel/OneDrive/Desktop/SEM_5/cd%20project/exprdag/app.py) | Streamlit multi-tab reactive educational dashboard. |

---

## 📐 4. Language Specification & Precedence

### Supported Syntax
- **Numeric literals**: Integers (`42`) and floats (`3.14`).
- **Variable identifiers**: Alphanumeric and underscores starting with letter/underscore (`x`, `var_1`, `foo_bar`).
- **Binary operators**: `+`, `-`, `*`, `/`, `^` (exponentiation).
- **Parentheses**: `( ... )`.
- **Unary minus / plus**: `-x`, `+y`.
- **Assignment**: `target = expression`.
- **Statement delimiters**: Newlines or semicolons (`;`).
- **Comments**: `# ...` to end of line.

### Operator Precedence and Associativity Table

| Precedence | Operators | Associativity | Description | Example Resolution |
| :---: | :---: | :---: | :--- | :--- |
| **1 (Highest)** | `( ... )` | Non-associative | Grouping | `(a + b) * c` |
| **2** | `^` | **Right-associative** | Exponentiation | `2 ^ 3 ^ 4` $\to$ `2 ^ (3 ^ 4)` |
| **3** | Unary `+`, `-` | Prefix / Right | Negation & identity | `-2 ^ 2` $\to$ `-(2 ^ 2) = -4`, `(-2)^2` $\to$ `4` |
| **4** | `*`, `/` | **Left-associative** | Multiplication & division | `a / b * c` $\to$ `(a / b) * c` |
| **5 (Lowest)** | `+`, `-` | **Left-associative** | Addition & subtraction | `a - b - c` $\to$ `(a - b) - c` |

---

## 🧠 5. Key Compiler Algorithms & Concepts

### 5.1 Value Numbering & Commutative Canonicalization
Every unique subexpression receives a distinct signature:
- Constants: `("CONST", val)` (normalized so `5.0` and `5` share node)
- Variables: `("VAR_INIT", name)`
- Binary Ops: `("BINOP", op, left.id, right.id)`
  - For commutative operators (`+`, `*`), if `left.id > right.id`, operands are swapped. Thus `a + b` and `b + a` generate identical signatures and resolve to the exact same DAG node.

### 5.2 Sound Variable Reassignment
When a statement `b = 5` is executed:
1. `var_table["b"]` is updated to point to constant node $5$.
2. The alias label `"b"` is removed from the previous node it referenced and attached to the new node.
3. Subsequent statements reading `b` (e.g. `d = b + c`) look up `var_table["b"]` and receive node $5$.
4. Earlier nodes created before the reassignment continue pointing to the previous version of `b`.

### 5.3 Operation-Counting Methodology
To ensure academic honesty during vivas:
- **Counted:** Executable arithmetic operators (`+`, `-`, `*`, `/`, `^`, and unary `-`).
- **Excluded:** Assignment operators (`=`) and assignment alias labels are **never** counted as arithmetic operations.
- **Percentage Reduction:**
  $$\text{Percentage Reduction} = 100 \times \frac{\text{Operations Before} - \text{Operations After}}{\text{Operations Before}}$$
  *(If operations before is 0, reduction is reported as 0.0% with an explanatory notice).*

---

## 🚀 6. Installation & Launch Instructions

### Prerequisites
- **Python 3.10** or newer.
- *(Optional)* **Graphviz system executable**:
  - Windows: `winget install Graphviz.Graphviz` or download from [graphviz.org](https://graphviz.org/download/)
  - macOS: `brew install graphviz`
  - Linux: `sudo apt-get install graphviz`
  > *Note: Streamlit renders Graphviz DOT charts natively in modern browsers via WebAssembly even without the local `dot` binary installed.*

### Setup Virtual Environment & Dependencies
```bash
# 1. Clone repository & navigate to workspace
cd "c:\Users\Raechel\OneDrive\Desktop\SEM_5\cd project"

# 2. (Optional) Create and activate virtual environment
python -m venv venv
venv\Scripts\activate     # On Windows
source venv/bin/activate  # On macOS/Linux

# 3. Install required Python packages
pip install -r requirements.txt
```

### Run the Web Application
```bash
streamlit run app.py
```
Open your web browser at: `http://localhost:8501`.

### Run the Test Suite
```bash
pytest -v
```
All 61 automated unit and integration tests will run and report status.

---

## 🧪 7. Built-in Examples & Expected Outputs

### Example 1 — Common subexpression elimination (CSE)
```text
a = b + c * 2
d = b + c * 2
e = a + d
```
- **Expected:** `c * 2` and `b + c * 2` are evaluated once and shared across `a` and `d`.
- **3AC Output:**
  ```text
  t1 = c * 2
  t2 = b + t1
  a = t2
  d = t2
  t3 = a + d
  e = t3
  ```

### Example 2 — Constant folding
```text
x = 3 * 4 + y * 1
```
- **Expected Normal Form:** `x = 12 + y`
- **Operations:** Reduced from 3 to 1 (66.7% reduction).

### Example 3 — Algebraic identities
```text
a = x + 0
b = y * 1
c = z - 0
d = w / 1
e = q - q
```
- **Expected Normal Form:**
  `a = x`, `b = y`, `c = z`, `d = w`, `e = 0`.

### Example 4 — Reassignment
```text
a = b + c
b = 5
d = b + c
```
- **Expected:** The first `b + c` computes `b_initial + c`, while the second computes `5 + c`. The two expressions are not merged.

### Example 5 — Syntax error
```text
a = (b +
```
- **Expected:** Clear diagnostic error: `Syntax error at line 1, col 8: expected ')' to close '(' from line 1, col 5.` The app remains responsive.

---

## 🖼️ 8. UI Screenshots

Real screenshots captured directly from the live Streamlit application:

| Tab 1: Tokens Table | Tab 2: Parse Tree (AST) |
| :---: | :---: |
| ![Tokens Tab](screenshots/01_tokens_tab.png) | ![Parse Tree Tab](screenshots/02_parse_tree_tab.png) |

| Tab 3: Value-Numbered DAG | Tab 4: Step-by-Step Optimization |
| :---: | :---: |
| ![DAG Tab](screenshots/03_dag_tab.png) | ![Optimization Steps Tab](screenshots/04_optimization_steps_tab.png) |

| Tab 5: Optimized Code & 3AC | Tab 6: Report & Metrics |
| :---: | :---: |
| ![Optimized Code Tab](screenshots/05_optimized_code_tab.png) | ![Report Tab](screenshots/06_report_tab.png) |

| Syntax Error Diagnostic | Division-by-Zero Safety Notice |
| :---: | :---: |
| ![Syntax Error Diagnostic](screenshots/08_syntax_error.png) | ![Division by Zero Notice](screenshots/09_div_zero_warning.png) |

---

## ⚠️ 9. Limitations & Assumptions

1. **Straight-Line Programs Only**: The compiler does not support control-flow jumps (`if`, `goto`), loops (`while`, `for`), functions, or arrays.
2. **Side-Effect Free Expressions**: As there are no pointer operations or I/O within expressions, transformations like $x - x \to 0$ and common subexpression reordering are mathematically sound.
3. **Finite Real Arithmetic**: Constant folding evaluates real numbers and checks for division by zero. Exponentiation resulting in complex numbers or overflow is caught and preserved.

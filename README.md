# Cellinese

A minimal end-to-end compiler for a C-like imperative programming language with Irpinian dialect keywords, written in Python. The compiler performs parsing, semantic analysis with type checking and implicit casts, **LLVM IR** code generation via `llvmlite`, and direct in-memory execution via **MCJIT**.

---

## Key Features

- **Syntax & Parsing:** LALR grammar defined with `lark`.
- **Semantic Analysis:** Nested scope management, symbol table, type checking, explicit conversions, and automatic insertion of implicit casts into the AST.
- **LLVM Backend:** Minimal LLVM IR code generation (supports global/local variables, recursive functions, control flow, loops, short-circuiting for `&&`/`||`, and I/O).
- **JIT Execution:** On-the-fly native compilation and execution in memory via `llvmlite.binding` and `ctypes`.

---

## The Language

### Data Types

| Cellinese | C Equivalent | LLVM Type |
|---|---|---|
| `car` | `char` | `i8` |
| `short` | `short` | `i16` |
| `nummero` | `int` | `i32` |
| `long` | `long` | `i64` |
| `virgola` | `float` | `float` |
| `doie` | `double` | `double` |
| `parola` | `char*` (string) | `i8*` |
| `nient` | `void` | `void` |

### Keywords

| Cellinese | C Equivalent | Description |
|---|---|---|
| `si` | `if` | Conditional statement |
| `sinno` | `else` | Alternative branch |
| `mentr` | `while` | While loop |
| `fa` | `do` | Do-while loop |
| `pe` | `for` | For loop |
| `scassa` | `break` | Breaks out of the current loop |
| `annanze` | `continue` | Skips to the next iteration |
| `arritirt` | `return` | Returns from a function |
| `fammscriv` | `printf` | Prints a value or string (includes `\n`) |
| `fammsent` | `scanf` | Reads a value from standard input into a variable |

> **Note on functions:** Forward declarations (prototypes) are not needed. The compiler runs two passes to register all function signatures before compiling their bodies, so you can define functions after `main`.

---

## Project Structure

- `grammar.lark` — Language grammar definition.
- `ast_nodes.py` — Python `dataclass` definitions representing the AST nodes.
- `ast_builder.py` — `lark` parser and `Transformer` to build the AST.
- `semantic.py` — Semantic analyzer (scopes, types, implicit `Cast` node insertion).
- `codegen.py` — LLVM IR code generator (`llvmlite.ir`).
- `jit.py` — MCJIT runner to compile and execute the generated IR.
- `main.py` — Command-line entry point.

---

## Requirements & Installation

### Dependencies
- **Python 3.9+**
- `lark`
- `llvmlite`

### Setup

1. Clone the repository:
   ```bash
   git clone [https://github.com/](https://github.com/)<your-username>/<repo-name>.git
   cd <repo-name>
   ```

2. Create and activate the virtual environment:
   ```bash
   python -m venv .venv
   ```
   - **On Windows (PowerShell):**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
   - **On Linux/macOS:**
     ```bash
     source .venv/bin/activate
     ```

3. Install the dependencies:
   ```bash
   pip install lark llvmlite
   ```

4. Run the compiler (JIT):
   ```bash
   python main.py <example_file.txt>
   ```

import sys
from pathlib import Path
from lark.exceptions import LarkError, UnexpectedInput

from ast_builder import build_ast
from semantic import analyze, SemanticError
from codegen import CodeGen
from jit import run_jit


def main():
    if len(sys.argv) < 2:
        print("Use: python main.py <source_file> [--ir]")
        sys.exit(1)

    source_path = Path(sys.argv[1])
    show_ir = "--ir" in sys.argv[2:]

    if not source_path.is_file():
        print(f"Error: can't find '{source_path}'.")
        sys.exit(1)

    source = source_path.read_text(encoding="utf-8")

    try:
        ast = build_ast(source)

        analyze(ast)

        ir_code = CodeGen().generate(ast)
        if show_ir:
            print("LLVM IR\n")
            print(ir_code)
            print("OUTPUT\n")

        exit_code = run_jit(ir_code)
        print(f"\n[Terminated with code: {exit_code}]")

    except UnexpectedInput as e:
        print(f"Syntax error (row {e.line}, column {e.column}):\n{e.get_context(source)}")
        sys.exit(1)
    except LarkError as e:
        print(f"Parsing error: {e}")
        sys.exit(1)
    except SemanticError as e:
        print(f"Semantic error (row {e.line}, column {e.column}): {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
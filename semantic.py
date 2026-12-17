from ast_nodes import *


ORDER = [Type.CHAR, Type.SHORT, Type.INT, Type.LONG, Type.FLOAT, Type.DOUBLE]
INTEGERS = [Type.CHAR, Type.SHORT, Type.LONG, Type.INT]


def is_number(t):
    return t in ORDER


def greater(a: Type, b: Type):
    return a if ORDER.index(a) >= ORDER.index(b) else b


def is_unary_lit(node, lit_type):
    if isinstance(node, lit_type):
        return True
    return isinstance(node, Unary) and node.op in ("+", "-") and is_unary_lit(node.operand, lit_type)


def is_assignable(node, src: Type, dest: Type):
    if src == dest:
        return True
    if is_number(src) and is_number(dest):
        if greater(dest, src) == dest:
            return True
        if is_unary_lit(node, IntLit) and dest in INTEGERS:
            return True
        if is_unary_lit(node, FloatLit) and dest == Type.FLOAT:
            return True

    return False


class SemanticError(Exception):
    def __init__(self, node, mex: str):
        super().__init__(mex)
        self.line = node.line
        self.column = node.column


class Analyzer:
    def __init__(self):
        self.scope = [{}]
        self.funcs = {}
        self.func = None
        self.cycles = 0


    def enter_scope(self):
        self.scope.append({})

    def exit_scope(self):
        self.scope.pop()


    def declare_name(self, node, name: str, typ : Type):
        if name in self.scope[-1] :
            raise SemanticError(node, f"'{name}' is already used in this scope")
        self.scope[-1][name] = typ


    def search(self, node, name: str):
        for scope in reversed(self.scope):
            if name in scope:
                return scope[name]

        raise SemanticError(node, f"variable: '{name}' not defined")


    def convert(self, node, target: Type):
        if node.ty == target:       #se il tipo e' gia' quello target, non fare niente
            return node             #altrimenti wrappo il nodo dentro Cast
        return Cast(target, node, implicit=True, line=node.line, column=node.column, ty=target)



    def request_casting(self, node, src: Type, dest: Type, context: str):
        if not is_assignable(node, src, dest):
            help = " (need an explicit cast)" if is_number(src) and is_number(dest) else ""
            raise SemanticError(node, f"{context} can't convert from {src} to {dest} {help}")
        return self.convert(node, dest)
    

    def programm(self, prog : Program):
        for item in prog.items:
            if isinstance(item, FunctionDecl):
                if item.name in self.funcs:
                    raise SemanticError(item, f"function {item.name} already defined")
                self.funcs[item.name] = item
            else:
                self.declare_var(item)

        for item in prog.items:
            if isinstance(item, FunctionDecl):
                self.check_func(item)
        main = self.funcs.get("main")
        if main is None:
            raise SemanticError(prog, "Missing main function")
        if main.return_type != Type.INT:
            raise SemanticError(main, "'main' must return Int type")


    def check_func(self, f : FunctionDecl):
        self.func = f
        self.enter_scope()
        for p in f.params:
            if p.type == Type.VOID:
                raise SemanticError(p, f"Parameter {p.name} can't be void")
            self.declare_name(p, p.name, p.type)
        for istr in f.body.stmts:
            self.instruction(istr)
        self.exit_scope()


    def declare_var(self, d : VarDecl):
        if d.type == Type.VOID:
            raise SemanticError(d, f"variable '{d.name}' can't be void")
        if d.init is not None:
            t = self.expression(d.init)
            d.init = self.request_casting(d.init, t, d.type, f"initialization of '{d.name}'")
        self.declare_name(d, d.name, d.type)
        


    def condition(self, e, name : str):
        if not is_number(self.expression(e)):
            raise SemanticError(e, f"condition of '{name}' must be a number")


    def instruction(self, s):
        if isinstance(s, VarDecl):
            self.declare_var(s)

        elif isinstance(s, ExprStmt):
            self.expression(s.expr)

        elif isinstance(s, Block):
            self.enter_scope()
            for x in s.stmts:
                self.instruction(x)
            self.exit_scope()

        elif isinstance(s, If):
            self.condition(s.cond, "if")
            self.instruction(s.then)
            if s.otherwise is not None:
                self.instruction(s.otherwise)

        elif isinstance(s, While):
            self.condition(s.cond, "while")
            self.cycles += 1
            self.instruction(s.body)
            self.cycles -=1

        elif isinstance(s, DoWhile):
            self.cycles += 1
            self.instruction(s.body)
            self.cycles -= 1
            self.condition(s.cond, "do-while")

        elif isinstance(s, For):
            self.enter_scope()
            if isinstance(s.init, VarDecl):
                self.declare_var(s.init)
            elif s.init is not None:
                self.expression(s.init)
            if s.cond is not None:
                self.condition(s.cond, "for")
            if s.step is not None:
                self.expression(s.step)
            self.cycles += 1
            self.instruction(s.body)
            self.cycles -= 1
            self.exit_scope()

        elif isinstance(s, Return):
            expected = self.func.return_type
            if s.value is None:
                if expected != Type.VOID:
                    raise SemanticError(s, f"missing value on return: function must return '{expected}'")
            else:
                t = self.expression(s.value)
                if expected == Type.VOID:
                    raise SemanticError(s, "void function can't return a value")
                s.value = self.request_casting(s.value, t, expected, "return")
        elif isinstance(s, (Break, Continue)):
            if self.cycles == 0:
                name = "break" if isinstance(s, Break) else "continue"
                raise SemanticError(s, f"'{name}' out of a cycle")
        elif isinstance(s, Read):
            if not is_number(self.expression(s.target)):
                raise SemanticError(s, "read only work with numeric variables")
        elif isinstance(s, Write):
            if self.expression(s.value) == Type.VOID:
                raise SemanticError(s, f"write can't print a Void value")


    def expression(self, e):
        e.ty = self.type_of(e)
        return e.ty


    def type_of(self, e):
        if isinstance(e, IntLit):
            return Type.INT if e.value <= 2 ** 31 - 1 else Type.LONG
        if isinstance(e, FloatLit):
            return Type.DOUBLE
        if isinstance(e, CharLit):
            return Type.CHAR
        if isinstance(e, StringLit):
            return Type.STRING
        if isinstance(e, Var):
            return self.search(e, e.name)

        if isinstance(e, Unary):
            t = self.expression(e.operand)
            if not is_number(t):
                raise SemanticError(e, f"operator '{e.op}' can't be applied to type {t}")
            return Type.INT if e.op == "!" else t

        if isinstance(e, Binary):
            lt = self.expression(e.left)
            rt = self.expression(e.right)
            if not (is_number(lt) and is_number(rt)):
                raise SemanticError(e, f"operator '{e.op}' can't be applied to {lt} and {rt}")
            if e.op in ("&&", "||"):
                return Type.INT
            common = greater(lt, rt)
            e.left = self.convert(e.left, common)
            e.right = self.convert(e.right, common)
            if e.op in ("<", ">", "<=", ">=", "==", "!="):
                return Type.INT
            return common

        if isinstance(e, Cast):
            t = self.expression(e.operand)
            if not (is_number(t) and is_number(e.target)):
                raise SemanticError(e, f"can't convert {t} in {e.target}")
            return e.target

        if isinstance(e, Assign):
            if not isinstance(e.target, Var):
                raise SemanticError(e, "left member of '=' must be a variable")
            t_var = self.expression(e.target)
            t_val = self.expression(e.value)
            e.value = self.request_casting(e.value, t_val, t_var, f"assignable to '{e.target.name}'")
            return t_var

        if isinstance(e, Call):
            f = self.funcs.get(e.name)
            if f is None:
                raise SemanticError(e, f"function '{e.name}' isn't declared")
            if len(e.args) != len(f.params):
                raise SemanticError(e, f"'{e.name}' wants {len(f.params)} arguments; you passed {len(e.args)}")
            for i, (arg, param) in enumerate(zip(e.args, f.params)):
                t = self.expression(arg)
                e.args[i] = self.request_casting(arg, t, param.type, f"argument {i + 1} of '{e.name}'")
            return f.return_type

        raise SemanticError(e, f"expression doesn't recognize: {type(e).__name__}")



    
def analyze(program : Program):
    Analyzer().programm(program)
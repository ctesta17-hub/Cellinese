from llvmlite import ir
from ast_nodes import *

TY = {
    Type.VOID: ir.VoidType(), Type.CHAR: ir.IntType(8), Type.SHORT: ir.IntType(16),
    Type.INT: ir.IntType(32), Type.LONG: ir.IntType(64), Type.FLOAT: ir.FloatType(),
    Type.DOUBLE: ir.DoubleType(), Type.STRING: ir.IntType(8).as_pointer(),
}
INTS = {Type.CHAR, Type.SHORT, Type.INT, Type.LONG}
READ_FMT = {Type.CHAR: " %c", Type.SHORT: "%hd", Type.INT: "%d", Type.LONG: "%ld", Type.FLOAT: "%f", Type.DOUBLE: "%lf"}
WRITE_FMT = {Type.CHAR: "%c\n", Type.SHORT: "%d\n", Type.INT: "%d\n", Type.LONG: "%ld\n", Type.FLOAT: "%f\n", Type.DOUBLE: "%f\n", Type.STRING: "%s\n"}


class CodeGen:
    def __init__(self):
        self.mod = ir.Module("program")
        self.b = self.fn = None
        self.scopes, self.funcs, self.strs, self.loops, self.ginits = [{}], {}, {}, [], []
        i8p, i32 = ir.IntType(8).as_pointer(), ir.IntType(32)
        self.printf = ir.Function(self.mod, ir.FunctionType(i32, [i8p], var_arg=True), "printf")
        self.scanf = ir.Function(self.mod, ir.FunctionType(i32, [i8p], var_arg=True), "scanf")

    def lookup(self, name):
        return next(s[name] for s in reversed(self.scopes) if name in s)

    def str_ptr(self, text):
        if text not in self.strs:
            data = bytearray(text.encode("utf-8")) + b"\x00"
            gv = ir.GlobalVariable(self.mod, ir.ArrayType(ir.IntType(8), len(data)), f".s{len(self.strs)}")
            gv.global_constant, gv.initializer = True, ir.Constant(gv.type.pointee, data)
            self.strs[text] = gv
        z = ir.Constant(ir.IntType(32), 0)
        return self.b.gep(self.strs[text], [z, z])

    def generate(self, prog: Program) -> str:
        for item in prog.items:
            if isinstance(item, VarDecl):
                gv = ir.GlobalVariable(self.mod, TY[item.type], item.name)
                gv.initializer = ir.Constant(TY[item.type], None)
                self.scopes[0][item.name] = gv
                if item.init: self.ginits.append((gv, item.init))
            elif isinstance(item, FunctionDecl):
                self.funcs[item.name] = ir.Function(self.mod, ir.FunctionType(TY[item.return_type], [TY[p.type] for p in item.params]), item.name)
        for item in prog.items:
            if isinstance(item, FunctionDecl): self.gen_func(item)
        return str(self.mod)

    def gen_func(self, fn: FunctionDecl):
        self.fn = self.funcs[fn.name]
        self.b = ir.IRBuilder(self.fn.append_basic_block("entry"))
        self.scopes.append({})
        if fn.name == "main":
            for gv, init in self.ginits: self.b.store(self.expr(init), gv)
        for p, arg in zip(fn.params, self.fn.args):
            ptr = self.b.alloca(TY[p.type])
            self.b.store(arg, ptr)
            self.scopes[-1][p.name] = ptr
        for s in fn.body.stmts: self.stmt(s)
        if not self.b.block.is_terminated:
            self.b.ret_void() if fn.return_type == Type.VOID else self.b.ret(ir.Constant(TY[fn.return_type], 0))
        self.scopes.pop()

    def cond(self, e):
        v = self.expr(e)
        return self.b.icmp_signed("!=", v, ir.Constant(v.type, 0)) if e.ty in INTS else self.b.fcmp_ordered("!=", v, ir.Constant(v.type, 0.0))

    def _loop(self, cond_e, body, step_e=None, do_while=False):
        c_bb, b_bb, s_bb, e_bb = [self.fn.append_basic_block() for _ in range(4)]
        self.b.branch(b_bb if do_while else c_bb)
        self.b.position_at_end(c_bb)
        self.b.cbranch(self.cond(cond_e), b_bb, e_bb) if cond_e else self.b.branch(b_bb)
        self.b.position_at_end(b_bb)
        self.loops.append((s_bb, e_bb))
        self.stmt(body)
        self.loops.pop()
        if not self.b.block.is_terminated: self.b.branch(s_bb)
        self.b.position_at_end(s_bb)
        if step_e: self.expr(step_e)
        self.b.branch(c_bb)
        self.b.position_at_end(e_bb)

    def stmt(self, s):
        if self.b.block.is_terminated: return
        if isinstance(s, VarDecl):
            ptr = self.b.alloca(TY[s.type])
            self.scopes[-1][s.name] = ptr
            if s.init: self.b.store(self.expr(s.init), ptr)
        elif isinstance(s, ExprStmt): self.expr(s.expr)
        elif isinstance(s, Block):
            self.scopes.append({})
            for sub in s.stmts: self.stmt(sub)
            self.scopes.pop()
        elif isinstance(s, If):
            t_bb, f_bb, e_bb = [self.fn.append_basic_block() for _ in range(3)]
            self.b.cbranch(self.cond(s.cond), t_bb, f_bb)
            for bb, br in ((t_bb, s.then), (f_bb, s.otherwise)):
                self.b.position_at_end(bb)
                if br: self.stmt(br)
                if not self.b.block.is_terminated: self.b.branch(e_bb)
            self.b.position_at_end(e_bb)
        elif isinstance(s, While): self._loop(s.cond, s.body)
        elif isinstance(s, DoWhile): self._loop(s.cond, s.body, do_while=True)
        elif isinstance(s, For):
            self.scopes.append({})
            if isinstance(s.init, VarDecl): self.stmt(s.init)
            elif s.init: self.expr(s.init)
            self._loop(s.cond, s.body, s.step)
            self.scopes.pop()
        elif isinstance(s, Break): self.b.branch(self.loops[-1][1])
        elif isinstance(s, Continue): self.b.branch(self.loops[-1][0])
        elif isinstance(s, Return): self.b.ret_void() if s.value is None else self.b.ret(self.expr(s.value))
        elif isinstance(s, Read): self.b.call(self.scanf, [self.str_ptr(READ_FMT[s.target.ty]), self.lookup(s.target.name)])
        elif isinstance(s, Write):
            v, ty = self.expr(s.value), s.value.ty
            if ty in (Type.CHAR, Type.SHORT): v = self.b.sext(v, ir.IntType(32))
            elif ty == Type.FLOAT: v = self.b.fpext(v, ir.DoubleType())
            self.b.call(self.printf, [self.str_ptr(WRITE_FMT[ty]), v])

    def expr(self, e):
        if isinstance(e, (IntLit, FloatLit)): return ir.Constant(TY[e.ty], e.value)
        if isinstance(e, CharLit): return ir.Constant(TY[Type.CHAR], ord(e.value))
        if isinstance(e, StringLit): return self.str_ptr(e.value)
        if isinstance(e, Var): return self.b.load(self.lookup(e.name))
        if isinstance(e, Assign):
            v = self.expr(e.value)
            self.b.store(v, self.lookup(e.target.name))
            return v
        if isinstance(e, Call): return self.b.call(self.funcs[e.name], [self.expr(a) for a in e.args])
        if isinstance(e, Cast):
            v, src, dst, ty = self.expr(e.operand), e.operand.ty, e.target, TY[e.target]
            if src == dst: return v
            if src in INTS and dst in INTS: return self.b.sext(v, ty) if v.type.width < ty.width else self.b.trunc(v, ty)
            if src not in INTS and dst not in INTS: return self.b.fpext(v, ty) if dst == Type.DOUBLE else self.b.fptrunc(v, ty)
            return self.b.sitofp(v, ty) if src in INTS else self.b.fptosi(v, ty)
        if isinstance(e, Unary):
            v, is_int = self.expr(e.operand), e.operand.ty in INTS
            if e.op == "+": return v
            if e.op == "-": return self.b.neg(v) if is_int else self.b.fneg(v)
            c = self.b.icmp_signed("==", v, ir.Constant(v.type, 0)) if is_int else self.b.fcmp_ordered("==", v, ir.Constant(v.type, 0.0))
            return self.b.zext(c, ir.IntType(32))
        if isinstance(e, Binary):
            if e.op in ("&&", "||"):
                res, lhs = self.b.alloca(ir.IntType(1)), self.cond(e.left)
                self.b.store(lhs, res)
                r_bb, e_bb = self.fn.append_basic_block(), self.fn.append_basic_block()
                self.b.cbranch(lhs, r_bb if e.op == "&&" else e_bb, e_bb if e.op == "&&" else r_bb)
                self.b.position_at_end(r_bb)
                self.b.store(self.cond(e.right), res)
                self.b.branch(e_bb)
                self.b.position_at_end(e_bb)
                return self.b.zext(self.b.load(res), ir.IntType(32))
            l, r, is_int = self.expr(e.left), self.expr(e.right), e.left.ty in INTS
            if e.op in ("<", "<=", ">", ">=", "==", "!="):
                c = self.b.icmp_signed(e.op, l, r) if is_int else self.b.fcmp_ordered(e.op, l, r)
                return self.b.zext(c, ir.IntType(32))
            op = {"+": "add", "-": "sub", "*": "mul", "/": "sdiv", "%": "srem"}[e.op]
            if not is_int: op = {"add": "fadd", "sub": "fsub", "mul": "fmul", "sdiv": "fdiv", "srem": "frem"}[op]
            return getattr(self.b, op)(l, r)
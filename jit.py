import ctypes
import llvmlite.binding as llvm

llvm.initialize_native_target()
llvm.initialize_native_asmprinter()

def run_jit(ir_code: str) -> int:
    mod = llvm.parse_assembly(ir_code)
    mod.verify()
    tm = llvm.Target.from_default_triple().create_target_machine()
    with llvm.create_mcjit_compiler(mod, tm) as ee:
        ee.finalize_object()
        main_ptr = ee.get_function_address("main")
        return ctypes.CFUNCTYPE(ctypes.c_int)(main_ptr)()
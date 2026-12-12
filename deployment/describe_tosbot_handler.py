"""Report bounded structural metadata for the installed handler, never raw source."""
import ast,sys
from pathlib import Path
tree=ast.parse(Path(sys.argv[1]).read_bytes())
funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="process_update"]
if len(funcs)!=1:
    raise SystemExit("PROCESS_UPDATE_UNSUPPORTED")
f=funcs[0]
print("HANDLER_ARGS="+",".join(a.arg for a in f.args.args))
for n in ast.walk(f):
    if isinstance(n,ast.ImportFrom):
        print(f"IMPORT line={n.lineno} relative={n.level} module={n.module or ''} names="+",".join(a.name for a in n.names))
    elif isinstance(n,ast.If) and n in f.body:
        print(f"TOP_LEVEL_IF line={n.lineno} test_type={type(n.test).__name__}")

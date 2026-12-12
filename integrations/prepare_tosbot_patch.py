"""Create a reviewable candidate patch, never edit live TosBot.
Usage: python -m integrations.prepare_tosbot_patch BOT_PY NEW_OUTPUT_DIR
Run as an unprivileged developer. The output is a candidate package overlay.
"""
import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

INSERT="    from .workforce_adapter.telegram_route import route as workforce_route\n    if workforce_route(update,tg,s):\n        return\n"

def signature(node):
    return ast.dump(node,include_attributes=False)

def expression(text):
    return signature(ast.parse(text,mode="eval").body)

# Require sender and private-chat rejection predicates joined by OR.
# Accept a legacy two-predicate gate ONLY directly before the text-only
# rejection. The adapter independently requires the owner chat ID as well.
# Preserve every original predicate; never rewrite or weaken upstream auth.
REQUIRED=(
    {expression("user_id != s.owner_id"),expression("user.get('id') != s.owner_id")},
    {expression("chat.get('type') != 'private'")},
    {expression("chat_id != s.owner_id"),expression("chat.get('id') != s.owner_id")},
)

def or_terms(node):
    if isinstance(node,ast.BoolOp) and isinstance(node.op,ast.Or):
        return [term for child in node.values for term in or_terms(child)]
    return [node]

def is_owner_gate(node):
    if not isinstance(node,ast.If) or node.orelse or not node.body:
        return False
    if not isinstance(node.body[-1],ast.Return) or node.body[-1].value is not None:
        return False
    terms={signature(term) for term in or_terms(node.test)}
    return all(bool(choices & terms) for choices in REQUIRED[:2])

def is_text_gate(node):
    return (isinstance(node,ast.If) and not node.orelse
            and signature(node.test)==expression("not text")
            and bool(node.body) and isinstance(node.body[-1],ast.Return)
            and node.body[-1].value is None)

def describe_structure(func):
    # Structural diagnostics only: do not print source, arbitrary literals,
    # names of local variables, function bodies, credentials, or environment.
    for node in func.body:
        if isinstance(node,ast.If):
            terms={signature(term) for term in or_terms(node.test)}
            matches=[bool(choices & terms) for choices in REQUIRED]
            reject=bool(node.body and isinstance(node.body[-1],ast.Return))
            print(f"IF lines={node.lineno}-{node.end_lineno} owner_predicates={matches} final_return={reject} else={bool(node.orelse)}",flush=True)
        else:
            print(f"{type(node).__name__} lines={node.lineno}-{node.end_lineno}",flush=True)

def candidate(text):
    tree=ast.parse(text)
    funcs=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=="process_update"]
    if len(funcs)!=1 or "workforce_adapter" in text:
        raise ValueError("Unsupported or already patched handler; no changes")
    func=funcs[0]
    args={arg.arg for arg in func.args.posonlyargs+func.args.args+func.args.kwonlyargs}
    if not {"update","tg","s"} <= args:
        raise ValueError("Unsupported handler signature; no changes")
    gates=[node for node in func.body if is_owner_gate(node)]
    if len(gates)!=1:
        describe_structure(func)
        raise ValueError("Expected exactly one top-level private-owner rejection gate; no changes")
    gate=gates[0]
    gate_index=func.body.index(gate)
    if gate_index+1>=len(func.body) or not is_text_gate(func.body[gate_index+1]):
        describe_structure(func)
        raise ValueError("Private-owner gate not immediately followed by text-only rejection; no changes")
    terms={signature(term) for term in or_terms(gate.test)}
    third=bool(REQUIRED[2] & terms)
    lines=text.splitlines(keepends=True)
    # Preserve the original text verbatim; do not regenerate upstream code.
    if gate.col_offset!=4 or not lines[gate.end_lineno-1].endswith("\n"):
        raise ValueError("Unsupported indentation or line ending; no changes")
    insertion=gate.end_lineno
    out="".join(lines[:insertion])+INSERT+"".join(lines[insertion:])
    patched=ast.parse(out)
    updated=next(n for n in patched.body if isinstance(n,ast.FunctionDef) and n.name=="process_update")
    index=func.body.index(gate)+1
    expected=ast.parse("def _f():\n"+INSERT).body[0].body
    # Prove the only AST changes are two statements after the verified gate.
    if [signature(n) for n in updated.body[index:index+2]] != [signature(n) for n in expected]:
        raise ValueError("Unexpected insertion structure; no changes")
    del updated.body[index:index+2]
    if signature(patched)!=signature(tree):
        raise ValueError("Unexpected source change; no changes")
    print(f"PRIVATE OWNER AST GATE: PASS (lines {gate.lineno}-{gate.end_lineno}; upstream_chat_id_predicate={third}; adapter_requires_chat_id=True)",flush=True)
    return out

def main():
    if len(sys.argv)!=3:
        raise SystemExit(__doc__)
    src,dest=map(Path,sys.argv[1:])
    raw=src.read_bytes()
    patched=candidate(raw.decode("utf-8"))
    dest.mkdir(mode=0o700,parents=False,exist_ok=False)
    (dest/"bot.py").write_text(patched,encoding="utf-8")
    package=dest/"workforce_adapter"; package.mkdir()
    for name in ("__init__.py","telegram_route.py","tosbot_client.py"):
        shutil.copyfile(Path(__file__).with_name(name),package/name)
    manifest={"original_bot_sha256":hashlib.sha256(raw).hexdigest(),
              "candidate_bot_sha256":hashlib.sha256((dest/"bot.py").read_bytes()).hexdigest()}
    (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("CANDIDATE CREATED — no live files changed")
if __name__=="__main__":
    main()

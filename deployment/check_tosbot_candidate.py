"""Compare extracted installed and candidate process_update with explicit mocks.
No live imports, data, Telegram or network. Not a full upstream regression.
"""
from __future__ import annotations
import ast
import copy
import dis
import builtins
import hashlib
import importlib
import json
import logging
import os
import sys
import types
from pathlib import Path
from unittest.mock import Mock,patch

def handler(path,scope):
    tree=ast.parse(path.read_text())
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="process_update"]
    assert len(nodes)==1,"process_update missing/ambiguous"
    future=ast.parse("from __future__ import annotations").body[0]
    module=ast.fix_missing_locations(ast.Module(body=[future,nodes[0]],type_ignores=[]))
    ns=dict(scope)
    exec(compile(module,str(path),"exec"),ns)
    return ns["process_update"]

def invoke(func,update,tg,engine,owner,label):
    """Detect exceptions even if the upstream handler catches/suppresses them."""
    failures=[]
    def trace(frame,event,arg):
        if event=="exception" and frame.f_code is func.__code__:
            typ,exc,_=arg
            name=getattr(exc,"name",None) if isinstance(exc,(NameError,AttributeError)) else None
            if not isinstance(name,str) or not name.isidentifier():
                name=""
            failures.append((frame.f_lineno,typ.__name__,name))
        return trace if frame.f_code is func.__code__ else None
    previous=sys.gettrace()
    sys.settrace(trace)
    try:
        func(copy.deepcopy(update),tg,engine,owner)
    finally:
        sys.settrace(previous)
        for line,typ,name in failures:
            print(f"HANDLER DIAGNOSTIC case={label} line={line} exception={typ} identifier={name or '-'}",flush=True)
    assert not failures,f"{label}: handler encountered an exception (see structural diagnostic)"

def main(original,dest):
    manifest=json.loads((dest/"manifest.json").read_text())
    assert hashlib.sha256(original.read_bytes()).hexdigest()==manifest["original_bot_sha256"]
    assert hashlib.sha256((dest/"bot.py").read_bytes()).hexdigest()==manifest["candidate_bot_sha256"]
    for file in dest.rglob("*.py"):
        compile(file.read_bytes(),str(file),"exec")
    print("CANDIDATE MANIFEST / SYNTAX: PASS",flush=True)
    pkg=types.ModuleType("qa_tosbot")
    pkg.__path__=[str(dest)]
    sys.modules[pkg.__name__]=pkg
    for name in ("nextcloud_search","intelligence","brain"):
        mod=types.ModuleType(pkg.__name__+"."+name)
        if name=="brain":
            mod.dispatch=Mock(return_value=("existing answer",None))
        else:
            mod.route=Mock(return_value=False)
        sys.modules[mod.__name__]=mod
        setattr(pkg,name,mod)
    adapter=importlib.import_module("qa_tosbot.workforce_adapter.telegram_route")
    engine_type=type("Engine",(),{})
    group=Mock(); callback=Mock(); say=Mock(); business_answer=Mock()
    schedule=Mock(return_value=False); briefing=Mock(return_value=None)
    scope={"__package__":pkg.__name__,"Engine":engine_type,"log":logging.getLogger("qa"),
           "_process_group":group,"_finance_callback":callback,"_say_finance_aware":say,
           "is_schedule_control":schedule,"briefing_control":briefing,
           "Path":Path,"_send_business_answer":business_answer}
    before=handler(original,scope)
    after=handler(dest/"bot.py",scope)
    # Static advisory only: report unresolved global identifiers before execution.
    # Do not auto-inject permissive mocks or execute upstream module imports.
    for label,func in (("original",before),("candidate",after)):
        missing=sorted({i.argval for i in dis.get_instructions(func)
                        if i.opname=="LOAD_GLOBAL" and i.argval not in func.__globals__
                        and not hasattr(builtins,i.argval)})
        print(f"HANDLER GLOBAL AUDIT {label}: "+(",".join(missing) if missing else "none unresolved"),flush=True)
    owner=types.SimpleNamespace(owner_id=123)
    engine=engine_type()
    engine.db=Mock()
    engine.handle=Mock(return_value=("existing answer",None))
    tg=Mock()
    brain=pkg.brain.dispatch
    tracked=(engine.handle,brain,tg,say,group,callback,schedule,briefing,business_answer,pkg.intelligence.route,pkg.nextcloud_search.route)
    def reset():
        for obj in tracked:obj.reset_mock()
    def snapshot():
        return tuple(tuple(obj.mock_calls) for obj in tracked)
    def update(text=None,caption=None,uid=123,kind="private"):
        msg={"from":{"id":uid},"chat":{"id":123,"type":kind},"message_id":1}
        if text is not None:msg["text"]=text
        if caption is not None:msg["caption"]=caption
        return {"update_id":42,"message":msg}
    def no_dispatch():
        engine.handle.assert_not_called()
        brain.assert_not_called()
    def existing_success():
        assert engine.handle.call_count+brain.call_count==1,"baseline did not dispatch exactly once"
        # Require observable reply, not just equivalent errors/no-op.
        assert say.call_count+tg.say.call_count>=1,"baseline did not produce a reply"
    def compare(u,label,expect_reply=False,verify=None):
        reset()
        invoke(before,u,tg,engine,owner,label+"-original")
        if expect_reply:existing_success()
        if verify:verify()
        baseline=snapshot()
        reset()
        invoke(after,u,tg,engine,owner,label+"-candidate")
        if expect_reply:existing_success()
        if verify:verify()
        assert snapshot()==baseline,f"{label}: existing handler behavior changed"
    with patch.dict(os.environ,{"WF_TOSBOT_ENABLED":"1"},clear=True):
        for invalid in ("sender","chat","group","bot","sender_chat"):
            u=update("/ai marketing Test")
            m=u["message"]
            if invalid=="sender": m["from"]["id"]=999
            elif invalid=="chat": m["chat"]["id"]=999
            elif invalid=="group": m["chat"]["type"]="group"
            elif invalid=="bot": m["from"]["is_bot"]=True
            else: m["sender_chat"]={"id":123}
            client=Mock()
            assert adapter.route(u,tg,owner,client) is False
            client.submit.assert_not_called()
        tg.say.assert_not_called()
    print("INDEPENDENT ADAPTER OWNER / CHAT ID / BOT GATE: PASS",flush=True)
    with patch.dict(os.environ,{"WF_TOSBOT_ENABLED":"0"},clear=True):
        compare(update("/ai help"),"disabled",expect_reply=True)
    with patch.dict(os.environ,{"WF_TOSBOT_ENABLED":"1"},clear=True):
        compare(update("buat invoice"),"existing-text",expect_reply=True)
        print("EXISTING TEXT ROUTE / DISABLED MODE: PASS",flush=True)
        reset()
        invoke(after,update("/ai help"),tg,engine,owner,"help")
        assert tg.say.call_count==1 and "AI Workforce" in tg.say.call_args.args[1]
        no_dispatch()
        reset()
        invoke(after,update("/ai help",uid=999),tg,engine,owner,"unauthorized")
        tg.say.assert_not_called()
        no_dispatch()
        compare(update("/ai help",kind="group"),"group",verify=group.assert_called_once)
        compare({"callback_query":{}}, "callback",verify=callback.assert_called_once)
        print("OWNER / GROUP / CALLBACK ROUTING: PASS",flush=True)
        reset()
        client=Mock()
        client.campaign.return_value={"jobs":[{"id":"a"*32,"kind":"poster","status":"queued"}]}
        with patch.object(adapter,"WorkforceClient",return_value=client),patch.object(adapter,"upload_media",return_value="b"*32),patch.dict(os.environ,{"WF_TOSBOT_TOKEN":"t"*32}):
            invoke(after,update(caption="/ai campaign Test"),tg,engine,owner,"media-campaign")
        client.campaign.assert_called_once_with("Test","telegram:42:campaign","b"*32)
        no_dispatch()
        assert "Campaign terdaftar" in tg.say.call_args.args[1]
        print("MEDIA CAPTION / CAMPAIGN HANDLER: PASS",flush=True)
    print("EXTRACTED HANDLER COMPATIBILITY: PASS",flush=True)

if __name__=="__main__":
    if len(sys.argv)!=3:raise SystemExit("usage: check.py ORIGINAL CANDIDATE")
    main(Path(sys.argv[1]),Path(sys.argv[2]))

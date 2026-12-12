"""Test extracted real process_update with mocked dependencies; no live imports or network.
This is a handler compatibility test, not a full upstream regression suite.
"""
from __future__ import annotations
import ast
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

def main(original,dest):
    manifest=json.loads((dest/"manifest.json").read_text())
    assert hashlib.sha256(original.read_bytes()).hexdigest()==manifest["original_bot_sha256"]
    assert hashlib.sha256((dest/"bot.py").read_bytes()).hexdigest()==manifest["candidate_bot_sha256"]
    for file in dest.rglob("*.py"):
        compile(file.read_bytes(),str(file),"exec")
    print("CANDIDATE MANIFEST / SYNTAX: PASS",flush=True)
    # Install an entirely synthetic package namespace. Only extracted handler and
    # Workforce adapter execute; no production config/storage/network is imported.
    pkg=types.ModuleType("qa_tosbot")
    pkg.__path__=[str(dest)]
    sys.modules[pkg.__name__]=pkg
    for name in ("nextcloud_search","intelligence"):
        mod=types.ModuleType(pkg.__name__+"."+name)
        mod.route=Mock(return_value=False)
        sys.modules[mod.__name__]=mod
        setattr(pkg,name,mod)
    adapter=importlib.import_module("qa_tosbot.workforce_adapter.telegram_route")
    engine_type=type("Engine",(),{})
    group=Mock(); callback=Mock(); say=Mock()
    scope={"__package__":pkg.__name__,"Engine":engine_type,"log":logging.getLogger("qa"),
           "_process_group":group,"_finance_callback":callback,"_say_finance_aware":say,
           "is_schedule_control":lambda text:False}
    before=handler(original,scope)
    after=handler(dest/"bot.py",scope)
    owner=types.SimpleNamespace(owner_id=123)
    engine=Mock()
    engine.handle.return_value=("existing answer",None)
    tg=Mock()
    def update(text=None,caption=None,uid=123,kind="private"):
        msg={"from":{"id":uid},"chat":{"id":123,"type":kind},"message_id":1}
        if text is not None:msg["text"]=text
        if caption is not None:msg["caption"]=caption
        return {"update_id":42,"message":msg}
    # Exercise the independent adapter gate regardless of the upstream gate.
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
        after(update("/ai help"),tg,engine,owner)
        engine.handle.assert_called_once_with("/ai help")
    engine.reset_mock();tg.reset_mock();say.reset_mock()
    with patch.dict(os.environ,{"WF_TOSBOT_ENABLED":"1"},clear=True):
        for func in (before,after):
            engine.reset_mock();say.reset_mock()
            func(update("buat invoice"),tg,engine,owner)
            engine.handle.assert_called_once_with("buat invoice")
            say.assert_called_once()
        print("EXISTING TEXT ROUTE / DISABLED MODE: PASS",flush=True)
        engine.reset_mock();tg.reset_mock()
        after(update("/ai help"),tg,engine,owner)
        assert "AI Workforce" in tg.say.call_args.args[1]
        engine.handle.assert_not_called()
        tg.reset_mock()
        after(update("/ai help",uid=999),tg,engine,owner)
        tg.say.assert_not_called()
        after(update("/ai help",kind="group"),tg,engine,owner)
        group.assert_called_once()
        after({"callback_query":{}},tg,engine,owner)
        callback.assert_called_once()
        print("OWNER / GROUP / CALLBACK ROUTING: PASS",flush=True)
        client=Mock()
        client.campaign.return_value={"jobs":[{"id":"a"*32,"kind":"poster","status":"queued"}]}
        with patch.object(adapter,"WorkforceClient",return_value=client),patch.object(adapter,"upload_media",return_value="b"*32),patch.dict(os.environ,{"WF_TOSBOT_TOKEN":"t"*32}):
            after(update(caption="/ai campaign Test"),tg,engine,owner)
        client.campaign.assert_called_once_with("Test","telegram:42:campaign","b"*32)
        engine.handle.assert_not_called()
        print("MEDIA CAPTION / CAMPAIGN HANDLER: PASS",flush=True)
    print("EXTRACTED HANDLER COMPATIBILITY: PASS",flush=True)

if __name__=="__main__":
    if len(sys.argv)!=3:raise SystemExit("usage: check.py ORIGINAL CANDIDATE")
    main(Path(sys.argv[1]),Path(sys.argv[2]))

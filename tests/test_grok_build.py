"""The Cursor desktop store, with synthetic parent and child conversations."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("APPDATA", tempfile.gettempdir())
import grok_build as build
import feeds

NOW = 1800000000
CHAT = "00111111-2222-3333-4444-555555555555"
CHILD = "11111111-2222-3333-4444-555555555555"


class Build(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = folder / "state.vscdb"
        self.enterContext(patch.object(build, "RECORD", self.path))
        self.enterContext(patch.object(build, "_warned", set()))
        self.c = sqlite3.connect(self.path)
        self.addCleanup(self.c.close)
        self.c.executescript("""create table cursorDiskKV(key text primary key,value text);
            create table composerHeaders(composerId text primary key,recency integer,isArchived integer,isSubagent integer,value text);""")
        self.work = build.Working(clock=lambda: NOW + 30)

    def talk(self, rows, status="generating", cid=CHAT, archived=False, **extra):
        with self.c as c:
            def put(k, v):
                c.execute("replace into cursorDiskKV values(?,?)", (k, json.dumps(v)))
            c.execute("replace into composerHeaders values(?,?,?,?,?)", (cid, NOW * 1000, archived, cid != CHAT, "{}"))
            put("composerData:" + cid, dict(name="Test", status=status, composerId=cid, headerLog={"count": len(rows), "chunkCount": 1},
                                            fullConversationHeadersOnly=[], **extra))
            heads = []
            for i, row in enumerate(rows):
                bid = f"{cid}:step/\n{i}"
                heads.append({"bubbleId": bid})
                put(f"bubbleId:{cid}:{bid}", {"type": 2, "bubbleId": bid, "startedAtMs": (NOW+i)*1000, **row})
            put(f"composerConvHeaders:{cid}:000000", heads)

    def tool(self, ref, name="web_search", status="running", **fields):
        return {"toolFormerData": {"name": name, "status": status, "toolCallId": ref, "rawArgs": "PRIVATE",
                                   "result": "PRIVATE"}, **fields}

    def test_first_call_and_out_of_order(self):
        rows = [{"type": 1, "text": "PRIVATE", "modelInfo": {"modelName": "auto"}}, self.tool("a")]
        self.talk(rows)
        work = self.work.look()[0]["work"]
        self.assertEqual((work["model"], work["calls"], work["stages"][0]["deeds"][0]["running"]), ("Auto", 1, True))
        self.talk(rows + [self.tool("b", "read_file_v2", "error", completedAtMs=(NOW+4)*1000)])
        work = self.work.look()[0]["work"]
        self.assertEqual([(t["running"],t["bad"]) for t in work["tools"]], [(True, False),(False, True)])
        self.assertNotIn("PRIVATE", json.dumps(work))

    def test_child_replaces_cancelled_mirror_only_in_its_parent(self):
        self.talk([{"type": 1}, self.tool("spawn", "task_v2"), self.tool("web", status="cancelled", startedAtMs=None),
                   self.tool("other", status="cancelled", completedAtMs=(NOW+8)*1000)])
        self.talk([{"type": 1, "startedAtMs": (NOW+1)*1000}, self.tool("web", status="completed", completedAtMs=(NOW+3)*1000), self.tool("extra")],
                  cid=CHILD, subagentInfo={"parentComposerId": CHAT, "toolCallId": "spawn"})
        [row] = self.work.look()
        tools = row["work"]["tools"]
        self.assertEqual(len(tools), 4)
        self.assertEqual(sum(t.get("termination")=="canceled" for t in tools), 1)
        self.assertEqual(sum(t["took"]==2 for t in tools), 1)

    def test_only_the_parent_prompt_can_supply_a_badge(self):
        first = [{"type": 1, "modelInfo": {"modelName": "claude-opus-4-7"}}, {"text": "Done", "turnDurationMs": 1000}]
        self.talk([{"type": 1, "modelInfo": {"modelName": "gpt-5.5"}}, self.tool("other")],
                  cid=CHILD, subagentInfo={"parentComposerId": CHAT, "toolCallId": "spawn"})
        for name in ("auto", "auto-smart", "default", None, "custom-claude", "gptish", "auto/claude-opus", 3):
            with self.subTest(name=name):
                self.talk(first + [{"type": 1, "modelInfo": {"modelName": name}},
                                   self.tool("spawn", "task_v2", modelInfo={"modelName": "gemini-3"})],
                          modelConfig={"modelName": "grok-4"})
                work = self.work.look()[0]["work"]
                self.assertNotIn("badge", work)
                self.assertEqual(build.behind(next(build.scan(0)).key)["badge"], "claude")

    def test_explicit_models_before_and_during_the_first_call(self):
        for name, family in [("anthropic/claude-opus-4-7", "claude"), ("gpt-5.5", "gpt"), ("codex-mini", "gpt"),
                             ("gemini-3-pro", "gemini"), ("xai/grok-4", "grok"), ("GLM-5", "glm"),
                             ("kimi-k2.5", "kimi"), ("deepseek-v4", "deepseek"), ("muse-1", "muse"), ("composer-2", "composer")]:
            with self.subTest(name=name):
                prompt = {"type": 1, "modelInfo": {"modelName": name}}
                self.talk([prompt])
                work = self.work.look()[0]["work"]
                self.assertEqual((work["badge"], work["calls"], work["stages"][0]["does"]), (family, 0, "work"))
                self.assertEqual(build.Working(clock=lambda: NOW + 9000).look(), [])
                self.talk([prompt, self.tool("call")])
                self.assertEqual(self.work.look()[0]["work"]["badge"], family)
                self.talk([prompt, {"text": "Done", "turnDurationMs": 1000}], "completed")
                self.assertEqual(self.work.look(), [])
                self.assertEqual(build.behind(next(build.scan(0)).key)["badge"], family)

    def test_final_text_only_and_history(self):
        rows = [{"type": 1, "text": "PRIVATE","modelInfo":{"modelName":"gpt-5.5"}}, {"text":"PRIVATE"},
                self.tool("a",status="completed",completedAtMs=(NOW+3)*1000), {"text":"Finished", "turnDurationMs":4300}]
        self.talk(rows, "completed")
        self.assertEqual(self.work.look(), [])
        [reply] = build.scan(NOW-1)
        self.assertEqual((reply.body,reply.target),("Finished","build:"+CHAT))
        way = build.behind(reply.key)
        self.assertEqual((way["calls"],way["model"]),(1,"GPT-5.5"))
        self.assertNotIn("PRIVATE",json.dumps(way))
        self.talk(rows+[{"type":1},self.tool("b")])
        self.assertEqual(build.behind(reply.key)["calls"],1)
        self.assertEqual(self.work.look()[0]["work"]["calls"],1)

    def test_archive_and_draft_and_aborted(self):
        for kw in ({"archived":True},{"isDraft":True},{"status":"aborted"}):
            self.talk([{"type":1},self.tool("a")],**kw)
            self.assertEqual(self.work.look(),[])
            self.assertEqual(list(build.scan(0)),[])

    def break_headers(self, count=2):
        with self.c as c:
            c.execute("update cursorDiskKV set value=json_set(value,'$.headerLog.chunkCount',?) where key=?",
                      (count, "composerData:" + CHAT))

    def test_one_missing_chunk_delays_only_its_own_reply_across_restarts(self):
        self.talk([{"type":1}, {"text":"Late","turnDurationMs":1000}], "completed")
        self.break_headers()
        history = self.path.with_name("inbox.db")
        with self.assertLogs(level="WARNING") as logs:
            for day in (1, 3, 14):
                clock = NOW + day*86400
                cid = f"{day:08d}" + CHAT[8:]
                self.talk([{"type":1,"startedAtMs":clock*1000}, {"text":"Fine","turnDurationMs":1000}], "completed",cid=cid)
                with self.c as c:
                    c.execute("update composerHeaders set recency=?,isSubagent=0 where composerId=?", (clock*1000,cid))
                store = feeds.Store(history)
                try:
                    with patch.object(feeds.time, "time", return_value=clock+5):
                        store.collect(build.APP, build.Reader().scan, NOW)
                    self.assertEqual(store.c.execute("select body from notes where target=?", (build.THREAD+cid,)).fetchone(), ("Fine",))
                    self.assertFalse(store.c.execute("select 1 from notes where body='Late'").fetchone())
                finally:
                    store.c.close()
        self.assertEqual(len(logs.output), 1)
        self.assertNotIn(CHAT, logs.output[0])
        self.break_headers(1)
        store = feeds.Store(history)
        self.addCleanup(store.c.close)
        with patch.object(feeds.time, "time", return_value=clock+300):
            store.collect(build.APP, build.Reader().scan, NOW)
        self.assertEqual(store.c.execute("select count(*) from notes where body='Late'").fetchone()[0], 1)
        self.assertEqual(store.c.execute("select count(*) from parts").fetchone()[0], 0)

    def test_an_incomplete_or_invalid_index_cannot_hide_a_neighbour_at_work(self):
        self.talk([{"type": 1}, self.tool("broken")])
        self.talk([{"type": 1}, self.tool("working")], cid=CHILD)
        with self.c as c:
            c.execute("update composerHeaders set isSubagent=0")
        for count in (2, -1, "many"):
            self.break_headers(count)
            with self.subTest(count=count):
                self.assertEqual([row["thread"] for row in self.work.look()], [build.THREAD + CHILD])
        self.break_headers(1)
        self.assertEqual(len(self.work.look()), 2)

    def test_a_slow_reply_is_collected_when_it_finishes_and_is_not_read_early(self):
        for completion in ({"completedAtMs": (NOW + 300)*1000}, {}):
            with self.subTest(completion=completion):
                rows = [{"type": 1}, {"text": "Done", "turnDurationMs": 300000, **completion}]
                self.talk(rows, "completed", lastReadAtMs=(NOW+50)*1000)
                [note] = build.scan(NOW+180)
                self.assertEqual(note.at, NOW+300)
                self.assertEqual(list(build.scan(NOW+301)), [])
                with patch.object(build.time, "time", return_value=NOW+310):
                    self.assertEqual(list(build.viewed({note.target:[(note.key,note.at)]})), [])

    def test_local_generating_session_is_serialized_as_aborted_with_unfinished_time(self):
        rows = [{"type": 1}, self.tool("local", status="loading")]
        self.talk(rows, "aborted", unfinishedRunAt=NOW*1000)
        [row] = self.work.look()
        self.assertTrue(row["work"]["tools"][0]["running"])
        self.assertEqual(build.Working(clock=lambda: NOW+9010).look(), [])
        self.talk(rows, "aborted")
        self.assertEqual(self.work.look(), [])
        self.talk(rows+[{"text":"Done", "turnDurationMs":2500}], "aborted", unfinishedRunAt=NOW*1000)
        self.assertEqual(self.work.look(), [])

    def test_resumed_child_keeps_the_old_trigger_but_belongs_to_the_new_turn(self):
        def finish():
            return {"text": "Finished", "turnDurationMs": 3000}
        def mirror(ref):
            return self.tool(ref, status="cancelled", startedAtMs=None)
        def timed(ref):
            return self.tool(ref, "mcp service", "completed", completedAtMs=(NOW+4)*1000)
        self.talk([{"type":1}, self.tool("task","task_v2","completed",completedAtMs=(NOW+3)*1000),
                   mirror("a"), finish(), {"type":1}, mirror("b"), finish()], "completed")
        self.talk([{"type":1, "startedAtMs": (NOW+1)*1000}, timed("a"), finish(),
                   {"type":1, "startedAtMs": (NOW+5)*1000}, timed("b"), timed("extra"), finish()],
                  cid=CHILD, subagentInfo={"parentComposerId": CHAT, "toolCallId": "task", "toolCallIdHistory":["task"]})
        first, second = [build.behind(note.key) for note in build.scan(0)]
        self.assertEqual([s["what"] for s in first["stages"]], ["Delegate", "mcp service"])
        self.assertEqual([s["what"] for s in second["stages"]], ["mcp service", "mcp service"])

    def test_seven_actions_in_history_and_read_by_target(self):
        rows = [{"type":1}] + [self.tool(str(i),status="completed") for i in range(7)]
        self.talk(rows + [{"text":"ok","turnDurationMs":9200}], "completed", lastReadAtMs=NOW*1000+9500)
        [note] = build.scan(NOW)
        work = build.behind(note.key)
        self.assertEqual((work["earlier"],len(work["tools"])), (2,7))
        with patch.object(build.time, "time", return_value=NOW+10):
            self.assertEqual(list(build.viewed({note.target:[(note.key,note.at),("next",NOW+10)]})), [note.key])
        self.assertFalse(list(build.scan(NOW+12)))

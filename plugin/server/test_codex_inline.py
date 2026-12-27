"""Tests with private fixtures. No external services or real fleet data."""
from __future__ import annotations
import json
from pathlib import Path
import os
import sys
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import codex_inline as live
import inline_history as history


def write_json(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, ensure_ascii=False)+"\n", encoding="utf-8")


class InlineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.registry = self.root / "fleets.json"
        self.manifest = self.root / "fleet_manifest.json"
        self.brain = self.root / "brain"
        self.swarm = self.brain / "session-a" / ".system_generated/swarm"
        self.slug = "test-one"
        self.params = {"fleet_id": self.slug}
        self.slice = {"conversation_id": "session-a", "state": "running", "accepted": False,
                      "title":"核对", "slice":"verify", "round":1,
                      "handoff_path": str(self.root / "verify/HANDOFF.json")}
        self.record = {"fleet_id": self.slug, "initiator":"codex", "title":"并行记录",
                       "launched_at":"2026-01-01T00:00:00.000Z",
                       "workspace_root": str(self.root), "sessions":[self.slice]}
        self.roster = {"members":{"coordinator":{"role":"coordinator"},
                       "one":{"conversation_id":"abc123", "role":"worker", "wake_mode":"working"},
                       "two":{"conversation_id":"def456", "role":"worker", "wake_mode":"mentions"}}}
        self.board = {"seq":1, "agent":"two", "kind":"message", "text":"[done] confidential material /etc/details"}
        write_json(self.registry, {"fleets":[{"fleet_id":self.slug, "manifest_path":str(self.manifest)}]})
        write_json(self.manifest, self.record)
        write_json(self.swarm / "members.json", self.roster)
        write_json(self.swarm / "board.jsonl", self.board)
        clock = mock.patch.object(live, "_now", return_value="2026-08-26T02:05:40.007Z")
        clock.start()
        self.addCleanup(clock.stop)
        patch = mock.patch.dict(os.environ, {"HOME":str(self.root), "SUPERSWARM_BRAIN_ROOT":str(self.brain),
                        "SUPERSWARM_FLEETS_REGISTRY":str(self.registry),
                        "SUPERSWARM_AGY_CLI_DIR":str(self.root / "cli")})
        patch.start()
        self.addCleanup(patch.stop)

    def _messages(self, *items):
        (self.swarm / "board.jsonl").write_text(
            "".join(json.dumps(v, ensure_ascii=False)+"\n" for v in items), encoding="utf-8")

    def test_assignments_and_first_receipt_use_one_native_read(self):
        self.slice["worker_tasks"] = {"two": "Check spacing"}
        write_json(self.manifest, self.record)
        write_json(self.swarm / "plan.json", {"tasks": {
            "one": {"display_title": "Check links", "prompt": "private notes"},
            "two": {"display_title": "Original label"}}})
        self.roster["members"]["one"]["wake_mode"] = "mentions"
        write_json(self.swarm / "members.json", self.roster)
        self._messages(
            dict(self.board, agent="one", seq=3, time="10:02:06"),
            dict(self.board, seq=1, text="@coordinator [done] confidential", time="2026-01-01 10:02:05"),
            dict(self.board, seq=2, time="10:02:06"))
        with mock.patch.object(live.scanner, "_load_board", wraps=live.scanner._load_board) as load:
            snap = live.observe(self.slug)
        self.assertEqual(load.call_count, 1)
        group = snap["groups"][0]
        self.assertEqual(group["first"], {"name":"two", "task":"Check spacing",
                         "seq":1, "at":"10:02:05", "status":"delivered"})
        self.assertEqual({w["name"]:w["seq"] for w in group["members"]}, {"one":3, "two":1})
        self.assertIn("Check links", str(snap))
        for text in ("private notes", "Original label", "confidential", "abc123", "/etc/", "[done]"):
            self.assertNotIn(text, str(snap))

    def test_uncertain_sequence_never_awards_first(self):
        self.roster["members"]["one"]["wake_mode"] = "mentions"
        write_json(self.swarm / "members.json", self.roster)
        for earliest in (dict(self.board, text="quote [done] in the reply"),
                         dict(self.board, seq=2), dict(self.board, seq=0)):
            self._messages(earliest, dict(self.board, agent="one", seq=2))
            self.assertNotIn("first", live.observe(self.slug)["groups"][0])
        self._messages(dict(self.board, time="28:61:01"))
        g = live.observe(self.slug)["groups"][0]
        self.assertEqual(g["first"]["name"], "two")
        self.assertNotIn("at", g["first"])

    def test_no_reuse_of_previous_round_assignments_or_first(self):
        self.slice.update(worker_tasks={"two":"First pass"}, round=2)
        write_json(self.manifest, self.record)
        group = live.observe(self.slug)["groups"][0]
        self.assertNotIn("first", group)
        self.assertNotIn("First pass", str(group))
        self.slice.update(worker_tasks_round=2, worker_tasks={"two":"Check again"})
        write_json(self.manifest, self.record)
        second = live.observe(self.slug)["groups"][0]
        self.assertIn("Check again", str(second))
        self.assertNotIn("first", second)

    def test_waiting_has_planned_work_without_counting_members(self):
        self.slice["worker_tasks"] = {"one":"Check links", "two":"Check layout"}
        write_json(self.manifest, self.record)
        write_json(self.swarm / "members.json", {"members":{}})
        self._messages()
        result = live.invoke(dict(self.params, live_only=True), True)
        snap = result["structuredContent"]
        self.assertEqual(snap["total"], 0)
        self.assertEqual(len(snap["groups"][0]["planned"]), 2)
        self.assertNotIn("0/0", str(result["content"]))
        self.assertNotIn("first", snap["groups"][0])

    def test_public_labels_only_and_no_extraction_from_prompts(self):
        self.slice["worker_tasks"] = {"two":"password 123456", "one":"see /tmp/work"}
        write_json(self.manifest, self.record)
        write_json(self.swarm / "plan.json", {"tasks":{"two":"private prompt",
                   "one":{"display_title":"url https://invalid.invalid", "title":"private title"}}})
        self._messages(dict(self.board, agent="coordinator", text="[done] private prompt"))
        g = live.observe(self.slug)["groups"][0]
        self.assertNotIn("first", g)
        self.assertFalse(any("task" in w for w in g["members"]))
        self.assertNotIn("private", str(g))
        self.assertEqual(live.feedback.public_tasks({"x":"A\nB","y":"<b>","z":"密钥","../q":"Read",
            "a":"A"*41,"b":"  核对  手机排版 ","c":None,"d":"123456789","e":"\u202ehidden"}),
            {"b":"核对 手机排版"})

    def test_large_fleet_is_compact_and_uses_per_board_order(self):
        for number in range(11):
            self.roster["members"]["extra"+str(number)] = {
                "role":"worker", "conversation_id":"unique"+str(number), "wake_mode":"working"}
        self.slice["worker_tasks"] = {"one":"Inspect layout"}
        write_json(self.swarm / "members.json", self.roster)
        write_json(self.manifest, self.record)
        group = live.observe(self.slug)["groups"][0]
        self.assertEqual(group["total"], 13)
        self.assertEqual(group["focus"]["task"], "Inspect layout")
        self.assertEqual(group["first"]["name"], "two")
        self.assertNotIn("members", group)
        self.assertNotIn("extra10", str(group))

    def test_register_worker_task_and_reject_unsafe_title_atomically(self):
        cli = ROOT.parents[1] / "scripts" / "swarm_fleet.py"
        if not cli.is_file():
            self.skipTest("CLI is shipped separately in plugin-only installs")
        command = [sys.executable, "-B", str(cli), "register", "--manifest", str(self.manifest),
                   "--registry", str(self.registry), "--worker-task", "verify:one:Scan links"]
        def register(*args):
            return subprocess.run(command+list(args), capture_output=True, text=True, timeout=20,
                                  env=dict(os.environ, SUPERSWARM_LIVE="0"))
        old = self.manifest.read_bytes()
        self.assertNotEqual(register("--worker-task", "verify:two:/tmp/draft").returncode, 0)
        self.assertEqual(self.manifest.read_bytes(), old)
        self.assertEqual(register("--dry-run").returncode, 0)
        self.assertEqual(self.manifest.read_bytes(), old)
        res = register("--worker-task", "verify:two:Check phone")
        self.assertEqual(res.returncode, 0, res.stderr)
        group = live.observe(self.slug)["groups"][0]
        self.assertEqual({w["task"] for w in group["members"]}, {"Scan links", "Check phone"})


    def test_new_codex_launch_native_plan_titles_are_scoped(self):
        # The string form is the native plan format. Older fleets keep their private text.
        write_json(self.swarm / "plan.json", {"tasks":{"one":"核查手机布局", "two":"Read /tmp/files"}})
        self.assertNotIn("核查手机布局", str(live.observe(self.slug)))
        self.slice.update(public_plan_tasks=True)
        write_json(self.manifest, self.record)
        names = {w["name"]:w.get("task") for w in live.observe(self.slug)["groups"][0]["members"]}
        self.assertEqual(names, {"one":"核查手机布局", "two":None})
        self.slice.update(worker_tasks={"one":"核对图片"})
        write_json(self.manifest, self.record)
        latest = live.observe(self.slug)
        self.assertIn("核对图片", str(latest))
        self.assertNotIn("核查手机布局", str(latest))

    def test_separate_groups_do_not_share_receipts(self):
        self.record["sessions"].append(dict(self.slice, slice="other", conversation_id="session-b"))
        target = self.brain / "session-b" / ".system_generated/swarm"
        write_json(target / "members.json", {"members":{"one":self.roster["members"]["two"]}})
        write_json(target / "board.jsonl", dict(self.board, agent="one", seq=7))
        write_json(self.manifest, self.record)
        result = live.observe(self.slug)
        self.assertEqual([(g["first"]["name"], g["first"]["seq"]) for g in result["groups"]],
                         [("two",1), ("one",7)])
        self.assertNotIn("first", result)


    def test_descriptor_is_inline_and_read_only(self):
        show, read, check = live.TOOLS
        self.assertEqual(check["_meta"]["ui"], {"visibility":["model"]})
        self.assertEqual(show["_meta"]["openai/ui"]["preferredModelDisplayMode"], "inline")
        self.assertEqual(show["_meta"]["ui"]["resourceUri"], live.URI)
        self.assertEqual(read["_meta"]["ui"]["visibility"], ["app"])
        self.assertNotIn("resourceUri", read["_meta"]["ui"])
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in live.TOOLS))

    def test_static_resource_catalog_has_no_templates(self):
        calls = [
            ("initialize", {"protocolVersion": "2025-11-25"}),
            ("resources/templates/list", {}),
            ("resources/list", {}),
            ("tools/list", {}),
        ]
        req = "".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": m, "params": p}) + "\n"
                      for i, (m, p) in enumerate(calls))
        proc = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "codex_inline.py")],
                              input=req, text=True, capture_output=True, check=True, timeout=20)
        replies = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], list(range(len(calls))))
        self.assertEqual(replies[1]["result"], {"resourceTemplates": []})
        self.assertEqual([r["uri"] for r in replies[2]["result"]["resources"]], [live.URI])
        self.assertEqual([t["name"] for t in replies[3]["result"]["tools"]],
                         [live.SHOW, live.POLL, live.CHECK])

    def test_stdio_is_scoped(self):
        calls = [
            ("initialize", {"protocolVersion":"2025-11-25"}),
            ("tools/list", {}), ("resources/list", {}),
            ("resources/read", {"uri":live.URI}),
            ("tools/call", {"name":live.SHOW, "arguments":self.params}),
            ("tools/call", {"name":live.POLL, "arguments":self.params}),
            ("tools/call", {"name":"superswarm_kill", "arguments":self.params}),
        ]
        req = "".join(json.dumps({"jsonrpc":"2.0","id":i,"method":m,"params":p})+"\n" for i,(m,p) in enumerate(calls))
        run = subprocess.run([sys.executable,"-I","-B",str(ROOT/"codex_inline.py")],input=req, capture_output=True,
                             timeout=20, text=True, check=True)
        replies = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual(len(replies),len(calls))
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"],"superswarm_inline")
        self.assertEqual([t["name"] for t in replies[1]["result"]["tools"]],[live.SHOW,live.POLL,live.CHECK])
        self.assertEqual([r["uri"] for r in replies[2]["result"]["resources"]],[live.URI])
        html=replies[3]["result"]["contents"][0]
        self.assertEqual(html["mimeType"],"text/html;profile=mcp-app")
        self.assertNotIn("<!-- __EXT_APPS_BUNDLE__ -->",html["text"])
        self.assertIn("__McpExtApps.App",html["text"])
        self.assertIn("app.callServerTool",html["text"])
        self.assertEqual(replies[4]["result"]["structuredContent"]["total"],2)
        self.assertNotIn("_meta",replies[5]["result"])
        self.assertEqual(replies[6]["error"]["code"],-32602)
        self.assertFalse(self.manifest.with_suffix(".inline.json").exists())

    def test_live_only_never_reads_history(self):
        with mock.patch.object(history, "read_prior", side_effect=AssertionError("history read")):
            response = live.invoke(dict(self.params, live_only=True), True)
        self.assertNotIn("superswarm/observations", response["_meta"])
        self.assertTrue(response["structuredContent"]["live_only"])
        self.assertFalse(self.manifest.with_suffix(".inline.json").exists())
        for args in [dict(self.params, live_only=1), dict(self.params, live_only="true")]:
            self.assertTrue(live.invoke(args, True)["isError"])
        self.assertTrue(live.invoke(dict(self.params, display_mode="inline"), False)["isError"])
        self.assertTrue(live.check_inline(self.params)["isError"])

    def test_preflight_requires_separate_fresh_visible_polls_for_same_view(self):
        params = {"fleet_id": "new-fleet"}
        snap = live.invoke(dict(params, live_only=True), True)["structuredContent"]
        self.assertEqual(snap["connection"], "waiting")
        target = dict(params, view_id=snap["view_id"])
        def ready():
            return live.check_inline(target)["structuredContent"]["inline_ready"]
        self.assertFalse(ready())
        other = live.invoke(dict(params, live_only=True), True)["structuredContent"]
        self.assertNotEqual(other["view_id"], snap["view_id"])
        with mock.patch.object(live.time, "monotonic", return_value=100) as tick:
            for args in (params, dict(target, display_mode="other"),
                         dict(target, display_mode="unknown"), dict(target, fleet_id=self.slug, display_mode="inline"),
                         dict(target, view_id=other["view_id"], display_mode="inline")):
                live.invoke(args, False)
                tick.return_value += 2
                live.invoke(args, False)
                self.assertFalse(ready())
            visible = dict(target, display_mode="inline")
            live.invoke(visible, False)
            live.invoke(visible, False)
            self.assertFalse(ready())
            tick.return_value += 2
            live.invoke(visible, False)
            self.assertTrue(ready())
            self.assertFalse(live.check_inline(dict(target, fleet_id=self.slug))["structuredContent"]["inline_ready"])
            tick.return_value += live._FRESH + 1
            self.assertFalse(ready())
            live.invoke(visible, False)
            self.assertFalse(ready())
            tick.return_value += 2
            live.invoke(visible, False)
            self.assertTrue(ready())
            live.invoke(dict(target, display_mode="other"), False)
            self.assertFalse(ready())

    def test_preflight_is_bounded_and_fails_closed(self):
        with mock.patch.object(live, "_VIEW_LIMIT", 2), mock.patch.object(live, "_VIEWS", {}):
            first = live.invoke(self.params, True)["structuredContent"]
            for _ in range(2):
                live.invoke(self.params, True)
            self.assertEqual(len(live._VIEWS), 2)
            self.assertNotIn(first["view_id"], live._VIEWS)
            old = dict(self.params, view_id=first["view_id"])
            self.assertFalse(live.check_inline(old)["structuredContent"]["inline_ready"])

    def test_only_exact_registered_id(self):
        for value in [None, "", "..", "../file", "a/b", " x", 7, "a"*129, "ok\n"]:
            self.assertTrue(live.invoke({"fleet_id":value},True)["isError"])
        self.assertTrue(live.invoke({"fleet_id":self.slug,"path":"/etc/passwd"},False)["isError"])
        self.assertEqual(live.observe("missing")["connection"], "waiting")
        self.record["fleet_id"]="other"
        write_json(self.manifest,self.record)
        self.assertEqual(live.invoke(self.params,True)["structuredContent"]["connection"],"unavailable")

    def test_redacted_and_consistent(self):
        self.record["title"]="/tmp/private/secret.txt"
        self.slice["title"]="abc@example.org"
        write_json(self.manifest,self.record)
        result=live.invoke(self.params,True)
        data=result["structuredContent"]
        self.assertEqual((data["total"],data["working"],data["delivered"]),(2,1,1))
        self.assertEqual(data["initiator"],"codex")
        for value in ("confidential","session-a","abc123","def456","/tmp/private","/etc","example.org","HANDOFF",str(self.root)):
            self.assertNotIn(value,json.dumps(result))
        self.assertEqual(sum(data[k] for k in live.feedback.COUNTERS),data["total"])

    def test_unreadable_roster_retains_last_observation(self):
        (self.swarm/"members.json").write_text('{"members":')
        self.assertEqual(live.invoke(self.params,False)["structuredContent"]["connection"],"unavailable")

    def test_signoff_not_inferred_from_handoff(self):
        row=live.scanner._scan_fleet_session(self.slug,self.record,self.slice,0,1,self.brain,self.root/"cli",False)
        row.update(state="done",board_done=True,handoff_ok=True,delivery_md_exists=True)
        with mock.patch.object(live.scanner,"_scan_fleet_session",return_value=row):
            before=live.observe(self.slug)
            self.assertEqual((before["phase"],before["signed"],before["ready"]),("review",0,1))
            self.slice["accepted"]=True
            write_json(self.manifest,self.record)
            after=live.observe(self.slug)
            self.assertEqual((after["phase"],after["signed"]),("done",1))

    def test_reload_and_invalid_trail(self):
        with mock.patch.object(live, "_now", return_value="2026-02-15T05:05:31.010Z"):
            self.assertEqual(live.record_point(self.slug),1)
            self.assertEqual(live.record_point(self.slug),1)
        self.roster["members"]["one"]["wake_mode"]="mentions"
        write_json(self.swarm/"members.json",self.roster)
        with mock.patch.object(live, "_now", return_value="2026-02-15T05:05:35.050Z"):
            self.assertEqual(live.record_point(self.slug),2)
        meta=live.invoke(self.params,True)["_meta"]
        self.assertEqual([x["working"] for x in meta["superswarm/observations"]],[1,0])
        self.assertNotIn("_meta",live.invoke(self.params,False))
        trail=self.manifest.with_suffix(".inline.json")
        obj=json.loads(trail.read_text())
        obj["points"][0]["rows"][0]["counts"]["working"]=-1
        write_json(trail,obj)
        self.assertNotIn("superswarm/observations",live.invoke(self.params,True)["_meta"])
        trail.write_text("broken")
        self.assertEqual(live.invoke(self.params,True)["structuredContent"]["connection"],"ok")

    def test_local_supervisor_will_not_replace_foreign_json(self):
        file = self.manifest.with_suffix(".inline.json")
        file.write_text("unrelated", encoding="utf-8")
        with self.assertRaises(ValueError):
            live.record_point(self.slug)
        self.assertEqual(file.read_text(), "unrelated")

    def test_wrong_launch_and_member_in_trail(self):
        live.record_point(self.slug)
        trail=self.manifest.with_suffix(".inline.json")
        obj=json.loads(trail.read_text())
        obj["points"][0]["rows"][0]["members"][0][0]="untrusted-content"
        write_json(trail,obj)
        self.assertNotIn("untrusted-content",json.dumps(live.invoke(self.params,True)))
        obj["launched_at"]="2025-01-01T00:00:00.000Z"
        write_json(trail,obj)
        self.assertNotIn("superswarm/observations",live.invoke(self.params,True)["_meta"])


if __name__ == "__main__":
    unittest.main()

import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

AD = Path(__file__).resolve().parents[1] / "ad"


class Case(unittest.TestCase):
    """A state directory, a git repository and Claude Code sessions of its own."""

    sandbox = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="ad-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(os.path.realpath(tmp.name))
        self.fake = self.root / "fake"
        self.fake.mkdir()
        self.repo = self.root / "shop"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("commit", "-q", "--allow-empty", "-m", "feat: start")
        self.sessions = {}
        self.open("one")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null",
                        *map(str, args)], cwd=self.repo, check=True, capture_output=True)

    def open(self, session, busy=True, account="default"):
        """A session with a process behind it, listed by the fake `claude agents`."""
        if session not in self.sessions:
            process = subprocess.Popen(["sleep", "300"])
            self.addCleanup(process.wait)
            self.addCleanup(process.kill)
            self.sessions[session] = {"account": account, "process": process}
        self.sessions[session]["busy"] = busy
        self.publish()

    def close(self, session):
        process = self.sessions.pop(session)["process"]
        process.kill()
        process.wait()
        self.publish()

    def publish(self):
        for f in self.fake.glob("sessions-*"):
            f.unlink()
        accounts = {}
        for name, s in self.sessions.items():
            accounts.setdefault(s["account"], []).append(
                {"sessionId": name, "pid": s["process"].pid, "status": "busy" if s["busy"] else "idle"})
        for account, listed in accounts.items():
            (self.fake / f"sessions-{account}").write_text(json.dumps(listed))

    def say(self, session, **entry):
        """Adds a line to the session's transcript."""
        folder = self.root / "home/.claude/projects/shop"
        folder.mkdir(parents=True, exist_ok=True)
        at = datetime.now(timezone.utc) + timedelta(seconds=1)
        line = {"type": "user", "timestamp": at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
                "origin": {"kind": "human"}, "message": {"content": "x"}, **entry}
        with open(folder / f"{session}.jsonl", "a") as f:
            f.write(json.dumps(line) + "\n")

    def ad(self, *args, session="one", code=0, cwd=None):
        env = {"PATH": f"{AD.parent / 'tests/bin'}:{os.environ['PATH']}", "HOME": str(self.root / "home"),
               "FAKE": str(self.fake)}
        if session:
            s = self.sessions.get(session, {})
            env.update(CLAUDE_CODE_SESSION_ID=session, CLAUDE_CODE_ENTRYPOINT="cli")
            if s:
                env["CLAUDE_PID"] = str(s["process"].pid)
            if s.get("account", "default") != "default":
                env["CLAUDE_CONFIG_DIR"] = str(self.root / s["account"])
        wrap = ["sandbox-exec", "-f", str(self.sandbox)] if self.sandbox else []
        p = subprocess.run([*wrap, sys.executable, str(AD), *map(str, args)], cwd=cwd or self.repo, env=env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, code, p.stdout + p.stderr)
        return p.stdout + p.stderr

    def start(self, title="修登录闪退", **kw):
        return self.ad("start", title, **kw).split("｜")[0].split()[-1]

    def board(self, unreadable=0):
        out = json.loads(self.ad("list", "--json", session=None))
        self.assertEqual(out["unreadable"], unreadable)
        return out["tasks"]

    def state(self):
        [task] = self.board()
        return task["state"]

    def worktree(self, name="wt"):
        path = self.root / name
        self.git("worktree", "add", "-q", "-b", name, path)
        return path


class StateTest(Case):
    def test_started_task_is_being_worked_on(self):
        self.start("修  登录\n闪退")
        [task] = self.board()
        self.assertEqual((task["title"], task["state"], task["project"]), ("修 登录 闪退", "working", "shop"))
        self.assertEqual((task["session"]["id"], task["session"]["app"]), ("one", "terminal"))
        self.assertEqual(task["session"]["cwd"], str(self.repo))
        self.assertEqual(task["session"]["pid"], self.sessions["one"]["process"].pid)

    def test_question_waits_until_the_user_speaks(self):
        self.say("one")
        id = self.start()
        self.ad("stop", id, "--ask", "重试吗", "--recommend", "重试一次", "--blocks", "验收", "--ask", "推吗")
        # The user spoke before this, not after; the question counts even while the turn is still ending.
        path = self.root / "home/.claude/projects/shop/one.jsonl"
        self.assertTrue(path.exists())
        self.assertEqual(self.state(), "asking")
        self.open("one", busy=False)
        [task] = self.board()
        self.assertEqual(task["asks"], [{"question": "重试吗", "recommend": "重试一次", "blocks": "验收"},
                                        {"question": "推吗", "recommend": None, "blocks": None}])
        self.say("one")
        self.open("one", busy=True)
        self.assertEqual(self.state(), "working")
        self.assertEqual(self.board()[0]["asks"], [])
        # Stopped again without saying why: the old question is back.
        self.open("one", busy=False)
        self.assertEqual(self.state(), "asking")

    def test_folder_of_the_session_not_of_the_command(self):
        self.say("one", cwd="/started/here")
        (self.repo / "sub").mkdir()
        id = self.start(cwd=self.repo / "sub")
        report = self.root / "report.html"
        report.write_text("x")
        self.ad("stop", id, "看报告", "--report", report)
        self.open("one", busy=False)
        [task] = self.board()
        self.assertEqual((task["session"]["cwd"], task["report"]), ("/started/here", str(report)))

    def test_answer_given_while_busy(self):
        id = self.start()
        self.say("one")
        self.ad("stop", id, "--ask", "推吗")
        said = {"type": "queued_command", "prompt": "x"}
        self.say("one", type="attachment", origin=None, attachment={**said, "origin": {"kind": "peer"}})
        self.assertEqual(self.state(), "asking")
        self.say("one", type="attachment", origin=None, attachment={**said, "origin": {"kind": "human"}})
        self.assertEqual(self.state(), "working")

    def test_question_that_gets_covered_is_named(self):
        id = self.start()
        self.ad("stop", id, "--ask", "推吗", "--ask", "重试吗")
        self.assertIn("已经盖掉", out := self.ad("stop", id, "--ask", "重试吗"))
        self.assertIn("推吗", out)
        self.assertNotIn("已经盖掉", self.ad("stop", id, "--ask", "重试吗"))

    def test_what_is_made_later_leaves_the_question(self):
        id, path = self.start(), self.worktree()
        record = self.root / "record.md"
        record.write_text("状态: approved\n")
        self.ad("stop", id, "--ask", "推吗")
        self.ad("start", id, "--worktree", path, "--record", record)
        [task] = self.board()
        self.assertEqual((task["state"], task["worktrees"], task["record"]), ("asking", [str(path)], str(record)))
        self.ad("start", id, code=3)
        self.ad("start", "0101-01", "--worktree", path, code=3)

    def test_av_ad_background_work_does_not_hide_a_question(self):
        id = self.start()
        self.say("one")
        self.ad("stop", id, "--ask", "推吗")
        self.say("one", origin={"kind": "task-notification"})
        self.say("one", origin=None, toolUseResult={"stdout": ""})
        self.say("one", origin=None, isMeta=True)
        self.open("one", busy=True)
        self.assertEqual(self.state(), "asking")
        self.say("one", origin=None, toolUseResult={"answers": {"推吗": "推"}})
        self.assertEqual(self.state(), "working")

    def test_av_ad_answer_that_cannot_be_read_keeps_the_question(self):
        id = self.start()
        self.ad("stop", id, "--ask", "推吗")  # there is no transcript
        self.assertEqual(self.state(), "asking")
        self.say("one")
        self.ad("stop", id, "--ask", "推吗")
        (self.root / "home/.claude/projects/shop/one.jsonl").write_text("nonsense\n[]\n" * 100)
        self.assertEqual(self.state(), "asking")

    def test_reason_and_no_reason(self):
        id = self.start()
        self.open("one", busy=False)
        self.assertEqual((self.state(), self.board()[0]["reason"]), ("stopped", None))
        self.assertIn("原因：没说", self.ad("list", session=None))
        self.ad("stop", id, "等约束迁移")
        self.assertEqual((self.state(), self.board()[0]["reason"]), ("stopped", "等约束迁移"))

    def test_last_stop_replaces_the_one_before(self):
        id = self.start()
        self.ad("stop", id, "--ask", "推吗")
        self.ad("stop", id, "等约束迁移")
        self.open("one", busy=False)
        self.assertEqual((self.state(), self.board()[0]["asks"]), ("stopped", []))

    def test_stop_needs_exactly_one_kind(self):
        id = self.start()
        self.ad("stop", id, code=3)
        self.ad("stop", id, "原因", "--ask", "推吗", code=3)
        self.ad("stop", id, "--recommend", "推", code=3)
        self.ad("stop", id, " ", code=3)
        self.assertEqual(self.state(), "working")

    def test_closed_session_is_interrupted_until_it_is_resumed(self):
        id = self.start()
        tree = self.worktree()
        question = {"question": "推吗", "recommend": None, "blocks": None}
        self.ad("stop", id, "--ask", "推吗", "--worktree", tree)
        self.close("one")
        [task] = self.board()
        self.assertEqual((task["state"], task["asks"], task["worktrees"]), ("interrupted", [question], [str(tree)]))
        self.assertIn(f"worktree 还在：{tree}", self.ad("list", session=None))
        self.open("one", busy=False)  # the same id, another process
        self.assertEqual(self.state(), "asking")
        self.assertEqual(self.board()[0]["session"]["pid"], self.sessions["one"]["process"].pid)

    def test_headless_session_is_not_listed_but_runs(self):
        self.start()
        for f in self.fake.glob("sessions-*"):
            f.unlink()
        self.assertEqual(self.state(), "working")

    def test_window_that_moved_on_to_another_session(self):
        id = self.start()
        self.sessions["two"] = self.sessions.pop("one")
        self.publish()
        self.assertEqual(self.state(), "interrupted")
        self.open("three")  # not only the one in the same window
        self.ad("stop", id, "--ask", "推吗", session="three")
        self.assertEqual(self.state(), "asking")

    def test_accounts_are_asked_separately(self):
        self.open("two", busy=False, account="work")
        self.start("甲")
        self.start("乙", session="two")
        self.assertEqual([(t["title"], t["state"]) for t in self.board()], [("甲", "working"), ("乙", "stopped")])

    def test_order_and_no_tasks(self):
        self.assertEqual(self.board(), [])
        self.assertIn("没有登记的活", self.ad("list"))
        first, second, third = self.start("甲"), self.start("乙"), self.start("丙")
        self.ad("stop", second, "--ask", "推吗")
        self.assertEqual([t["title"] for t in self.board()], ["乙", "丙", "甲"])
        self.assertEqual(len({first, second, third}), 3)


class UnreadableTest(Case):
    def test_av_ad_broken_file_is_counted_not_skipped(self):
        id = self.start()
        good = self.root / f"home/.local/state/agent-deputy/tasks/{id}.json"
        data = json.loads(good.read_text())
        for n, text in enumerate(["", "{}", "[]", json.dumps({**data, "session": None}),
                                  json.dumps({**data, "stop": {"at": "x"}}),
                                  json.dumps({k: v for k, v in data.items() if k != "updated"}),
                                  json.dumps({**data, "session": {**data["session"], "pid": "1"}})]):
            good.with_name(f"0101-{n + 10}.json").write_text(text)
        self.assertEqual(len(self.board(unreadable=7)), 1)
        self.assertIn("读不懂的登记", self.ad("list", code=1))
        self.ad("end", "0101-10", code=1)

    def test_av_ad_unknown_session_state_is_counted_not_guessed(self):
        self.start()
        (self.fake / "fail").touch()
        self.assertEqual(self.board(unreadable=1), [])
        self.assertIn("读不到会话状态", self.ad("list", code=1, session=None))
        # The session itself knows that it is open.
        self.assertIn("在做", self.ad("list"))

    def test_unknown_status_of_one_session_leaves_the_others(self):
        self.open("two")
        self.start("甲")
        self.start("乙", session="two")
        path = self.fake / "sessions-default"
        listed = json.loads(path.read_text())
        del listed[0]["status"]
        path.write_text(json.dumps(listed))
        self.assertEqual([t["title"] for t in self.board(unreadable=1)], ["乙"])

    def test_number_of_a_process_that_is_used_again(self):
        """Without ps there is no start time to compare; a process younger than the registration is another one."""
        id = self.start()
        path = self.root / f"home/.local/state/agent-deputy/tasks/{id}.json"
        data = json.loads(path.read_text())
        self.sessions["other"] = self.sessions.pop("one")
        self.sessions.clear()
        self.publish()
        data["session"]["pid_started"] = None
        path.write_text(json.dumps(data))
        self.assertEqual(self.state(), "working")
        data["session"]["seen"] -= 60
        path.write_text(json.dumps(data))
        self.assertEqual(self.state(), "interrupted")

    def test_sandboxed_session(self):
        """Neither ps nor `claude agents` can be run there."""
        self.sandbox = self.root / "sandbox.sb"
        self.sandbox.write_text('(version 1)(allow default)(deny process-exec (literal "/bin/ps"))')
        (self.fake / "fail").touch()
        id = self.start()
        self.ad("stop", id, "--ask", "推吗")
        self.assertIn("问：推吗", self.ad("list"))
        self.ad("end", id, "--resolved", "推了")


class EndTest(Case):
    def test_av_ad_end_takes_it_off_the_board(self):
        id = self.start()
        self.assertIn("已完成", self.ad("end", id))
        self.assertEqual(self.board(), [])
        self.assertIn("没有", self.ad("end", id, code=3))
        self.assertNotEqual(self.start(), id)

    def test_av_ad_end_refuses_an_open_question(self):
        id = self.start()
        self.ad("stop", id, "--ask", "请连上手机")
        self.assertIn("请连上手机", self.ad("end", id, code=3))
        self.ad("end", id, "--resolved", " ", code=3)
        self.assertEqual(len(self.board()), 1)
        self.ad("end", id, "--resolved", "连上了，验过")
        self.assertEqual(self.board(), [])

    def test_av_ad_end_refuses_an_unfinished_record(self):
        record = self.repo / "record.md"
        record.write_text("# x\n\n类型: bugfix · 来源: 会话 · 状态: approved\n")
        id = self.start()
        self.ad("stop", id, "--ask", "批准吗", "--record", record)
        self.assertIn("不是 done", self.ad("end", id, "--resolved", "批准了", code=3))
        record.write_text("# 改掉 状态: done 的判断\n\n类型: bugfix · 状态: draft\n\n## 结果\n\n状态: done\n")
        self.ad("end", id, "--resolved", "批准了", code=3)
        for head in ("来源: 会话（用户：“状态: done 才算”） · 状态: approved", "状态: approved · 来源: “状态: done”",
                     "- **状态**: `approved`"):
            record.write_text(head + "\n")
            self.assertIn("approved", self.ad("end", id, "--resolved", "批准了", code=3))
        record.write_text("没有状态行\n")
        self.ad("end", id, "--resolved", "批准了", code=3)
        record.unlink()
        self.assertIn("找不到执行记录", self.ad("end", id, "--resolved", "批准了", code=3))
        moved = self.repo / "moved.md"
        moved.write_text("类型: bugfix · 状态: done\n")
        self.ad("end", id, "--resolved", "批准了", "--record", moved, "--no-report", "跑一遍测试就能重现")
        self.assertEqual(self.board(), [])

    def test_av_ad_end_refuses_a_worktree_that_is_still_there(self):
        id, tree = self.start(), self.worktree()
        self.ad("stop", id, "等合入", "--worktree", tree)
        for how in ([], ["--drop", "不做了"]):
            self.assertIn(str(tree), self.ad("end", id, *how, code=3))
        self.assertEqual(self.board()[0]["worktrees"], [str(tree)])
        self.git("worktree", "remove", tree)
        self.ad("end", id)
        self.assertEqual(self.board(), [])

    def test_av_ad_end_refuses_a_worktree_only_half_removed(self):
        id, tree = self.start(), self.worktree()
        self.ad("stop", id, "等合入", "--worktree", tree)
        subprocess.run(["rm", "-r", tree], check=True)
        self.assertIn("prune", self.ad("end", id, code=3))
        self.git("worktree", "prune")
        self.ad("end", id)

    def test_av_ad_end_refuses_a_worktree_nobody_registered(self):
        old = self.worktree("old")
        id, tree = self.start(), self.worktree("new")
        out = self.ad("end", id, code=3)
        self.assertIn(str(tree), out)
        self.assertNotIn(str(old), out)
        self.ad("end", id, "--not-mine", tree)
        self.assertEqual(self.board(), [])

    def test_av_ad_end_refuses_the_worktree_the_work_goes_on_in(self):
        """It was there before the registration, but not as somebody else's."""
        path = self.worktree()
        id = self.start(cwd=path)
        self.assertIn(str(path), self.ad("end", id, code=3))
        self.ad("start", id, "--worktree", path)
        self.ad("end", id, code=3)
        self.git("worktree", "remove", path)
        self.ad("end", id)

    def test_submodule_is_no_worktree(self):
        self.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", self.repo, "sub")
        self.assertNotIn("--worktree", self.ad("start", "x", cwd=self.repo / "sub"))

    def test_other_repository_with_a_registered_worktree(self):
        other = self.root / "other"
        other.mkdir()
        def git(*args):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null",
                            "-C", other, *args], check=True, capture_output=True)
        git("init", "-q")
        git("commit", "-q", "--allow-empty", "-m", "feat: start")
        for name in ("old", "one", "two"):
            if name == "one":
                id = self.start()
            git("worktree", "add", "-q", "-b", name, self.root / f"other-{name}")
            if name == "one":
                self.ad("start", id, "--worktree", self.root / "other-one")
        git("worktree", "remove", self.root / "other-one")
        out = self.ad("end", id, code=3)
        self.assertIn("other-two", out)
        self.assertNotIn("other-old", out)

    def test_worktree_of_another_task_does_not_block(self):
        first, tree = self.start("甲"), self.worktree()
        second = self.ad("start", "乙", "--worktree", tree).split("｜")[0].split()[-1]
        self.ad("end", first)
        self.ad("end", second, code=3)

    def test_av_ad_dropping_skips_questions_and_record(self):
        record = self.repo / "record.md"
        record.write_text("状态: draft\n")
        id = self.start()
        self.ad("stop", id, "--ask", "批准吗", "--record", record)
        self.ad("end", id, "--drop", "", code=3)
        self.assertIn("不做了", self.ad("end", id, "--drop", "先不修了"))
        self.assertEqual(self.board(), [])

    def test_only_worktrees_can_be_registered(self):
        id = self.start()
        for path in (self.root / "nowhere", self.fake, self.repo):
            self.ad("stop", id, "x", "--worktree", path, code=3)
        self.ad("stop", id, "x", "--report", self.root / "nothing.html", code=3)

    def test_outside_a_repository(self):
        id = self.start(cwd=self.root)
        self.assertEqual(self.board()[0]["project"], self.root.name)
        self.ad("end", id, cwd=self.root)


class StageTest(Case):
    STAGES = ["explore", "sign", "cases", "red", "build", "review", "verify", "clean", "deliver"]
    WORDS = ["摸底", "签署", "定用例", "先红", "实现", "审查", "验证", "清理", "交付"]

    def where(self):
        [task] = self.board()
        return task["stage"], task["progress"]

    def test_stage_and_count_are_reported(self):
        id = self.start()
        self.assertEqual(self.where(), (None, None))
        self.ad("step", id, "实现", "2/4")
        self.assertEqual(self.where(), ("build", {"done": 2, "total": 4}))
        self.assertIn("实现 2/4", self.ad("list"))
        # The next stage starts without the count of the one before.
        self.ad("step", id, "审查")
        self.assertEqual(self.where(), ("review", None))

    def test_every_stage_in_both_spellings_also_backwards(self):
        id = self.start()
        for word, code in reversed(list(zip(self.WORDS, self.STAGES))):
            for spelling in (word, code):
                self.ad("step", id, spelling)
                self.assertEqual(self.where()[0], code)

    def test_av_ad_wrong_step_changes_nothing(self):
        id = self.start()
        self.ad("step", id, "实现", "2/4")
        for wrong in (["编码"], [""], ["实现", "5/4"], ["实现", "0/0"], ["实现", "-1/4"], ["实现", "一半"],
                      ["实现", "2"], ["实现", "2/4/6"], ["实现", "²/4"]):
            self.ad("step", id, *wrong, code=3)
            self.assertEqual(self.where(), ("build", {"done": 2, "total": 4}), wrong)
        self.ad("step", "0101-99", "实现", code=3)
        self.open("two")
        self.ad("step", id, "审查", session="two", code=3)
        self.assertEqual(self.where()[0], "build")

    def test_av_ad_step_leaves_the_question(self):
        id = self.start()
        self.ad("stop", id, "--ask", "推吗")
        self.ad("step", id, "交付")
        [task] = self.board()
        self.assertEqual((task["state"], [a["question"] for a in task["asks"]]), ("asking", ["推吗"]))
        self.ad("stop", id, "--ask", "推吗")
        self.assertEqual(self.where()[0], "deliver")

    def test_registered_before_there_were_stages(self):
        id = self.start()
        path = self.root / "home/.local/state/agent-deputy/tasks" / f"{id}.json"
        old = json.loads(path.read_text())
        old.pop("stage", None)
        old.pop("progress", None)
        path.write_text(json.dumps(old))
        self.assertEqual(self.where(), (None, None))
        self.ad("step", id, "验证")
        self.assertEqual(self.where()[0], "verify")

    def test_many_at_once_lose_nothing(self):
        ids = [self.start(f"活 {n}") for n in range(4)]
        with ThreadPoolExecutor(8) as pool:
            jobs = [pool.submit(self.ad, "step", id, "实现", f"{n + 1}/9") for n, id in enumerate(ids)]
            jobs += [pool.submit(self.ad, "stop", id, "--ask", f"问 {id}") for id in ids]
            [job.result() for job in jobs]
        found = {t["id"]: (t["progress"], t["asks"][0]["question"]) for t in self.board()}
        self.assertEqual(found, {id: ({"done": n + 1, "total": 9}, f"问 {id}") for n, id in enumerate(ids)})


class VerifyTest(Case):
    """Whether agent-verify was used is read from the transcript; whether it is needed is for the agent to say."""

    HINT = "没看到这件用过 agent-verify"

    def use(self, name, *, session="one", sub=False, ago=0, **input):
        folder = self.root / "home/.claude/projects/shop"
        folder = folder / session / "subagents" if sub else folder
        folder.mkdir(parents=True, exist_ok=True)
        at = datetime.now(timezone.utc) - timedelta(seconds=ago)
        line = {"type": "assistant", "timestamp": at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
                "message": {"content": [{"type": "tool_use", "name": name, "input": input}]}}
        with open(folder / ("agent-1.jsonl" if sub else f"{session}.jsonl"), "a") as f:
            f.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")

    def record(self, status):
        path = self.repo / "record.md"
        path.write_text(f"类型: bugfix · 状态: {status}\n")
        return path

    def test_missing_use_is_named_from_the_cases_on(self):
        id = self.start()
        for stage in ("摸底", "签署"):
            self.assertNotIn(self.HINT, self.ad("step", id, stage))
        self.assertNotIn(self.HINT, self.ad("stop", id, "--ask", "批准吗", "--record", self.record("draft")))
        self.assertIn(self.HINT, self.ad("step", id, "定用例"))
        self.assertIn(self.HINT, self.ad("step", id, "实现", "1/2"))
        self.assertIn(self.HINT, self.ad("stop", id, "等编译"))

    def test_missing_use_is_named_at_a_stop_without_any_stage(self):
        id = self.start()
        self.assertIn(self.HINT, self.ad("stop", id, "--ask", "请连上手机", "--record", self.record("approved")))

    def test_any_way_of_using_it_counts(self):
        uses = [("Skill", {"skill": "agent-verify"}, False), ("Skill", {"skill": "agent-verify"}, True),
                ("Read", {"file_path": "/x/skills/agent-verify/SKILL.md"}, False),
                ("Bash", {"command": "cd x && av --root . start"}, False),
                ("Bash", {"command": "av start --root ."}, False),
                ("Read", {"file_path": "/x/agent-verify/skill/SKILL.md"}, False),
                ("Bash", {"command": "XDG_STATE_HOME=$T av start"}, False),
                ("Bash", {"command": "for i in a b; do av record $ID $i --pass; done"}, False),
                ("Bash", {"command": "av --root \"/a b\" start # 开始"}, False),
                ("Bash", {"command": "id=$(av --root $d start | head -1)"}, False),
                ("Bash", {"command": "cli/target/debug/av review $ID 可信 \"都看过\""}, False),
                ("Bash", {"command": "av record 1228-01 --temp \"看过\""}, True)]
        for n, (name, input, sub) in enumerate(uses):
            with self.subTest(input=input, sub=sub):
                self.open(f"s{n}")
                self.say(f"s{n}")
                id = self.start(f"活 {n}", session=f"s{n}")
                self.assertIn(self.HINT, self.ad("step", id, "定用例", session=f"s{n}"))
                self.use(name, session=f"s{n}", sub=sub, ago=-1, **input)
                self.assertNotIn(self.HINT, self.ad("step", id, "实现", session=f"s{n}"))
                self.ad("end", id, session=f"s{n}")

    def test_what_only_mentions_it_does_not_count(self):
        self.use("Skill", skill="agent-verify", ago=60)  # for the task before
        id = self.start()
        self.use("Skill", skill="agent-verify-ui", ago=-1)
        self.use("Bash", command="grep -rn agent-verify docs; av list", ago=-1)
        self.use("Bash", command="av --help | head; av start --help 2>&1 | head -12; av record -h", ago=-1)
        self.use("Bash", command="cat > notes.md <<'E'\nav end 没跑，项目没接入\n要先跑 av start 才行\nE", ago=-1)
        self.use("Bash", command="cat > notes.md <<'E'\nav start\nE\ngit status", ago=-1)
        self.use("Agent", prompt="别忘了 agent-verify/SKILL.md 和 av start", ago=-1)
        self.say("one", message={"content": "用 agent-verify"})
        self.assertIn(self.HINT, self.ad("step", id, "定用例"))

    def test_use_is_remembered_by_the_next_session(self):
        id = self.start()
        self.assertIn(self.HINT, self.ad("step", id, "定用例"))
        self.use("Skill", skill="agent-verify", ago=-1)  # nothing is registered after this
        self.close("one")
        self.open("two")
        self.assertNotIn(self.HINT, self.ad("step", id, "实现", session="two"))

    def test_av_ad_end_refuses_neither_report_nor_reason(self):
        id = self.start()
        self.ad("step", id, "定用例")
        self.ad("step", id, "交付")
        self.assertIn("--no-report", self.ad("end", id, code=3))
        self.ad("end", id, "--no-report", " ", code=3)
        self.assertEqual(len(self.board()), 1)
        self.ad("end", id, "--no-report", "跑一遍测试就能重现")
        self.assertEqual(self.board(), [])
        report = self.root / "report.html"
        report.write_text("x")
        id = self.start()
        self.ad("step", id, "定用例")
        self.ad("end", id, "--report", report)

    def test_giving_the_reason_keeps_the_count_and_can_be_taken_back(self):
        id = self.start()
        self.ad("step", id, "定用例")
        self.assertIn(f'ad step {id} 实现 --no-report', self.ad("step", id, "实现", "2/4"))
        self.assertIn("实现 2/4", self.ad("step", id, "实现", "--no-report", "跑一遍测试就能重现"))
        self.assertNotIn("实现 2/4", self.ad("step", id, "实现"))
        self.assertIn(self.HINT, self.ad("step", id, "实现", "--no-report", ""))
        self.ad("end", id, code=3)

    def test_reason_given_early_ends_the_reminders(self):
        id = self.start()
        self.assertNotIn(self.HINT, self.ad("step", id, "定用例", "--no-report", "跑一遍  测试就能重现"))
        self.assertIn("不出报告：跑一遍 测试就能重现", self.ad("list", id))
        self.assertNotIn(self.HINT, self.ad("step", id, "验证"))
        self.assertNotIn(self.HINT, self.ad("stop", id, "等编译"))
        self.ad("end", id)

    def test_small_and_dropped_ones_are_left_alone(self):
        id = self.start()
        self.assertNotIn(self.HINT, self.ad("stop", id, "等编译"))
        # A small change skips the cases and reports the one stage it is in.
        self.assertNotIn(self.HINT, self.ad("step", id, "实现"))
        self.ad("end", id)
        id = self.start()
        self.ad("step", id, "先红")
        self.ad("step", id, "实现")
        self.assertIn("--no-report", self.ad("end", id, code=3))
        self.ad("end", id, "--drop", "不做了")

    def test_registered_before_this_was_asked(self):
        id = self.start()
        path = self.root / "home/.local/state/agent-deputy/tasks" / f"{id}.json"
        old = json.loads(path.read_text())
        for key in ("cased", "verified", "no_report"):
            old.pop(key, None)
        old["stage"] = "review"
        path.write_text(json.dumps(old))
        self.assertEqual(self.state(), "working")
        self.assertIn(self.HINT, self.ad("step", id, "验证"))


class DoneTest(Case):
    def done(self):
        return json.loads(self.ad("list", "--json", session=None))["done"]

    def file(self, id):
        return self.root / "home/.local/state/agent-deputy/done" / f"{id}.json"

    def age(self, id, **ago):
        at = datetime.now(timezone.utc) - timedelta(**ago)
        kept = json.loads(self.file(id).read_text())
        kept["ended"] = at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        self.file(id).write_text(json.dumps(kept))

    def test_finished_task_keeps_its_report(self):
        report = self.root / "report.html"
        report.write_text("x")
        first, second = self.start("甲"), self.start("乙")
        self.ad("end", first, "--report", self.root / "nothing.html", code=3)
        self.assertEqual((len(self.board()), self.done()), (2, []))
        self.ad("end", first, "--report", report)
        self.ad("end", second)
        latest, before = self.done()
        self.assertEqual((before["id"], before["title"], before["project"], before["report"]),
                         (first, "甲", "shop", str(report)))
        self.assertEqual((latest["id"], latest["report"]), (second, None))
        self.assertLess(before["ended"], latest["ended"])
        report.unlink()
        self.assertIsNone(self.done()[1]["report"])

    def test_dropped_task_is_nowhere(self):
        self.ad("end", self.start(), "--drop", "先不修了")
        self.assertEqual((self.board(), self.done()), ([], []))

    def test_seven_days(self):
        report = self.root / "report.html"
        report.write_text("x")
        old, young, future = [self.start(name) for name in ("旧", "新", "时间拨回去了")]
        for id in (old, young, future):
            self.ad("end", id, "--report", report)
        self.age(old, days=7, minutes=1)
        self.age(young, days=6, hours=23)
        self.age(future, days=-2)
        self.assertEqual({d["id"] for d in self.done()}, {young, future})
        self.ad("end", self.start("再做一件"))
        self.assertFalse(self.file(old).exists())
        self.assertTrue(self.file(young).exists() and report.exists())

    def test_unreadable_one_is_counted(self):
        kept, broken = self.start("甲"), self.start("乙")
        self.ad("end", kept)
        self.ad("end", broken)
        self.file(broken).write_text('{"id": "x"')
        out = json.loads(self.ad("list", "--json", session=None))
        self.assertEqual(([d["id"] for d in out["done"]], out["unreadable"]), ([kept], 1))


class AuthTest(Case):
    def test_decisions_are_kept_in_order_with_the_words(self):
        first, second = self.start("甲"), self.start("乙")
        self.ad("auth", first, second, "--allow", "提交", "--allow", "推送", "--said", "做完提交并推送")
        self.ad("auth", first, "--deny", "推送", "--said", "先别推送")
        out = self.ad("list", first)
        self.assertLess(out.index("允许 推送（“做完提交并推送”）"), out.index("不许 推送（“先别推送”）"))
        self.assertNotIn("不许", self.ad("list", second))
        by_title = {t["title"]: [(a["allow"], a["action"]) for a in t["auth"]] for t in self.board()}
        self.assertEqual(by_title, {"甲": [(True, "提交"), (True, "推送"), (False, "推送")],
                                    "乙": [(True, "提交"), (True, "推送")]})

    def test_nothing_is_written_when_one_id_is_wrong(self):
        id = self.start()
        self.ad("auth", id, "0101-01", "--allow", "推送", "--said", "推", code=3)
        self.ad("auth", id, "--said", "推", code=3)
        self.assertEqual(self.board()[0]["auth"], [])


class OwnerTest(Case):
    def test_only_a_closed_session_can_be_taken_over(self):
        id = self.start()
        self.open("two")
        for command in (["stop", id, "x"], ["end", id], ["auth", id, "--allow", "a", "--said", "b"]):
            self.assertIn("另一个还开着的会话", self.ad(*command, session="two", code=3))
        self.close("one")
        self.assertIn("接手", self.ad("stop", id, "--ask", "推吗", session="two"))
        self.assertEqual(self.board()[0]["session"]["id"], "two")

    def test_answer_in_the_session_that_took_over(self):
        self.say("one")
        id = self.start()
        self.ad("stop", id, "--ask", "推吗")
        self.close("one")
        self.open("two")
        self.say("two", timestamp="2020-01-01T00:00:00.000Z")
        self.ad("auth", id, "--deny", "推送", "--said", "先别推", session="two")
        self.assertEqual(self.state(), "asking")
        self.say("two")
        self.assertEqual(self.state(), "working")

    def test_unknown_owner_is_left_alone(self):
        id = self.start()
        self.open("two")
        self.sessions["one"]["process"].kill()
        self.sessions["one"]["process"].wait()
        (self.fake / "fail").touch()
        self.ad("stop", id, "x", session="two", code=1)

    def test_only_inside_a_session(self):
        self.assertIn("CLAUDE_CODE_SESSION_ID", self.ad("start", "x", session=None, code=3))


if __name__ == "__main__":
    unittest.main()

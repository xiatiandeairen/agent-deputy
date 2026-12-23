"""U1: `ad sites` judges each situation right and always reports its control checks.

Each test builds a throwaway remote, a clone and a deputy worktree, then runs the real
command and reads its JSON lines.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

AD = Path(__file__).resolve().parents[1] / "ad"

# Keep the user's git config (hooks, signing, includeIf) out of the fixtures.
GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, env=GIT_ENV, check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(cwd, name, text="x\n"):
    Path(cwd, name).write_text(text)
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", f"feat: {name}")
    return git(cwd, "rev-parse", "HEAD")


class Fixture:
    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ad-sites-")).resolve()
        self.remote = self.tmp / "remote.git"
        self.repo = self.tmp / "repo"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.remote))
        git(self.tmp, "clone", "-q", str(self.remote), str(self.repo))
        commit(self.repo, "base.txt")
        git(self.repo, "push", "-q", "origin", "main")

    def site(self, name):
        path = self.repo / ".agents" / "deputy" / "worktrees" / name
        git(self.repo, "worktree", "add", "-q", "-b", f"fix/{name}", str(path), "main")
        return path

    def other_clone(self):
        other = self.tmp / "other"
        git(self.tmp, "clone", "-q", str(self.remote), str(other))
        return other

    def run(self, *extra):
        p = subprocess.run(
            [sys.executable, str(AD), "sites", "--repo", str(self.repo), *extra],
            env=GIT_ENV, capture_output=True, text=True,
        )
        self.last_stderr = p.stderr
        lines = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
        control = next(l["control"] for l in lines if "control" in l)
        sites = {Path(l["path"]).name: l for l in lines if "path" in l}
        return p.returncode, control, sites

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class SitesTest(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def tearDown(self):
        self.f.close()

    def assert_controls_hit(self, control):
        # U1.7: the checks that could fail silently proved they can hit something.
        self.assertTrue(control["processes_check"], control)
        self.assertTrue(control["recent_check"], control)

    def test_av_recoverable_merged_site_is_recoverable(self):
        site = self.f.site("merged")
        commit(site, "fix.txt")
        git(self.f.repo, "merge", "-q", "--ff-only", "fix/merged")
        git(self.f.repo, "push", "-q", "origin", "main")
        code, control, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        self.assert_controls_hit(control)
        s = sites["merged"]
        self.assertTrue(s["merged"], s)
        self.assertEqual(s["merged_via"], "ancestor")
        self.assertEqual(s["merged_into"], "origin/main")
        self.assertTrue(s["recoverable"], s)

    def test_av_recoverable_local_only_commit_is_not_recoverable(self):
        site = self.f.site("local")
        sha = commit(site, "fix.txt")
        code, control, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        self.assert_controls_hit(control)
        s = sites["local"]
        self.assertFalse(s["merged"], s)
        self.assertIn(sha, s["local_only"])
        self.assertFalse(s["recoverable"], s)

    def test_av_recoverable_untracked_file_is_not_recoverable(self):
        site = self.f.site("untracked")
        Path(site, "notes.txt").write_text("only here\n")
        code, control, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        s = sites["untracked"]
        self.assertTrue(s["merged"], s)
        self.assertIn("notes.txt", s["untracked"])
        self.assertFalse(s["recoverable"], s)

    def test_av_recoverable_fetch_failure_counts_as_not_merged(self):
        site = self.f.site("nofetch")
        commit(site, "fix.txt")
        git(self.f.repo, "merge", "-q", "--ff-only", "fix/nofetch")
        git(self.f.repo, "push", "-q", "origin", "main")
        git(self.f.repo, "remote", "set-url", "origin", str(self.f.tmp / "gone.git"))
        code, control, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        self.assertFalse(control["fetch_ok"], control)
        s = sites["nofetch"]
        self.assertFalse(s["merged"], s)
        self.assertFalse(s["recoverable"], s)

    def test_av_recoverable_process_inside_site_is_reported(self):
        site = self.f.site("busy")
        proc = subprocess.Popen(["sleep", "60"], cwd=site)
        try:
            code, control, sites = self.f.run()
        finally:
            proc.kill()
            proc.wait()
        self.assertEqual(code, 0, self.f.last_stderr)
        self.assert_controls_hit(control)
        pids = [p["pid"] for p in sites["busy"]["processes"]]
        self.assertIn(proc.pid, pids)

    def test_av_recoverable_cherry_picked_patch_counts_as_merged(self):
        site = self.f.site("picked")
        sha = commit(site, "fix.txt")
        git(self.f.repo, "push", "-q", "origin", "fix/picked")
        other = self.f.other_clone()
        git(other, "fetch", "-q", "origin", "fix/picked")
        commit(other, "unrelated.txt")
        git(other, "cherry-pick", sha)
        git(other, "push", "-q", "origin", "main")
        git(self.f.repo, "push", "-q", "origin", "--delete", "fix/picked")
        code, control, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        s = sites["picked"]
        self.assertTrue(s["merged"], s)
        self.assertEqual(s["merged_via"], "patch-equivalent")
        self.assertTrue(s["recoverable"], s)

    def test_av_recoverable_tracked_change_is_not_recoverable(self):
        self.f.site("dirty")
        Path(self.f.repo, ".agents/deputy/worktrees/dirty/base.txt").write_text("edited\n")
        code, _, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        s = sites["dirty"]
        self.assertTrue(s["merged"], s)
        self.assertTrue(s["changes"], s)
        self.assertFalse(s["recoverable"], s)

    def test_av_recoverable_partly_picked_branch_is_not_merged(self):
        site = self.f.site("partial")
        first = commit(site, "one.txt")
        commit(site, "two.txt")
        git(self.f.repo, "push", "-q", "origin", "fix/partial")
        other = self.f.other_clone()
        git(other, "fetch", "-q", "origin", "fix/partial")
        commit(other, "unrelated.txt")
        git(other, "cherry-pick", first)
        git(other, "push", "-q", "origin", "main")
        git(self.f.repo, "push", "-q", "origin", "--delete", "fix/partial")
        code, _, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        self.assertFalse(sites["partial"]["merged"], sites["partial"])
        self.assertFalse(sites["partial"]["recoverable"])

    def test_av_recoverable_merge_commit_with_own_changes_is_not_equivalent(self):
        # git cherry skips merges: every plain commit below has an equivalent on main,
        # but the glue written inside the merge exists only here.
        site = self.f.site("merge")
        fix = commit(site, "fix.txt")
        other = self.f.other_clone()
        git(other, "checkout", "-q", "-b", "topic")
        topic = commit(other, "topic.txt")
        git(other, "push", "-q", "origin", "topic")
        git(other, "checkout", "-q", "main")
        git(self.f.repo, "push", "-q", "origin", "fix/merge")
        git(other, "fetch", "-q", "origin", "fix/merge")
        commit(other, "unrelated.txt")
        git(other, "cherry-pick", fix)
        git(other, "cherry-pick", topic)
        git(other, "push", "-q", "origin", "main")
        git(self.f.repo, "push", "-q", "origin", "--delete", "fix/merge")
        git(site, "fetch", "-q", "origin")
        git(site, "merge", "-q", "--no-ff", "--no-commit", "origin/topic")
        Path(site, "glue.txt").write_text("only in the merge\n")
        git(site, "add", "glue.txt")
        git(site, "commit", "-q", "-m", "chore: merge topic")
        code, _, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        self.assertFalse(sites["merge"]["merged"], sites["merge"])
        self.assertFalse(sites["merge"]["recoverable"])

    def test_av_recoverable_local_branch_is_refused_as_target(self):
        site = self.f.site("localline")
        commit(site, "fix.txt")
        git(self.f.repo, "branch", "develop/1.37", "fix/localline")
        code, _, _ = subprocess.run(
            [sys.executable, str(AD), "sites", "--repo", str(self.f.repo), "--target", "develop/1.37"],
            env=GIT_ENV, capture_output=True, text=True,
        ).returncode, None, None
        self.assertEqual(code, 1)

    def test_av_recoverable_given_remote_target_is_compared(self):
        site = self.f.site("feature")
        commit(site, "fix.txt")
        git(self.f.repo, "push", "-q", "origin", "fix/feature:team/feature-x")
        _, _, without = self.f.run()
        self.assertFalse(without["feature"]["recoverable"], without["feature"])
        code, control, sites = self.f.run("--target", "origin/team/feature-x")
        self.assertEqual(code, 0, self.f.last_stderr)
        self.assertIn("origin/team/feature-x", control["targets"])
        self.assertEqual(sites["feature"]["merged_into"], "origin/team/feature-x")
        self.assertTrue(sites["feature"]["recoverable"], sites["feature"])

    def test_av_recoverable_unpushed_submodule_commit_is_not_recoverable(self):
        sub_remote = self.f.tmp / "sub.git"
        git(self.f.tmp, "init", "-q", "--bare", "-b", "main", str(sub_remote))
        seed = self.f.tmp / "sub-seed"
        git(self.f.tmp, "clone", "-q", str(sub_remote), str(seed))
        commit(seed, "lib.txt")
        git(seed, "push", "-q", "origin", "main")
        git(self.f.repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(sub_remote), "lib")
        git(self.f.repo, "commit", "-q", "-m", "chore: add lib")
        git(self.f.repo, "push", "-q", "origin", "main")
        site = self.f.site("subfix")
        git(site, "-c", "protocol.file.allow=always", "submodule", "update", "-q", "--init")
        git(Path(site, "lib"), "checkout", "-q", "-b", "fix")
        commit(Path(site, "lib"), "patch.txt")
        git(site, "add", "lib")
        git(site, "commit", "-q", "-m", "fix: bump lib")
        git(self.f.repo, "merge", "-q", "--ff-only", "fix/subfix")
        git(self.f.repo, "push", "-q", "origin", "main")
        code, _, sites = self.f.run()
        self.assertEqual(code, 0, self.f.last_stderr)
        s = sites["subfix"]
        self.assertTrue(s["merged"], s)
        self.assertEqual([m["path"] for m in s["submodules_local_only"]], ["lib"])
        self.assertFalse(s["recoverable"], s)

    def test_av_recoverable_untouched_site_is_not_recent(self):
        site = self.f.site("old")
        two_days_ago = time.time() - 2 * 24 * 3600
        for root, dirs, files in os.walk(site, topdown=False):
            for n in [*files, *dirs]:
                os.utime(Path(root, n), (two_days_ago, two_days_ago), follow_symlinks=False)
        os.utime(site, (two_days_ago, two_days_ago))
        _, _, sites = self.f.run()
        self.assertFalse(sites["old"]["modified_within_24h"], sites["old"])
        Path(site, "base.txt").write_text("touched\n")
        _, _, sites = self.f.run()
        self.assertTrue(sites["old"]["modified_within_24h"], sites["old"])


if __name__ == "__main__":
    unittest.main()

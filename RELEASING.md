# Releasing agent-deputy

## Version numbers

agent-deputy uses `0.MINOR.PATCH` ([SemVer](https://semver.org/#spec-item-4)). The git tag is the only place the version is written: `v0.1.0`, release title `agent-deputy 0.1.0`. The skill and `ad` are released together under one number.

| Part | When it goes up |
| --- | --- |
| MINOR (`0.2.0`) | Something breaks for people who use it, or it can do something new |
| PATCH (`0.1.1`) | Only fixes, including wording that makes the agent follow an existing rule better |
| `1.0.0` | It has its first outside user. From then on breaking changes raise MAJOR |

Changes that reach nobody who uses it (README, `docs/`, `evals/`, `.agents/`, tests) do not need a release.

## Breaking changes

People and other tools depend on these, so a change to any of them is breaking:

- the skill name `agent-deputy`, and the paths `skill/` and `cli/ad`
- `ad`: its commands, arguments, exit codes, and the fields and states of `ad list --json`
- tasks already registered: a new `ad` has to read what an older one wrote under `~/.local/state/agent-deputy/`
- the names and order of the stages, and of the blocks of a delivery
- anything that lets the agent do more without asking than before

Mark it in the commit body: `BREAKING CHANGE: <what users change>`.

## Steps

1. Be on `main`, clean and level with `origin/main`: `git fetch && git status -sb`.
2. Read what changed since the last tag: `git log -p v<last>..main -- skill cli/ad`. It decides the version number.
3. Run `just test`, also with the oldest Python supported: `/usr/bin/python3 cli/tests/run.py` on macOS.
4. If `skill/` changed, run the scenarios it affects in `evals/evals.json` and compare with the last release. They cost money: `AD_EVAL_MAX_USD` sets the limit.
5. Write the notes to a file: only what a user notices, grouped as Added, Changed, Removed and Fixed, breaking changes first. Check it with `gitleaks dir <file> --no-banner --redact`.
6. Tag and publish:

   ```bash
   git tag -a v<version> -m "agent-deputy <version>"
   git push origin v<version>
   gh release create v<version> --verify-tag --title "agent-deputy <version>" --notes-file <file>
   ```

7. Check it: `gh release view v<version>` and `git ls-remote --tags origin`.

A published tag is not moved. If a release is wrong, fix it and publish the next PATCH.

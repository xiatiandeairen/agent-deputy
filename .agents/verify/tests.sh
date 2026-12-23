#!/bin/sh
# 跑 cli/tests 的全部单测，把逐条结果写成批量脚本认得的 cargo 文本格式。
cd "$(dirname "$0")/../.." || exit 2
out=$(mktemp -d "${TMPDIR:-/tmp}/deputy-tests.XXXXXX")
python3 - "$out/record.txt" <<'PY'
import sys, unittest

class Record(unittest.TextTestResult):
    def startTest(self, test): super().startTest(test); self.word = "ok"
    def addSkip(self, test, reason): super().addSkip(test, reason); self.word = "ignored"
    def addFailure(self, test, err): super().addFailure(test, err); self.word = "FAILED"
    def addError(self, test, err): super().addError(test, err); self.word = "FAILED"
    def addExpectedFailure(self, test, err): super().addExpectedFailure(test, err); self.word = "ignored"
    def addUnexpectedSuccess(self, test): super().addUnexpectedSuccess(test); self.word = "FAILED"
    def stopTest(self, test):
        super().stopTest(test)
        record.write(f"test {test.id().rsplit('.', 1)[-1]} ... {self.word}\n")

with open(sys.argv[1], "w") as record:
    suite = unittest.defaultTestLoader.discover("cli/tests")
    result = unittest.TextTestRunner(resultclass=Record).run(suite)
sys.exit(0 if result.wasSuccessful() and result.testsRun else 1)
PY
code=$?
echo "record=$out/record.txt format=cargo-text"
exit $code

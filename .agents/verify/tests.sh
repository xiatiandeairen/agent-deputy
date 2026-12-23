#!/bin/sh
# 跑 cli/tests 的全部单测，把逐条结果写成批量脚本认得的 cargo 文本格式。
cd "$(dirname "$0")/../.." || exit 2
out=$(mktemp -d "${TMPDIR:-/tmp}/deputy-tests.XXXXXX")
python3 cli/tests/run.py "$out/record.txt"
code=$?
echo "record=$out/record.txt format=cargo-text"
exit $code

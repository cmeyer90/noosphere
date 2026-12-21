#!/usr/bin/env bash
# Only trusted main-branch code goes into the isolated worker. The submission
# and source bytes enter as data. Do not fall back to a networked process.
set -euo pipefail
stage=$(mktemp -d /tmp/noosphere-offline.XXXXXXXX)
trap 'rm -rf -- "$stage"' EXIT
cp -r review tools "$stage/"
cp -r "$RUNNER_TEMP/proposal" "$stage/packet"
cp "$RUNNER_TEMP/ai/review.gguf" "$stage/"
tar -xzf "$RUNNER_TEMP/ai/llama.tgz" --no-same-owner -C "$stage"
python3 -m pip install --require-hashes --no-deps --no-compile --only-binary=:all: \
    --disable-pip-version-check --target "$stage" -r review/requirements.txt
chmod -R a+rX,go-w "$stage"
cd "$stage"
ulimit -c 0
ulimit -f 65536
ulimit -v 8388608
# A fresh network namespace, no credentials or supplementary groups, no Git
# checkout and no ability to elevate privileges. Never stream model output.
result=0
sudo -n unshare --net -- /usr/bin/setpriv --reuid=nobody --regid=nogroup \
    --clear-groups --bounding-set=-all --no-new-privs /usr/bin/env -i PATH=/usr/bin:/bin \
    HOME=/nonexistent /usr/bin/python3 -B -s -m review.judge packet \
    llama-b13556/llama-completion review.gguf > "$RUNNER_TEMP/decision" 2> "$RUNNER_TEMP/worker-errors" || result=$?

if [[ -s "$RUNNER_TEMP/decision" ]]; then
    head -c 4096 "$RUNNER_TEMP/decision" >> "$GITHUB_STEP_SUMMARY"
else
    echo 'Offline review unavailable. Check the isolated worker and retry.' | tee -a "$GITHUB_STEP_SUMMARY"
    exit 1
fi
# Emit only known descriptions of failed decisions. Keep the original exit code.
if [[ "$result" != 0 ]]; then
    python3 -m review.feedback "$RUNNER_TEMP/decision" || echo 'See the run summary.'
fi
case "$result" in
    0) echo 'verdict=clear' >> "$GITHUB_OUTPUT" ;;
    3) echo 'verdict=concerns' >> "$GITHUB_OUTPUT" ;;
esac
exit "$result"

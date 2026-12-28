#!/bin/bash
# One upload: check it with main's tools, then merge it, hold it for review, or refuse it.  (PR, AUTHOR from env)
set -u
REF="$1"
OUT=$(mktemp); GITHUB_OUTPUT="$OUT" python3 tools/review.py decide "$REF" >/dev/null || { echo "check crashed"; exit 1; }
get() { python3 - "$OUT" "$1" <<'PY'
import sys
k=sys.argv[2]; lines=open(sys.argv[1]).read().split("\n"); out=[]; i=0
while i < len(lines):
    l=lines[i]
    if l.startswith(k+"<<EOF"):
        i+=1
        while i < len(lines) and lines[i] != "EOF": out.append(lines[i]); i+=1
    elif l.startswith(k+"="): out.append(l[len(k)+1:])
    i+=1
print("\n".join(out))
PY
}
DECISION=$(get decision); NOTES=$(get notes); MOVE=$(get move); NEW=$(get new)
echo "decision: $DECISION"
case "$DECISION" in
  merge)
    printf 'Checks passed, added to the library.\n\n%s\n' "$NOTES" > body.txt
    gh pr comment "$PR" --body-file body.txt
    if [ "$AUTHOR" = "A-Hackers-Guide" ]; then
      # the owner's own commits go in as they are (fast-forward), so every commit keeps the owner's noreply address;
      # GitHub marks the pull request merged once its commits are on main
      git checkout -q main && git merge -q --ff-only "$REF" 2>/dev/null || git merge -q --no-ff --no-edit "$REF" || exit 1
      git push -q origin main || exit 1
    else
      gh pr merge "$PR" --squash || exit 1
      git checkout -q main && git pull -q --ff-only origin main
    fi
    python3 tools/review.py index; git add index.json
    git diff --cached --quiet || { git commit -qm "Update index"; git push -q origin main; } ;;
  conflict)
    rm -rf ../hold; mkdir -p ../hold
    for f in $MOVE; do mkdir -p "../hold/$(dirname "$f")"; cp "$f" "../hold/$f"; done
    for f in $NEW; do mkdir -p "../hold/$(dirname "$f")"; git show "$REF:$f" > "../hold/$f"; done
    if git ls-remote --exit-code --heads origin dev >/dev/null; then git checkout -q -B dev origin/dev; else git checkout -q -B dev main; fi
    cp -R ../hold/plans/. plans/; git add plans
    git diff --cached --quiet || git commit -qm "Held for review: plans that disagree (#$PR)"
    git push -q origin dev
    git checkout -q main
    for f in $MOVE; do git rm -q "$f"; done
    python3 tools/review.py index; git add -A plans index.json
    git diff --cached --quiet || { git commit -qm "Hold disagreeing plans for review (#$PR)"; git push -q origin main; }
    printf 'Two plans for the same movie disagree, so both moved to the dev branch for review.\n\n%s\n\nUpload: #%s\n' "$NOTES" "$PR" > body.txt
    gh issue create --title "Plans disagree: review needed (#$PR)" --body-file body.txt
    gh pr close "$PR" --comment "Disagrees with a plan already in the library. Both are on the dev branch now; see the new issue." ;;
  *)
    printf 'This upload did not pass the checks:\n\n%s\n' "$NOTES" > body.txt
    gh pr close "$PR" --comment "$(cat body.txt)" ;;
esac
# upload branches made in this repository are tidied up
HEAD=$(gh pr view "$PR" --json headRefName,isCrossRepository --jq 'select(.isCrossRepository|not) | .headRefName')
case "$HEAD" in upload/*) git push -q origin --delete "$HEAD" || true ;; esac

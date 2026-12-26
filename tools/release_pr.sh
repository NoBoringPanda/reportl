#!/usr/bin/env bash
# The only release step with write credentials. Never update an existing head.
set -euo pipefail
branch="release/$VERSION"
test "$(git branch --show-current)" = "$branch"
test "$(git rev-parse HEAD)" = "$BASE"
gh auth setup-git
remote=$(git ls-remote origin refs/heads/main "refs/tags/v$VERSION" "refs/heads/$branch")
if [[ $(awk '$2=="refs/heads/main" {print $1}' <<<"$remote") != "$BASE" ||
      "$remote" == *"refs/tags/v$VERSION"* ]]; then
    echo "Main changed or tag exists. Recheck the release boundary." >&2
    exit 1
fi
existing=$(gh pr list --base main --state open --limit 1000 --json headRefName,headRepositoryOwner,url \
    --jq '.[] | select(.headRefName | startswith("release/")) | [.headRepositoryOwner.login,.headRefName,.url] | @tsv')
head=$(awk -v ref="refs/heads/$branch" '$2==ref {print $1}' <<<"$remote")
if [[ -n "$existing" ]]; then
    if [[ -n "$head" && "$existing" != *$'\n'* &&
          "$existing" == "${GITHUB_REPOSITORY%/*}"$'\t'"$branch"$'\t'* ]] &&
          git merge-base --is-ancestor "$BASE" "$head" && [[ "$BASE" != "$head" ]]; then
        echo "Reusing $existing"
        exit 0
    fi
    echo "Stale or conflicting release PR. Reconcile it before retrying." >&2
    exit 1
fi
if [[ -n "$head" ]]; then
    # Recover a push followed by a failed PR creation only for the same tree.
    test "$(git rev-parse "$head^")" = "$BASE"
    git diff --cached --exit-code "$head"
else
    git -c user.name='reportl release' -c user.email='github-actions[bot]@users.noreply.github.com' \
        commit -m "chore(release): prepare v$VERSION"
    git push origin "HEAD:refs/heads/$branch"
fi
gh pr create --base main --head "$branch" --title "chore(release): prepare v$VERSION" \
    --body "Prepared from $BASE. Review the migration notes, confirm passing CI and fast-forward only the approved SHA."

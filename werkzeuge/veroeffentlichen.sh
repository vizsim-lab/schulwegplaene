#!/usr/bin/env bash
# Den Stand des internen Repos veröffentlichen. main, daten/suche und daten/schulen gehen von
# schulwegplaene-intern nach schulwegplaene, jeweils als ein Commit ohne die interne Vorgeschichte:
#
#   werkzeuge/veroeffentlichen.sh "Was sich geändert hat"
#
# Auf main schließt der Commit an den letzten veröffentlichten an. Die beiden Branches mit den Funden
# werden ersetzt; so bleibt nichts zurück, was später herausfällt. Von den Funden gehen nur Seiten und
# Links mit, keine Textauszüge, und vorher prüft der Namensfilter, ob sie oder das Protokoll noch
# Personen nennen: Was einmal öffentlich war, lässt sich nicht zurückholen. Er kennt nicht jeden
# Namen, neue Funde vorher also durchsehen. Ob die Tests auf main grün sind, muss man selbst nachsehen.
set -euo pipefail

INTERN=https://github.com/vizsim-lab/schulwegplaene-intern
OEFFENTLICH=https://github.com/vizsim-lab/schulwegplaene
text=${1:?"Aufruf: werkzeuge/veroeffentlichen.sh \"Was sich geändert hat\""}

repo=$(git rev-parse --show-toplevel)
cd "$repo"
ordner=$(mktemp -d)
trap 'rm -rf "$ordner"' EXIT

schulwegplaene() { (cd "$repo/pipeline" && uv run --quiet schulwegplaene "$@"); }

# Inhalt eines Ordners als Baum in Git ablegen, ohne das Arbeitsverzeichnis anzufassen
baum_aus() {
  export GIT_INDEX_FILE="$ordner/index"
  rm -f "$GIT_INDEX_FILE"
  (cd "$1" && git --git-dir="$repo/.git" --work-tree="$1" add -A -f .)
  git --git-dir="$repo/.git" write-tree
  unset GIT_INDEX_FILE
}

echo "Hole den internen Stand …"
for branch in main daten/suche daten/schulen; do
  git fetch -q "$INTERN" "+refs/heads/$branch:refs/veroeffentlichen/intern/$branch"
done

echo "Bereite die Funde auf und prüfe sie auf Namen …"
declare -A baum
baum[main]=$(git rev-parse "refs/veroeffentlichen/intern/main^{tree}")
mkdir "$ordner/main"
git archive refs/veroeffentlichen/intern/main pipeline/suche | tar x -C "$ordner/main"
schulwegplaene namen "$ordner/main/pipeline/suche"
for branch in daten/suche daten/schulen; do
  roh="$ordner/roh/$branch" fertig="$ordner/fertig/$branch"
  mkdir -p "$roh" "$fertig"
  git archive "refs/veroeffentlichen/intern/$branch" pipeline/suche | tar x -C "$roh"
  schulwegplaene funde-oeffentlich "$roh/pipeline/suche" "$fertig/pipeline/suche"
  schulwegplaene namen "$fertig/pipeline/suche"
  baum[$branch]=$(baum_aus "$fertig")
done

for branch in main daten/suche daten/schulen; do
  bisher=$(git ls-remote "$OEFFENTLICH" "refs/heads/$branch" | cut -f1)
  eltern=()
  if [ -n "$bisher" ]; then
    git fetch -q "$OEFFENTLICH" "+refs/heads/$branch:refs/veroeffentlichen/oeffentlich/$branch"
    if [ "$(git rev-parse "$bisher^{tree}")" = "${baum[$branch]}" ]; then
      echo "$branch: unverändert"
      continue
    fi
    if [ "$branch" = main ]; then eltern=(-p "$bisher"); fi
  fi
  commit=$(git commit-tree "${baum[$branch]}" "${eltern[@]}" -m "$text")
  if [ "$branch" = main ]; then
    git push -q "$OEFFENTLICH" "$commit:refs/heads/$branch"
  else
    git push -q --force "$OEFFENTLICH" "$commit:refs/heads/$branch"
  fi
  echo "$branch: $(git rev-parse --short "$commit")"
done

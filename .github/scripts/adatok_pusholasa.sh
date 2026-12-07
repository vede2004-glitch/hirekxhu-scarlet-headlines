#!/usr/bin/env bash
# Friss adatfájlok commitolása és pusholása. Ha nincs változás, nem csinál semmit.
set -u
git config --local user.email "action@github.com"
git config --local user.name "GitHub Action"
DATA="hirek_memoria.json hirek_archivum src/data/news.json archive pipeline_allapot.json szintezis_elutasitott.json"
# Fájlonként adjuk hozzá: egy még nem létező útvonal (pl. az első futáskor)
# nem akadályozhatja a többi fájl commitolását.
for p in $DATA; do
  if [ -e "$p" ]; then git add -- "$p"; fi
done
if git diff --staged --quiet; then
  echo "Nincs változás, commit és push kihagyva."
  exit 0
fi
# A [skip ci] a commit-üzenet ELEJÉN kell legyen: a Cloudflare csak előtagként
# veszi figyelembe (a GitHub Actions bárhol). Így az adatfrissítés nem indít buildet.
git commit -q -m "[skip ci] ${1:-update: friss hirek}"
for i in 1 2 3 4 5; do
  git fetch -q --depth=20 origin main
  if ! git rebase origin/main; then
    # Ütközés csak adatfájlban lehet: a most generált fájl EGÉSZBEN nyer
    # (soronkénti összefésülés érvénytelen JSON-t adhatna).
    # Rebase alatt a "theirs" a saját, most készült commitunk.
    for f in $(git diff --name-only --diff-filter=U); do
      git checkout --theirs -- "$f" && git add -- "$f"
    done
    GIT_EDITOR=true git rebase --continue || { git rebase --abort; sleep $((i * 5)); continue; }
  fi
  if git push origin HEAD:main; then exit 0; fi
  sleep $((i * 5))
done
exit 1

#!/usr/bin/env bash
# Atualiza o vault local com o remoto resolvendo conflitos de NOME pela regra
# "o nome do remoto vence": se a mesma nota foi renomeada no remoto e aqui para
# nomes diferentes, o renome local é desfeito antes do merge. O conteúdo editado
# localmente é preservado (o Git junta renome + edição sozinho).
#
# Uso (no Git Bash do Windows, ou em qualquer bash), dentro do vault:
#   bash scripts/resolve-name-conflicts.sh [remoto=origin] [branch=main]
#
# Segurança: não roda com alterações não commitadas nem com merge em andamento,
# e cria a branch local backup-local-<data> antes de qualquer mudança.
# Limitação: nomes de arquivo com TAB ou quebra de linha não são suportados.
set -euo pipefail

REMOTE="${1:-origin}"
BRANCH="${2:-main}"
UPSTREAM="$REMOTE/$BRANCH"
GITDIR="$(git rev-parse --git-dir)"

if [ -n "$(git status --porcelain)" ]; then
  echo "Erro: há alterações não commitadas. Faça commit (o obsidian-git faz isso sozinho) e rode de novo." >&2
  exit 1
fi
if [ -f "$GITDIR/MERGE_HEAD" ] || [ -d "$GITDIR/rebase-merge" ] || [ -d "$GITDIR/rebase-apply" ]; then
  echo "Erro: há um merge/rebase em andamento. Conclua ou aborte (git merge --abort) antes." >&2
  exit 1
fi

git fetch --quiet "$REMOTE" "$BRANCH"

if git merge-base --is-ancestor "$UPSTREAM" HEAD; then
  echo "Nada a mesclar: o local já contém o remoto."
  exit 0
fi

BASE="$(git merge-base HEAD "$UPSTREAM")"
BACKUP="backup-local-$(date +%Y%m%d-%H%M%S)"
git branch "$BACKUP" HEAD
echo "Backup local criado: $BACKUP"

# Imprime "antigo<TAB>novo" para cada renome entre dois commits.
list_renames() {
  local st a b
  while IFS= read -r -d '' st; do
    if [ "${st:0:1}" = "R" ]; then
      IFS= read -r -d '' a
      IFS= read -r -d '' b
      printf '%s\t%s\n' "$a" "$b"
    elif [ "${st:0:1}" = "C" ]; then
      IFS= read -r -d '' a
      IFS= read -r -d '' b
    else
      IFS= read -r -d '' a
    fi
  done < <(git -c core.quotepath=false diff -M --name-status -z "$1" "$2")
}

REMOTE_R=()
while IFS= read -r line; do REMOTE_R+=("$line"); done < <(list_renames "$BASE" "$UPSTREAM")
LOCAL_R=()
while IFS= read -r line; do LOCAL_R+=("$line"); done < <(list_renames "$BASE" HEAD)

TAB=$'\t'
REVERTED=0
for r in ${REMOTE_R[@]+"${REMOTE_R[@]}"}; do
  r_old="${r%%"$TAB"*}"
  r_new="${r#*"$TAB"}"
  for l in ${LOCAL_R[@]+"${LOCAL_R[@]}"}; do
    l_old="${l%%"$TAB"*}"
    l_new="${l#*"$TAB"}"
    if [ "$r_old" = "$l_old" ] && [ "$r_new" != "$l_new" ]; then
      if [ -e "$l_new" ] && [ ! -e "$r_old" ]; then
        echo "Nome do remoto vence: '$l_new' volta a '$r_old' (remoto: '$r_new')"
        git mv "$l_new" "$r_old"
        REVERTED=$((REVERTED + 1))
      else
        echo "Aviso: não foi possível desfazer o renome de '$r_old' automaticamente; resolva à mão." >&2
      fi
    fi
  done
done

if [ "$REVERTED" -gt 0 ]; then
  git commit -q -m "Desfaz $REVERTED renome(s) local(is): o nome do remoto vence"
fi

if git merge --no-edit "$UPSTREAM"; then
  echo "Merge concluído."
else
  echo "Restaram conflitos de conteúdo. Resolva-os, ou use 'git merge --abort' e volte ao estado salvo em $BACKUP." >&2
  exit 1
fi

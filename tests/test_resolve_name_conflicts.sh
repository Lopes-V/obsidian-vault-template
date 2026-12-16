#!/usr/bin/env bash
# Testes de scripts/resolve-name-conflicts.sh em repositórios simulados.
# Uso: bash tests/test_resolve_name_conflicts.sh
set -uo pipefail

SCRIPT="$(cd "$(dirname "$0")/.." && pwd)/scripts/resolve-name-conflicts.sh"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
unset GIT_CONFIG_COUNT
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); echo "  ok   - $1"; }
bad()  { FAIL=$((FAIL+1)); echo "  FAIL - $1"; }
check(){ if eval "$2"; then ok "$1"; else bad "$1"; fi; }

# setup: cria remoto bare + clones a (central) e b (cliente). Arquivo base com acento e espaço.
setup() {
  T="$(mktemp -d)"; cd "$T"
  git init -q --bare -b main remote.git
  git clone -q remote.git a 2>/dev/null
  ( cd a
    printf '*.md merge=union\n' > .gitattributes
    printf 'l1\nl2\nl3\nl4\nl5\nl6\nl7\nl8\n' > "Redes Básicas.md"
    printf 'o1\no2\no3\n' > outra.md
    git add -A; git commit -qm base; git push -q origin main 2>/dev/null )
  git clone -q remote.git b 2>/dev/null
}
cleanup() { cd /; rm -rf "$T"; }

echo "S1: rename/rename (remoto normaliza, cliente renomeia diferente e edita)"
setup
( cd a; git mv "Redes Básicas.md" redes-basicas.md; git commit -qm n; git push -q origin main 2>/dev/null )
( cd b; git mv "Redes Básicas.md" redes_basicas.md
  printf 'l1\nl2\nl3\nl4\nl5\nl6\nl7\nl8\nEDICAO-B\n' > redes_basicas.md
  git add -A; git commit -qm "b" )
cd b; out="$(bash "$SCRIPT" 2>&1)"; rc=$?
check "saiu com 0" "[ $rc -eq 0 ]"
check "só o nome do remoto existe" "[ -f redes-basicas.md ] && [ ! -e redes_basicas.md ] && [ ! -e 'Redes Básicas.md' ]"
check "edição local preservada" "grep -q EDICAO-B redes-basicas.md"
check "sem conflitos pendentes" "[ -z \"\$(git diff --name-only --diff-filter=U)\" ] && [ -z \"\$(git status --porcelain)\" ]"
check "branch de backup local criada" "git branch --list 'backup-local-*' | grep -q backup-local"
check "mensagem informa a regra" "echo \"\$out\" | grep -q 'Nome do remoto vence'"
cleanup

echo "S2: só o remoto renomeou; cliente só editou"
setup
( cd a; git mv "Redes Básicas.md" redes-basicas.md; git commit -qm n; git push -q origin main 2>/dev/null )
( cd b; printf 'l1\nl2\nl3\nl4\nl5\nl6\nl7\nl8\nEDICAO-B\n' > "Redes Básicas.md"; git add -A; git commit -qm b )
cd b; out="$(bash "$SCRIPT" 2>&1)"; rc=$?
check "saiu com 0" "[ $rc -eq 0 ]"
check "renome do remoto aplicado e edição mantida" "[ -f redes-basicas.md ] && grep -q EDICAO-B redes-basicas.md && [ ! -e 'Redes Básicas.md' ]"
check "não desfez nada" "! echo \"\$out\" | grep -q 'Nome do remoto vence'"
cleanup

echo "S3: só o cliente renomeou; remoto editou outro arquivo"
setup
( cd a; printf 'o1\no2\no3\nREMOTO\n' > outra.md; git commit -qam r; git push -q origin main 2>/dev/null )
( cd b; git mv "Redes Básicas.md" meu-nome.md; git commit -qm b )
cd b; out="$(bash "$SCRIPT" 2>&1)"; rc=$?
check "saiu com 0" "[ $rc -eq 0 ]"
check "nome local mantido" "[ -f meu-nome.md ] && [ ! -e 'Redes Básicas.md' ]"
check "alteração do remoto recebida" "grep -q REMOTO outra.md"
check "não desfez nada" "! echo \"\$out\" | grep -q 'Nome do remoto vence'"
cleanup

echo "S4: mesmo renome nos dois lados"
setup
( cd a; git mv "Redes Básicas.md" redes-basicas.md; git commit -qm n; git push -q origin main 2>/dev/null )
( cd b; git mv "Redes Básicas.md" redes-basicas.md; git commit -qm b )
cd b; out="$(bash "$SCRIPT" 2>&1)"; rc=$?
check "saiu com 0" "[ $rc -eq 0 ]"
check "um arquivo só" "[ -f redes-basicas.md ] && [ \"\$(ls *.md | wc -l)\" -eq 2 ]"
cleanup

echo "S5: alterações não commitadas"
setup
( cd a; printf 'x\n' >> outra.md; git commit -qam r; git push -q origin main 2>/dev/null )
cd b; printf 'sujo\n' >> outra.md
out="$(bash "$SCRIPT" 2>&1)"; rc=$?
check "recusa (código 1)" "[ $rc -eq 1 ]"
check "não alterou nada" "grep -q sujo outra.md && ! grep -q '^x$' outra.md"
cleanup

echo "S6: já atualizado"
setup
cd b; out="$(bash "$SCRIPT" 2>&1)"; rc=$?
check "saiu com 0 e avisou" "[ $rc -eq 0 ] && echo \"\$out\" | grep -q 'Nada a mesclar'"
cleanup

echo "S7: renome em subpasta com acento e espaço"
setup
( cd a; mkdir -p "02 Estudos"; git mv "Redes Básicas.md" "02 Estudos/Redes Básicas.md"; git commit -qm m; git push -q origin main 2>/dev/null )
( cd b; git pull -q --no-rebase origin main 2>/dev/null )
( cd a; git mv "02 Estudos/Redes Básicas.md" "02 Estudos/redes-basicas.md"; git commit -qm n; git push -q origin main 2>/dev/null )
( cd b; git mv "02 Estudos/Redes Básicas.md" "02 Estudos/redes basicas.md"; printf 'EDICAO-B\n' >> "02 Estudos/redes basicas.md"; git add -A; git commit -qm b )
cd b; out="$(bash "$SCRIPT" 2>&1)"; rc=$?
check "saiu com 0" "[ $rc -eq 0 ]"
check "nome do remoto vence com edição preservada" "[ -f '02 Estudos/redes-basicas.md' ] && grep -q EDICAO-B '02 Estudos/redes-basicas.md' && [ ! -e '02 Estudos/redes basicas.md' ]"
cleanup

echo
echo "Resultado: $PASS ok, $FAIL falhas"
[ "$FAIL" -eq 0 ]

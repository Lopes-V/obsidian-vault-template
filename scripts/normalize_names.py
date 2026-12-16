#!/usr/bin/env python3
"""Normaliza nomes de notas .md do vault: minúsculas, sem acento, hífens.

Padrão final: ``redes-basicas.md``. Determinístico, sem IA.

- Por padrão só SIMULA (dry-run). Com --apply renomeia com ``git mv`` e reescreve
  os [[wikilinks]] das outras notas, mantendo o texto exibido via alias.
- Ignora README.md, CLAUDE.md, _index.md, notas diárias AAAA-MM-DD, notas sem
  título e pastas técnicas (.obsidian, .github, 99-Templates, 99-Anexos...).
- Nunca sobrescreve arquivo. Em colisão de nome ou stem ambíguo, pula e avisa.
- Notas alteradas há menos de --min-age-minutes ficam para a próxima execução.
- Disjuntor: se houver mais renomes que --max-renames, aborta sem alterar nada.

Códigos de saída: 0 ok | 2 disjuntor | 10 (--check) há renomes pendentes.
Limitação: só trata [[wikilinks]]; links Markdown [texto](arquivo.md) não são
reescritos.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from pathlib import PurePosixPath

EXCLUDED_DIRS = {
    ".git", ".github", ".obsidian", ".trash",
    "99-Templates", "99-Anexos", "scripts", "tests",
}
EXCLUDED_NAMES = {"README.md", "CLAUDE.md", "_index.md"}
UNTITLED_RE = re.compile(r"^(sem t[ií]tulo|untitled)( \d+)?$", re.IGNORECASE)
DAILY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WIKILINK_RE = re.compile(r"(!?)\[\[([^\[\]|#]*)(#[^\[\]|]*)?(\|[^\[\]]*)?\]\]")
MAX_LEN = 80


def slugify(stem: str) -> str:
    """'Redes Básicas' -> 'redes-basicas'. Vazio se não sobrar nada válido."""
    s = unicodedata.normalize("NFKD", stem)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > MAX_LEN:
        s = s[:MAX_LEN].rstrip("-")
    return s


def git(root: str, *args: str) -> str:
    r = subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=root, capture_output=True, text=True, encoding="utf-8",
    )
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} falhou: {r.stderr.strip()}")
    return r.stdout


def tracked_notes(root: str) -> list[str]:
    out = git(root, "ls-files", "-z", "--", "*.md")
    return sorted(p for p in out.split("\0") if p)


def is_excluded(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return any(p in EXCLUDED_DIRS for p in parts[:-1]) or parts[-1] in EXCLUDED_NAMES


def last_commit_age_minutes(root: str, path: str, now: float) -> float | None:
    out = git(root, "log", "-1", "--format=%ct", "--", path).strip()
    if not out:
        return None
    return (now - int(out)) / 60


def plan(root: str, min_age: float, now: float | None = None):
    """Retorna (renames [(old, new)], skipped [(path, motivo)])."""
    now = time.time() if now is None else now
    all_md = tracked_notes(root)
    stem_count = Counter(PurePosixPath(p).stem.lower() for p in all_md)
    lower_paths = {p.lower() for p in all_md}
    renames: list[tuple[str, str]] = []
    skipped: list[tuple[str, str]] = []
    cands: list[tuple[str, str]] = []

    for p in all_md:
        if is_excluded(p):
            continue
        pp = PurePosixPath(p)
        stem = pp.stem
        if DAILY_RE.match(stem):
            continue
        if UNTITLED_RE.match(stem):
            skipped.append((p, "nota sem título (renomear manualmente)"))
            continue
        new_stem = slugify(stem)
        if not new_stem:
            skipped.append((p, "sem caracteres válidos para o nome"))
            continue
        if new_stem == stem:
            continue
        if stem_count[stem.lower()] > 1:
            skipped.append((p, "nome ambíguo: outra nota tem o mesmo nome"))
            continue
        age = last_commit_age_minutes(root, p, now)
        if age is None or age < min_age:
            skipped.append((p, "alterada recentemente (fica para a próxima execução)"))
            continue
        target = str(pp.with_name(new_stem + ".md"))
        if target.lower() != p.lower() and target.lower() in lower_paths:
            skipped.append((p, f"colisão: já existe {target}"))
            continue
        if stem_count.get(new_stem, 0) > 0 and new_stem != stem.lower():
            skipped.append((p, f"colisão: já existe outra nota chamada {new_stem}"))
            continue
        cands.append((p, target))

    targets = Counter(PurePosixPath(t).stem for _, t in cands)
    for old, new in cands:
        if targets[PurePosixPath(new).stem] > 1:
            skipped.append((old, f"colisão entre renomes para {new}"))
        else:
            renames.append((old, new))
    return renames, skipped


def rewrite_text(text: str, stem_map: dict[str, str], path_list: list[tuple[str, str]]) -> str:
    """Reescreve [[wikilinks]] fora de blocos/spans de código."""

    def repl(m: re.Match) -> str:
        embed, target, heading, alias = m.group(1), m.group(2), m.group(3), m.group(4)
        if not target:
            return m.group(0)
        ext = ""
        t = target
        if t.lower().endswith(".md"):
            ext, t = ".md", t[:-3]
        prefix, _, last = t.rpartition("/")
        if prefix == "":
            new_stem = stem_map.get(last.lower())
        else:
            full = t.lower()
            new_stem = next(
                (n for o, n in path_list if o == full or o.endswith("/" + full)), None
            )
        if new_stem is None:
            return m.group(0)
        new_target = (prefix + "/" if prefix else "") + new_stem + ext
        if not alias and not embed:
            alias = "|" + last
        return f"{embed}[[{new_target}{heading or ''}{alias or ''}]]"

    out, in_fence = [], False
    for line in text.split("\n"):
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        parts = re.split(r"(`[^`]*`)", line)
        for i in range(0, len(parts), 2):
            parts[i] = WIKILINK_RE.sub(repl, parts[i])
        out.append("".join(parts))
    return "\n".join(out)


def apply_renames(root: str, renames: list[tuple[str, str]]) -> int:
    stem_map: dict[str, str] = {}
    path_list: list[tuple[str, str]] = []
    for old, new in renames:
        old_pp, new_pp = PurePosixPath(old), PurePosixPath(new)
        stem_map[old_pp.stem.lower()] = new_pp.stem
        path_list.append((str(old_pp.with_suffix("")).lower(), new_pp.stem))
        git(root, "mv", old, new)
    changed = 0
    for p in tracked_notes(root):
        full = f"{root}/{p}"
        with open(full, encoding="utf-8", newline="") as f:
            text = f.read()
        new_text = rewrite_text(text, stem_map, path_list)
        if new_text != text:
            with open(full, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
            changed += 1
    return changed


def report(renames, skipped, applied: bool) -> str:
    lines = ["## Normalização de nomes de notas", ""]
    verb = "Renomeadas" if applied else "Renomeariam (simulação)"
    lines.append(f"**{verb}: {len(renames)}**")
    lines += [f"- `{o}` -> `{n}`" for o, n in renames] or ["- nenhuma"]
    lines += ["", f"**Puladas: {len(skipped)}**"]
    lines += [f"- `{p}`: {why}" for p, why in skipped] or ["- nenhuma"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--apply", action="store_true", help="renomeia de verdade")
    ap.add_argument("--check", action="store_true", help="sai com 10 se houver renomes pendentes")
    ap.add_argument("--min-age-minutes", type=float, default=60)
    ap.add_argument("--max-renames", type=int, default=50)
    args = ap.parse_args(argv)

    renames, skipped = plan(args.root, args.min_age_minutes)
    if len(renames) > args.max_renames:
        print(f"DISJUNTOR: {len(renames)} renomes > limite {args.max_renames}. Nada foi alterado.")
        print(report(renames, skipped, applied=False))
        return 2
    if args.check:
        print(report(renames, skipped, applied=False))
        return 10 if renames else 0
    if not args.apply or not renames:
        print(report(renames, skipped, applied=False))
        return 0
    files = apply_renames(args.root, renames)
    print(report(renames, skipped, applied=True))
    print(f"\nArquivos com links reescritos: {files}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

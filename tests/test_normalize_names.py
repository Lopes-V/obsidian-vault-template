"""Testes de scripts/normalize_names.py. Rodar: python3 -m unittest discover -s tests -v"""
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import normalize_names as nn  # noqa: E402

ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
}
ENV.pop("GIT_CONFIG_COUNT", None)
OLD_DATE = "2020-01-01T00:00:00"


def run(cwd, *cmd, env=None):
    r = subprocess.run(cmd, cwd=cwd, env=env or ENV, capture_output=True, text=True, encoding="utf-8")
    return r


class Repo:
    def __init__(self, files: dict[str, str], date: str | None = OLD_DATE):
        self.root = tempfile.mkdtemp(prefix="vault-test-")
        atexit.register(shutil.rmtree, self.root, ignore_errors=True)
        run(self.root, "git", "init", "-q", "-b", "main")
        for name, content in files.items():
            p = Path(self.root, name)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
        self.commit("base", date)

    def commit(self, msg, date=OLD_DATE):
        env = dict(ENV)
        if date:
            env["GIT_COMMITTER_DATE"] = date
            env["GIT_AUTHOR_DATE"] = date
        run(self.root, "git", "add", "-A", env=env)
        run(self.root, "git", "commit", "-q", "-m", msg, env=env)

    def read(self, name):
        return Path(self.root, name).read_text(encoding="utf-8")

    def exists(self, name):
        return Path(self.root, name).exists()

    def cli(self, *args):
        r = run(self.root, sys.executable, str(Path(nn.__file__)), "--root", self.root, *args)
        return r.returncode, r.stdout + r.stderr

    def status(self):
        return run(self.root, "git", "status", "--porcelain").stdout


class TestSlugify(unittest.TestCase):
    def test_casos(self):
        self.assertEqual(nn.slugify("Redes Básicas"), "redes-basicas")
        self.assertEqual(nn.slugify("VLAN  Trunking_802.1Q"), "vlan-trunking-802-1q")
        self.assertEqual(nn.slugify("Ação & Reação!"), "acao-reacao")
        self.assertEqual(nn.slugify("  --já-ok--  "), "ja-ok")
        self.assertEqual(nn.slugify("日本語"), "")

    def test_limite_de_tamanho(self):
        s = nn.slugify("palavra " * 30)
        self.assertLessEqual(len(s), nn.MAX_LEN)
        self.assertFalse(s.endswith("-"))

    def test_idempotente(self):
        for n in ["Redes Básicas", "a_b c", "ÁÉÍ"]:
            self.assertEqual(nn.slugify(nn.slugify(n)), nn.slugify(n))


class TestRewrite(unittest.TestCase):
    sm = {"redes basicas": "redes-basicas"}
    pl = [("02-estudos/redes basicas", "redes-basicas")]

    def rw(self, t):
        return nn.rewrite_text(t, self.sm, self.pl)

    def test_alias_preserva_texto(self):
        self.assertEqual(self.rw("[[Redes Basicas]]"), "[[redes-basicas|Redes Basicas]]")

    def test_alias_existente_mantido(self):
        self.assertEqual(self.rw("[[Redes Basicas|rb]]"), "[[redes-basicas|rb]]")

    def test_heading_mantido(self):
        self.assertEqual(self.rw("[[Redes Basicas#Intro]]"), "[[redes-basicas#Intro|Redes Basicas]]")

    def test_embed_sem_alias(self):
        self.assertEqual(self.rw("![[Redes Basicas]]"), "![[redes-basicas]]")

    def test_case_insensitive(self):
        self.assertEqual(self.rw("[[redes BASICAS]]"), "[[redes-basicas|redes BASICAS]]")

    def test_extensao_md(self):
        self.assertEqual(self.rw("[[Redes Basicas.md]]"), "[[redes-basicas.md|Redes Basicas]]")

    def test_caminho(self):
        self.assertEqual(
            self.rw("[[02-Estudos/Redes Basicas]]"),
            "[[02-Estudos/redes-basicas|Redes Basicas]]",
        )

    def test_nao_toca_outros_links(self):
        self.assertEqual(self.rw("[[Outra Nota]] e [[]]"), "[[Outra Nota]] e [[]]")

    def test_codigo_intocado(self):
        t = "`[[Redes Basicas]]`\n```\n[[Redes Basicas]]\n```\n[[Redes Basicas]]"
        out = self.rw(t).split("\n")
        self.assertEqual(out[0], "`[[Redes Basicas]]`")
        self.assertEqual(out[2], "[[Redes Basicas]]")
        self.assertEqual(out[4], "[[redes-basicas|Redes Basicas]]")

    def test_crlf_preservado(self):
        self.assertEqual(self.rw("a\r\n[[Redes Basicas]]\r\n"), "a\r\n[[redes-basicas|Redes Basicas]]\r\n")


class TestEndToEnd(unittest.TestCase):
    FILES = {
        "02-Estudos/Redes Básicas.md": "# Redes\n",
        "01-Projetos/x/_index.md": "[[Redes Básicas]] [[Redes Básicas|rb]] [[Redes Básicas#Intro]] `[[Redes Básicas]]`\n",
        "00-Inbox/Sem título.md": "",
        "05-Diario/2026-12-16.md": "[[Redes Básicas]]\n",
        "README.md": "[[Redes Básicas]]\n",
        "99-Templates/Meu Template.md": "x\n",
        "02-Estudos/ja-ok.md": "ok\n",
    }

    def test_dry_run_nao_altera(self):
        r = Repo(self.FILES)
        code, out = r.cli("--min-age-minutes", "0")
        self.assertEqual(code, 0)
        self.assertIn("Renomeariam (simulação): 1", out)
        self.assertEqual(r.status(), "")
        self.assertTrue(r.exists("02-Estudos/Redes Básicas.md"))

    def test_apply(self):
        r = Repo(self.FILES)
        code, out = r.cli("--apply", "--min-age-minutes", "0")
        self.assertEqual(code, 0, out)
        self.assertTrue(r.exists("02-Estudos/redes-basicas.md"))
        self.assertFalse(r.exists("02-Estudos/Redes Básicas.md"))
        self.assertEqual(
            r.read("01-Projetos/x/_index.md"),
            "[[redes-basicas|Redes Básicas]] [[redes-basicas|rb]] "
            "[[redes-basicas#Intro|Redes Básicas]] `[[Redes Básicas]]`\n",
        )
        self.assertEqual(r.read("05-Diario/2026-12-16.md"), "[[redes-basicas|Redes Básicas]]\n")
        # intocados
        self.assertTrue(r.exists("00-Inbox/Sem título.md"))
        self.assertTrue(r.exists("99-Templates/Meu Template.md"))
        self.assertTrue(r.exists("02-Estudos/ja-ok.md"))
        self.assertIn("nota sem título", out)
        # git enxerga como renome
        self.assertIn("R", run(r.root, "git", "status", "--porcelain").stdout)

    def test_idempotente(self):
        r = Repo(self.FILES)
        r.cli("--apply", "--min-age-minutes", "0")
        r.commit("apply")
        code, out = r.cli("--apply", "--min-age-minutes", "0")
        self.assertEqual(code, 0)
        self.assertIn("Renomeadas: 0", out.replace("Renomeariam (simulação)", "Renomeadas"))
        self.assertEqual(r.status(), "")

    def test_check_retorna_10_quando_pendente(self):
        r = Repo(self.FILES)
        self.assertEqual(r.cli("--check", "--min-age-minutes", "0")[0], 10)
        r.cli("--apply", "--min-age-minutes", "0")
        r.commit("apply")
        self.assertEqual(r.cli("--check", "--min-age-minutes", "0")[0], 0)

    def test_idade_minima(self):
        r = Repo(self.FILES, date=None)  # commit agora
        code, out = r.cli("--apply", "--min-age-minutes", "60")
        self.assertEqual(code, 0)
        self.assertTrue(r.exists("02-Estudos/Redes Básicas.md"))
        self.assertIn("alterada recentemente", out)

    def test_disjuntor(self):
        files = {f"Nota {i}.md": "x\n" for i in range(3)}
        r = Repo(files)
        code, out = r.cli("--apply", "--min-age-minutes", "0", "--max-renames", "2")
        self.assertEqual(code, 2)
        self.assertIn("DISJUNTOR", out)
        self.assertEqual(r.status(), "")
        self.assertTrue(r.exists("Nota 0.md"))

    def test_colisao_de_caminho(self):
        r = Repo({"A B.md": "1\n", "a-b.md": "2\n"})
        code, out = r.cli("--apply", "--min-age-minutes", "0")
        self.assertTrue(r.exists("A B.md"))
        self.assertEqual(r.read("a-b.md"), "2\n")
        self.assertIn("colisão", out)

    def test_colisao_de_stem_em_outra_pasta(self):
        r = Repo({"x/Nota Um.md": "1\n", "y/nota-um.md": "2\n"})
        r.cli("--apply", "--min-age-minutes", "0")
        self.assertTrue(r.exists("x/Nota Um.md"))

    def test_stem_ambiguo(self):
        r = Repo({"x/Nota Dois.md": "1\n", "y/Nota Dois.md": "2\n"})
        r.cli("--apply", "--min-age-minutes", "0")
        self.assertTrue(r.exists("x/Nota Dois.md") and r.exists("y/Nota Dois.md"))

    def test_colisao_entre_renomes(self):
        r = Repo({"A_B.md": "1\n", "A B.md": "2\n"})
        r.cli("--apply", "--min-age-minutes", "0")
        self.assertTrue(r.exists("A_B.md") and r.exists("A B.md"))

    def test_renome_so_de_caixa(self):
        r = Repo({"Redes.md": "x\n", "outra.md": "[[Redes]]\n"})
        r.cli("--apply", "--min-age-minutes", "0")
        names = sorted(p.name for p in Path(r.root).glob("*.md"))
        self.assertIn("redes.md", names)
        self.assertEqual(r.read("outra.md"), "[[redes|Redes]]\n")


if __name__ == "__main__":
    unittest.main()

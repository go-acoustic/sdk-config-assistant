"""
SKILL.md passes many Python scripts to bash as `python3 -c "..."`. Inside that double-quoted
shell string an unescaped `"` ends the string, and `$name` or a backtick is expanded by the
shell, so the script Python receives is not the one written (2026-12-11: a comment quoting
"Use coding assistant" in Step 14b-A gave a SyntaxError). This test undoes bash's
double-quote escaping the way bash does and compiles every such block.
"""
import pathlib
import re
import unittest

SKILL = pathlib.Path(__file__).resolve().parent.parent / "SKILL.md"
_START = re.compile(r'^(\s*>?\s*).*python3 -c "\s*$')
_END = re.compile(r'^\s*>?\s*"')


def _dequote(text):
    """Return (what bash passes to python, problems) for the body of a "..." string."""
    out, problems, i = [], [], 0
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text) and text[i + 1] in '$`"\\\n':
            out.append(text[i + 1])
            i += 2
            continue
        if c == '"':
            problems.append('unescaped " ends the shell string')
        elif c == "`":
            problems.append("backtick runs a shell command")
        elif c == "$" and i + 1 < len(text) and (text[i + 1].isalnum() or text[i + 1] in "_{("):
            problems.append("$ is expanded by the shell")
        out.append(c)
        i += 1
    return "".join(out), problems


def inline_scripts(markdown):
    """Yield (line number, python source, problems) for each python3 -c "..." block."""
    lines = markdown.split("\n")
    i = 0
    while i < len(lines):
        m = _START.search(lines[i])
        if m:
            prefix, j = m.group(1), i + 1
            while j < len(lines) and not _END.match(lines[j]):
                j += 1
            body = [ln[len(prefix):] if ln.startswith(prefix) else ln for ln in lines[i + 1:j]]
            src, problems = _dequote("\n".join(body))
            yield i + 1, src, problems
            i = j
        i += 1


class TestInlineScripts(unittest.TestCase):
    def test_blocks_found(self):
        self.assertGreater(len(list(inline_scripts(SKILL.read_text(encoding="utf-8")))), 5)

    def test_every_block_survives_bash_and_compiles(self):
        for line, src, problems in inline_scripts(SKILL.read_text(encoding="utf-8")):
            with self.subTest(line=line):
                self.assertEqual(problems, [], f"SKILL.md:{line}")
                compile(src, f"SKILL.md:{line}", "exec")

    def test_detects_the_14b_a_defect(self):
        bad = 'python3 -c "\nx = 1  # the user clicks "Use coding assistant"\n"\n'
        (_, _, problems), = inline_scripts(bad)
        self.assertTrue(problems)


if __name__ == "__main__":
    unittest.main()

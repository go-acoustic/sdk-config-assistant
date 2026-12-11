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


def _bash_body(text):
    """
    Read a "..." shell string the way bash does: the string ends at the first unescaped `"`.
    Return (what bash passes to python, problems, length consumed). The closing quote must be
    the first thing on its line; one anywhere else means a stray quote ended the string early.
    """
    out, problems, i = [], [], 0
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text) and text[i + 1] in '$`"\\\n':
            out.append(text[i + 1])
            i += 2
            continue
        if c == '"':
            line_start = text.rfind("\n", 0, i) + 1
            line_end = text.find("\n", i)
            after = text[i + 1:] if line_end == -1 else text[i + 1:line_end]
            if text[line_start:i].strip(" \t>"):
                problems.append('unescaped " ends the shell string mid-line')
            elif after and not after[0].isspace():
                problems.append('a line inside the script starts with an unescaped "')
            return "".join(out), problems, i
        if c == "`":
            problems.append("backtick runs a shell command")
        elif c == "$" and i + 1 < len(text) and (text[i + 1].isalnum() or text[i + 1] in "_{("):
            problems.append("$ is expanded by the shell")
        out.append(c)
        i += 1
    problems.append('no closing "')
    return "".join(out), problems, i


def inline_scripts(markdown):
    """Yield (line number, python source, problems) for each python3 -c "..." block."""
    lines = markdown.split("\n")
    i = 0
    while i < len(lines):
        m = _START.search(lines[i])
        if m:
            prefix = m.group(1)
            rest = "\n".join(lines[i + 1:])
            body, problems, used = _bash_body(rest)
            src = "\n".join(ln[len(prefix):] if ln.startswith(prefix) else ln for ln in body.split("\n"))
            yield i + 1, src, problems
            i += rest.count("\n", 0, used) + 1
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

    def test_body_line_starting_with_quote_is_not_the_end(self):
        # A Python line that opens with a quote still ends the shell string in bash: flag it.
        bad = 'python3 -c "\nd = {\n    "key": 1,\n}\n"\n'
        (_, _, problems), = inline_scripts(bad)
        self.assertTrue(problems)

    def test_closing_line_may_carry_shell_args(self):
        ok = 'python3 -c "\nimport sys; print(sys.argv)\n" "$PROFILE" 2>&1\n'
        (_, src, problems), = inline_scripts(ok)
        self.assertEqual(problems, [])
        compile(src, "x", "exec")


if __name__ == "__main__":
    unittest.main()

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from tzero.tzero_task_context import build_task_context, count_task_tokens


class TestTaskContext(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_traceback_selects_complete_decorated_method(self):
        filename = self.write(
            "my package/work.py",
            "class Processor:\n"
            "    @retry(wait=2)\n"
            "    async def update(self, user_id: int) -> str:\n"
            "        label = str(user_id)\n"
            "        return f'işlem {label}'\n\n"
            "def unrelated():\n"
            "    return 1\n",
        )
        query = f'File "{filename}", line 4, in update'
        result = build_task_context(self.root, query, 1500)
        selection, = result.selections
        self.assertEqual(selection.path, "my package/work.py")
        self.assertEqual((selection.start_line, selection.end_line), (2, 5))
        self.assertEqual(selection.qualified_name, "Processor.update")
        self.assertIn("    @retry(wait=2)\n    async def update", result.text)
        self.assertIn("        return f'işlem {label}'", result.text)
        self.assertNotIn("unrelated", result.text)
        self.assertEqual(result.token_count_method, "utf8_bytes")
        self.assertEqual(result.token_count, len(result.text.encode("utf-8")))
        self.assertEqual(result, build_task_context(self.root, query, 1500))

    def test_ambiguous_bare_symbol_requires_path_or_scope(self):
        self.write("one/helpers.py", "def parse(value):\n    return value.strip()\n")
        self.write("two/helpers.py", "def parse(value):\n    return value.split()\n")
        result = build_task_context(self.root, "Find parse")
        self.assertFalse(result.selections)
        self.assertIn("ambiguous_symbol", result.issues)
        contextual = build_task_context(self.root, "Find parse in one/helpers.py")
        self.assertEqual([entry.path for entry in contextual.selections], ["one/helpers.py"])
        with_punctuation = build_task_context(self.root, "Find parse in one/helpers.py.")
        self.assertEqual(with_punctuation.selections, contextual.selections)
        self.assertFalse(build_task_context(self.root, "Find parse in one/helpers.py.bak").selections)
        scoped = build_task_context(self.root, "Find two.helpers.parse")
        self.assertEqual([entry.path for entry in scoped.selections], ["two/helpers.py"])

    def test_repo_relative_paths_disambiguate_even_for_root_files(self):
        self.write("helpers.py", "def parse(value):\n    return value.strip()\n")
        self.write("other/helpers.py", "def parse(value):\n    return value.split()\n")
        result = build_task_context(self.root, "Review parse in helpers.py")
        self.assertIn("ambiguous_path", result.issues)
        self.assertFalse(result.selections)
        result = build_task_context(self.root, "Review parse in ./helpers.py")
        self.assertEqual([entry.path for entry in result.selections], ["helpers.py"])

    def test_static_import_references_distinguish_relative_modules(self):
        self.write(
            "left/entry.py",
            "from . import helper as h\n\n"
            "def ingest_record(value):\n"
            "    return h.normalize(value)\n"
        )
        self.write("left/helper.py", "def normalize(value):\n    return value.strip()\n")
        self.write("right/helper.py", "def normalize(value):\n    return value.split()\n")
        result = build_task_context(self.root, "Explain ingest_record")
        self.assertEqual(
            [(entry.path, entry.qualified_name) for entry in result.selections],
            [("left/entry.py", "ingest_record"), ("left/helper.py", "normalize")],
        )
        self.assertIn("Direct call from the matched definition", result.text)

    def test_include_direct_caller_but_skip_a_shadowed_import_and_local_rebinding(self):
        self.write("helper.py", "def normalize(value):\n    return value.strip()\n")
        self.write(
            "entry.py",
            "from helper import normalize as clean\n\n"
            "def run(value):\n"
            "    return clean(value)\n\n"
            "def shadowed(clean, value):\n"
            "    return clean(value)\n",
        )
        self.write(
            "rebound.py",
            "from helper import normalize as process\n"
            "process = str\n\n"
            "def infer(value):\n"
            "    return process(value)\n",
        )
        result = build_task_context(self.root, "Find normalize in helper.py")
        self.assertEqual([entry.qualified_name for entry in result.selections], ["normalize", "run"])
        self.assertIn("Direct caller of the matched definition", result.text)

    def test_respects_final_budget_without_splitting_blocks(self):
        self.write(
            "source.py",
            "def huge_definition():\n"
            f"    return {'a' * 500!r}\n\n"
            "def small_definition():\n"
            "    return 'İşlem'\n",
        )
        query = "Find huge_definition and small_definition"
        result = build_task_context(self.root, query, 270)
        self.assertEqual([entry.qualified_name for entry in result.selections], ["small_definition"])
        self.assertEqual(result.omitted_count, 1)
        self.assertIn("budget", result.issues)
        self.assertIn("    return 'İşlem'", result.text)
        self.assertNotIn("huge_definition", result.text)
        self.assertEqual(count_task_tokens(result.text), result.token_count)
        self.assertLessEqual(result.token_count, 270)
        tiny = build_task_context(self.root, query, 1)
        self.assertFalse(tiny.selections)
        self.assertLessEqual(tiny.token_count, 1)

    def test_applies_local_ignores_without_blanket_monorepo_exclusions(self):
        self.write(".tzeroignore", "/installers/npm/src/\n")
        self.write("packages/app/main.py", "def calculate_total():\n    return 10\n")
        self.write("installers/npm/src/main.py", "def calculate_total():\n    return 20\n")
        self.write("packages/.gitignore", "private.py\n")
        self.write("packages/app/private.py", "def calculate_total():\n    return 30\n")
        result = build_task_context(self.root, "Find calculate_total")
        self.assertEqual([entry.path for entry in result.selections], ["packages/app/main.py"])
        self.assertNotIn("return 20", result.text)
        self.assertNotIn("return 30", result.text)

    def test_gitignore_globstar_excludes_root_and_nested_files(self):
        self.write(".gitignore", "**/private_config.py\n/src/**/private.py\n")
        for path in (
            "private_config.py",
            "nested/private_config.py",
            "src/private.py",
            "src/deep/private.py",
        ):
            self.write(path, "def load_config():\n    return 'synthetic private configuration'\n")
        self.write("public.py", "def load_config():\n    return 'public configuration'\n")
        result = build_task_context(self.root, "Find load_config")
        self.assertEqual([entry.path for entry in result.selections], ["public.py"])
        self.assertNotIn("synthetic private configuration", result.text)

    def test_does_not_follow_file_symlinks(self):
        private = self.write(".hidden/file.py", "def private_source():\n    return 'hidden'\n")
        try:
            (self.root / "alias.py").symlink_to(private)
        except OSError:
            self.skipTest("File symlinks are unavailable on this host.")
        result = build_task_context(self.root, "Find private_source")
        self.assertFalse(result.selections)
        self.assertNotIn("hidden", result.text)

    def test_secret_rejection_emits_no_partial_code_or_query(self):
        fake_secret = "AKIA" + "1" * 16
        self.write("source.py", f"def credential_check():\n    return '{fake_secret}'\n")
        result = build_task_context(self.root, f"inspect credential_check with {fake_secret}")
        self.assertFalse(result.selections)
        self.assertIn("sensitive_source", result.issues)
        self.assertEqual(result.omitted_count, 1)
        self.assertNotIn(fake_secret, result.text)
        self.assertNotIn("credential_check", result.text)

    def test_reports_invalid_files_and_input_without_inventing_context(self):
        self.write("source.py", "def broken(\n")
        result = build_task_context(self.root, "source.py:1")
        self.assertFalse(result.selections)
        self.assertIn("unreadable_source", result.issues)
        self.assertIn("unresolved_location", result.issues)
        with self.assertRaises(ValueError):
            build_task_context(self.root, " ", 100)
        with self.assertRaises(ValueError):
            build_task_context(self.root, "source.py", True)
        with self.assertRaises(ValueError):
            build_task_context(self.root / "source.py", "source.py")

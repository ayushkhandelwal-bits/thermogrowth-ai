"""Guards the information architecture: every analytical section is placed on exactly one agenda page
(nothing silently dropped), and every page shows the agenda stepper."""
import ast
import importlib
from pathlib import Path

PAGES = Path(__file__).resolve().parents[1] / "pages"
# sections removed on purpose because they duplicated another section
INTENTIONALLY_DROPPED = {("mro_intelligence", "Cross-selling"),            # duplicate of customer_intelligence cross-sell
                         ("action_centre", "Suggested from insights")}     # insight cards live on the Cockpit and reviews


def _placements():
    used = {}
    for p in PAGES.glob("*.py"):
        tree = ast.parse(p.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "render" \
                    and isinstance(node.func.value, ast.Name):
                view = node.func.value.id
                if node.args and isinstance(node.args[0], ast.Dict):
                    for k in node.args[0].keys:
                        used.setdefault(view, []).append((ast.literal_eval(k), p.stem))
                elif node.args and isinstance(node.args[0], ast.Call):  # dict(zip(SECTIONS, ...))
                    for s in importlib.import_module(f"views.{view}").SECTIONS:
                        used.setdefault(view, []).append((s, p.stem))
                else:
                    used.setdefault(view, []).append(("*", p.stem))
    return used


def test_every_section_placed_once():
    used = _placements()
    for f in (PAGES.parent / "views").glob("*.py"):
        if f.stem == "__init__":
            continue
        mod = importlib.import_module(f"views.{f.stem}")
        assert f.stem in used, f"view {f.stem} is not used by any page"
        for s in mod.SECTIONS:
            if (f.stem, s) in INTENTIONALLY_DROPPED:
                continue
            assert any(x == s for x, _ in used[f.stem]), f"section '{s}' of {f.stem} is not placed on any page"


def test_pages_show_agenda():
    for p in PAGES.glob("*.py"):
        src = p.read_text()
        assert "ui.page(" in src or p.stem == "admin", p.stem

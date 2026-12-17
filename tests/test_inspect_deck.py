"""Synthetic ZIP/XML fixtures; no personal files or Office installation required."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'inspect_deck.py'
SPEC = importlib.util.spec_from_file_location('inspect_deck', SCRIPT)
inspector = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inspector)


def shape(name, width, text=''):
    return f'''<p:sp><p:nvSpPr><p:cNvPr id="2" name="{name}"/></p:nvSpPr>
<p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{width}" cy="4"/></a:xfrm></p:spPr>
<p:txBody><a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>'''


def slide(page, total, width, dirty=False):
    extra = timing = ''
    if dirty:
        extra = '<p:pic><p:blipFill><a:blip r:embed="missing"/></p:blipFill></p:pic>'
        extra += shape('!!same', 10) + shape('!!same', 10)
        timing = '<p:timing><p:tnLst><p:par><p:cTn nodeType="mainSeq"/><p:animEffect/></p:par></p:tnLst></p:timing>'
    return f'''<p:sld xmlns:p="{inspector.NS['p']}" xmlns:a="{inspector.NS['a']}" xmlns:r="{inspector.NS['r']}">
<p:cSld><p:spTree>{shape('footer', 10, f'{page}/{total}')}
{shape('progress-track', 100)}{shape('progress-fill', width)}{extra}</p:spTree></p:cSld>
<p:transition><p:fade/></p:transition>{timing}</p:sld>'''


def fixture(path, dirty=False):
    with ZipFile(path, 'w') as z:
        z.writestr('ppt/presentation.xml', f'''<p:presentation xmlns:p="{inspector.NS['p']}" xmlns:r="{inspector.NS['r']}">
<p:sldIdLst><p:sldId id="256" r:id="first"/><p:sldId id="257" r:id="second"/></p:sldIdLst></p:presentation>''')
        z.writestr('ppt/_rels/presentation.xml.rels', f'''<Relationships xmlns="{inspector.REL_NS}">
<Relationship Id="first" Target="slides/slide9.xml"/>
<Relationship Id="second" Target="slides/slide1.xml"/></Relationships>''')
        z.writestr('ppt/slides/slide9.xml', slide(1, 3 if dirty else 2, 10 if dirty else 50, dirty))
        z.writestr('ppt/slides/slide1.xml', slide(2, 2, 100))


class DeckInspectorTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.clean = Path(self.directory.name) / 'clean.pptx'
        self.dirty = Path(self.directory.name) / 'dirty.pptx'
        fixture(self.clean)
        fixture(self.dirty, True)

    def test_presentation_relationship_order(self):
        result = inspector.audit(self.clean, 2)
        self.assertTrue(result['slides'][0]['part'].endswith('slide9.xml'))
        self.assertTrue(result['slides'][1]['part'].endswith('slide1.xml'))

    def test_clean_numbering_and_progress(self):
        result = inspector.audit(self.clean, 2)
        self.assertEqual(result['findings'], [])
        self.assertEqual(result['slides'][0]['progress']['fraction'], .5)
        self.assertEqual(result['slides'][1]['progress']['fraction'], 1)

    def test_actionable_findings(self):
        result = inspector.audit(self.dirty, 3)
        codes = {f['code'] for f in result['findings']}
        self.assertTrue({'slide_count_mismatch', 'page_number_candidate_mismatch',
                         'missing_image_relationship', 'duplicate_morph_name',
                         'object_timeline_requires_review',
                         'progress_fraction_mismatch'} <= codes)

    def test_read_only(self):
        before = self.clean.read_bytes()
        inspector.audit(self.clean)
        self.assertEqual(before, self.clean.read_bytes())

    def test_fail_on_findings(self):
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.dirty),
                                 '--fail-on-findings'], capture_output=True)
        self.assertEqual(result.returncode, 1)

    def test_report_cannot_overwrite_input(self):
        before = self.clean.read_bytes()
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.clean),
                                 '--report', str(self.clean)], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(before, self.clean.read_bytes())


if __name__ == '__main__':
    unittest.main()

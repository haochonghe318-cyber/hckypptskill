"""Read-only structural audit of a PPTX, using presentation relationship order.

Python standard library only. This does not render slides or validate science.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

NS = {
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
}
REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'


def local(tag):
    return tag.rsplit('}', 1)[-1]


def target_path(owner, target):
    if target.startswith('/'):
        return posixpath.normpath(target.lstrip('/'))
    return posixpath.normpath(posixpath.join(posixpath.dirname(owner), target))


def relationships(zf, owner):
    name = posixpath.join(posixpath.dirname(owner), '_rels',
                         posixpath.basename(owner) + '.rels')
    if name not in zf.namelist():
        return {}
    root = ET.fromstring(zf.read(name))
    return {e.get('Id'): dict(e.attrib) for e in root.findall(f'{{{REL_NS}}}Relationship')}


def audit(path, expected=None):
    findings = []
    slides = []

    def note(code, page=None, **detail):
        findings.append({'code': code, 'page': page, **detail})

    with ZipFile(path) as zf:
        presentation = 'ppt/presentation.xml'
        root = ET.fromstring(zf.read(presentation))
        rels = relationships(zf, presentation)
        ids = root.findall('p:sldIdLst/p:sldId', NS)
        total = len(ids)
        if expected is not None and total != expected:
            note('slide_count_mismatch', actual=total, expected=expected)
        for page, sid in enumerate(ids, 1):
            rid = sid.get(f'{{{NS["r"]}}}id')
            rel = rels.get(rid)
            if not rel or rel.get('TargetMode') == 'External':
                raise ValueError(f'Invalid slide relationship: {rid}')
            part = target_path(presentation, rel['Target'])
            sroot = ET.fromstring(zf.read(part))
            srels = relationships(zf, part)
            paragraphs = [
                ''.join(t.text or '' for t in para.findall('.//a:t', NS))
                for para in sroot.findall('.//a:p', NS)
            ]
            paragraphs = [t for t in paragraphs if t.strip()]
            footer_candidates = []
            for txt in paragraphs:
                match = re.fullmatch(r'\s*(\d{1,3})\s*[/／]\s*(\d{1,3})\s*', txt)
                if match:
                    current, denominator = map(int, match.groups())
                    footer_candidates.append({'text': txt, 'current': current,
                                              'total': denominator})
                    if current != page or denominator != total:
                        note('page_number_candidate_mismatch', page, text=txt,
                             expected=f'{page}/{total}')

            images = []
            for blip in sroot.findall('.//a:blip', NS):
                for attr in ('embed', 'link'):
                    image_rid = blip.get(f'{{{NS["r"]}}}{attr}')
                    if not image_rid:
                        continue
                    image_rel = srels.get(image_rid)
                    item = {'relationship_id': image_rid}
                    if not image_rel:
                        item['missing'] = True
                        note('missing_image_relationship', page, relationship_id=image_rid)
                    elif image_rel.get('TargetMode') == 'External':
                        item.update(external=True, target=image_rel.get('Target'))
                        note('external_image_reference', page, target=image_rel.get('Target'))
                    else:
                        image_part = target_path(part, image_rel['Target'])
                        item['part'] = image_part
                        if image_part not in zf.namelist():
                            item['missing'] = True
                            note('missing_image_part', page, part=image_part)
                        else:
                            item['sha256'] = hashlib.sha256(zf.read(image_part)).hexdigest()
                    images.append(item)

            names = [n.get('name', '') for n in sroot.findall('.//p:cNvPr', NS)]
            for name, count in Counter(n for n in names if n.startswith('!!')).items():
                if count > 1:
                    note('duplicate_morph_name', page, name=name, count=count)
            transition = sroot.find('p:transition', NS)
            transition_info = None
            if transition is not None:
                effects = [local(e.tag) for e in transition.iter()
                           if local(e.tag) in {'morph', 'fade', 'push', 'wipe',
                                              'cut', 'split', 'zoom', 'cover',
                                              'uncover', 'dissolve', 'random'}]
                transition_info = {
                    'effects': effects,
                    'attributes': {local(k): v for k, v in transition.attrib.items()},
                }
            timing = sroot.find('p:timing', NS)
            behaviors = Counter()
            triggers = Counter()
            if timing is not None:
                for element in timing.iter():
                    tag = local(element.tag)
                    if tag in {'anim', 'animClr', 'animEffect', 'animMotion',
                               'animRot', 'animScale', 'set', 'cmd'}:
                        behaviors[tag] += 1
                    if tag == 'cTn' and element.get('nodeType'):
                        triggers[element.get('nodeType')] += 1
                if behaviors:
                    note('object_timeline_requires_review', page,
                         behaviors=dict(behaviors), node_types=dict(triggers))

            progress = {'scope': 'named top-level native shapes only',
                        'expected_fraction': page / total if total else 0}
            widths = {}
            for shape in sroot.findall('p:cSld/p:spTree/p:sp', NS):
                nv = shape.find('p:nvSpPr/p:cNvPr', NS)
                extent = shape.find('p:spPr/a:xfrm/a:ext', NS)
                if nv is not None and extent is not None:
                    name = nv.get('name', '').removeprefix('!!')
                    if name in {'progress-track', 'progress-fill'}:
                        if name in widths:
                            note('duplicate_progress_name', page, name=name)
                        widths[name] = int(extent.get('cx', '0'))
            progress['widths_emu'] = widths
            if widths.get('progress-track', 0) > 0 and 'progress-fill' in widths:
                fraction = widths['progress-fill'] / widths['progress-track']
                progress['fraction'] = fraction
                if abs(fraction - page / total) > 0.005:
                    note('progress_fraction_mismatch', page, fraction=fraction,
                         expected=page / total)
            elif widths:
                note('incomplete_named_progress_pair', page, widths=widths)
            slides.append({
                'page': page, 'part': part, 'text': paragraphs,
                'page_number_candidates': footer_candidates,
                'image_count': len(images), 'images': images,
                'transition': transition_info,
                'timing_present': timing is not None,
                'timeline_behaviors': dict(behaviors),
                'timeline_node_types': dict(triggers),
                'morph_names': [n for n in names if n.startswith('!!')],
                'progress': progress,
            })
    return {'file': str(Path(path).resolve()), 'actual_slides': total,
            'expected_slides': expected, 'findings': findings, 'slides': slides,
            'limits': ['No rendering or playback validation',
                       'No scientific or table-of-contents semantic verification',
                       'Progress check assumes i/N and explicitly named top-level shapes',
                       'Numeric fractions are footer candidates, not guaranteed page numbers']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pptx', type=Path)
    parser.add_argument('--expected-slides', type=int)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--fail-on-findings', action='store_true')
    args = parser.parse_args()
    try:
        result = audit(args.pptx, args.expected_slides)
        if args.report:
            if args.report.resolve() == args.pptx.resolve():
                raise ValueError('Report path cannot overwrite input PPTX')
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                   encoding='utf-8')
        print(json.dumps({'actual_slides': result['actual_slides'],
                          'findings': len(result['findings']),
                          'finding_codes': dict(Counter(f['code'] for f in result['findings'])),
                          'report': str(args.report) if args.report else None},
                         ensure_ascii=True))
        return 1 if args.fail_on_findings and result['findings'] else 0
    except Exception as exc:
        print(f'Audit failed: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Check the real online search action against Android's 48 dp touch target."""
import re
import xml.etree.ElementTree as ET


def density_dpi(raw):
    override = re.findall(r'^Override density:\s*(\d+)\s*$', raw, re.M)
    physical = re.findall(r'^Physical density:\s*(\d+)\s*$', raw, re.M)
    values = override or physical
    assert len(values) == 1 and int(values[0]) > 0, 'Unknown emulator density'
    return int(values[0])


def check_search_target(raw, density):
    nodes = [n for n in ET.fromstring(raw).iter('node')
             if n.get('package') == 'app.remix.player' and n.get('text') == 'Найти'
             and n.get('clickable') == 'true' and n.get('enabled') == 'true']
    assert len(nodes) == 1, f'Expected one enabled online search button, got {len(nodes)}'
    match = re.fullmatch(r'\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]', nodes[0].get('bounds', ''))
    assert match, 'Missing button bounds'
    x, y, X, Y = map(int, match.groups())
    w, h = (X-x)*160/density, (Y-y)*160/density
    assert w >= 48 and h >= 48, f'Online search target {w:.1f}×{h:.1f} dp is below 48×48 dp'
    return w, h


if __name__ == '__main__':
    import sys
    from pathlib import Path
    w, h = check_search_target(Path(sys.argv[1]).read_bytes(), density_dpi(Path(sys.argv[2]).read_text()))
    print(f'PASS: online search touch target {w:.1f}×{h:.1f} dp')

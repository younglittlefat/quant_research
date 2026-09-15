"""Read positions from horizontal EIA PDF text, including Tc and CID fonts.

This deliberately limited reader rejects unsupported text transformations/fonts.
It uses pypdf's raw content and font metrics; pdfplumber is the other decoder.
"""
from copy import deepcopy

from pypdf._font import Font
from pypdf._text_extraction import mult
from pypdf.generic import ContentStream


def positioned_glyphs(pdf, page):
    def load_fonts(resources):
        found = {str(name): Font.from_font_resource(obj.get_object()) for name, obj in resources.get('/Font', {}).items()}
        for name, font in found.items():
            assert font.interpretable and font.sub_type in ['Type1', 'TrueType', 'Type0']
            if font.sub_type == 'Type0':
                raw = resources['/Font'][name].get_object()
                assert raw['/Encoding'] == '/Identity-H' and font.encoding == 'utf-16-be'
        return found

    fonts = load_fonts(page['/Resources'])
    cm = [1., 0., 0., 1., 0., 0.]; tm = cm.copy(); line = cm.copy(); stack = []
    state = {'font': None, 'size': 1., 'tc': 0., 'tw': 0., 'scale': 1., 'rise': 0., 'leading': 0.}
    result = []; spacing = []; active = False

    def advance(distance):
        tm[4] += distance*tm[0]; tm[5] += distance*tm[1]

    def move_line(x, y):
        nonlocal tm
        line[4] += x*line[0]+y*line[2]; line[5] += x*line[1]+y*line[3]
        tm = line.copy()

    def show(raw):
        assert active and state['font'] in fonts
        assert abs(tm[1]) < 1e-9 and abs(tm[2]) < 1e-9 and tm[0] > 0 and tm[3] > 0
        assert cm == [1., 0., 0., 1., 0., 0.], 'Unreviewed transformed text'
        font = fonts[state['font']]
        assert isinstance(raw, bytes), 'Raw content must preserve byte codes'
        if isinstance(font.encoding, str): decoded = raw.decode(font.encoding)
        else: decoded = ''.join(font.encoding.get(value, chr(value)) for value in raw)
        cid = font.sub_type == 'Type0'
        assert len(raw) == (2 if cid else 1)*len(decoded), 'Unsupported character code length'
        if abs(state['tc']) > 0 and raw.strip():
            spacing.append({'raw_hex': raw.hex(), 'decoded': decoded, 'x': tm[4], 'y': tm[5],
                'tc': state['tc'], 'font_size': state['size'], 'horizontal_scale': state['scale'], 'matrix_scale': tm[0]})
        for index, original in enumerate(decoded):
            char = font.character_map.get(original, original)
            assert isinstance(char, str) and char
            # A ToUnicode mapping can contain multiple Unicode characters for
            # one CID glyph. Preserve that mapping and advance only once.
            width = font.character_widths.get(char, font.character_widths.get('default'))
            assert width is not None
            if char in '0123456789,-.': assert char in font.character_widths
            glyph_width = float(width)/1000*state['size']*state['scale']
            x = tm[4]; y = tm[5]+state['rise']*tm[3]
            result.append({'text': char, 'x0': x, 'x1': x+glyph_width*tm[0],
                'baseline_top': float(page.mediabox.height)-y, 'font': state['font'], 'tc': state['tc']})
            # PDF 32000-1 9.3.3: Tw applies only to single-byte code32,
            # never to byte32 or a mapped space inside a two-byte CID.
            word_spacing = state['tw'] if not cid and raw[index] == 32 else 0
            distance = (float(width)/1000*state['size']+state['tc']+word_spacing)*state['scale']
            advance(distance)

    def run(content, resources, depth=0):
        nonlocal fonts, cm, tm, line, state, active, stack
        assert depth <= 4, 'Unreviewed Form recursion'
        for args, op in content.operations:
            if op == b'q': stack.append((deepcopy(state), cm.copy()))
            elif op == b'Q':
                assert stack; state, cm = stack.pop()
            elif op == b'cm': cm = mult([float(v) for v in args], cm)
            elif op == b'BT':
                assert not active; active = True; tm = [1., 0., 0., 1., 0., 0.]; line = tm.copy()
            elif op == b'ET':
                assert active; active = False
            elif op == b'Tf': state['font'], state['size'] = str(args[0]), float(args[1])
            elif op in [b'Tc', b'Tw', b'Ts', b'TL']:
                state[{b'Tc': 'tc', b'Tw': 'tw', b'Ts': 'rise', b'TL': 'leading'}[op]] = float(args[0])
            elif op == b'Tz': state['scale'] = float(args[0])/100
            elif op == b'Tm': tm = [float(v) for v in args]; line = tm.copy()
            elif op in [b'Td', b'TD']:
                if op == b'TD': state['leading'] = -float(args[1])
                move_line(float(args[0]), float(args[1]))
            elif op == b'T*': move_line(0, -state['leading'])
            elif op == b'Tj': show(args[0])
            elif op == b'TJ':
                for item in args[0]:
                    if isinstance(item, bytes): show(item)
                    else: advance(-float(item)/1000*state['size']*state['scale'])
            elif op == b"'": move_line(0, -state['leading']); show(args[0])
            elif op == b'"':
                state['tw'], state['tc'] = float(args[0]), float(args[1]); move_line(0, -state['leading']); show(args[2])
            elif op == b'Do':
                assert not active
                form = resources['/XObject'][args[0]].get_object(); assert form['/Subtype'] == '/Form'
                saved = (fonts, cm, tm, line, state, active, stack)
                subresources = form.get('/Resources', resources)
                fonts = load_fonts(subresources); cm = mult(list(form.get('/Matrix', [1., 0., 0., 1., 0., 0.])), cm)
                tm, line, state, stack = tm.copy(), line.copy(), deepcopy(state), []
                run(ContentStream(form, pdf, 'bytes'), subresources, depth+1)
                assert not active and not stack
                fonts, cm, tm, line, state, active, stack = saved
            elif op.startswith(b'T') and op != b'Tr': raise AssertionError(f'Unknown text operator {op!r}')

    run(ContentStream(page['/Contents'].get_object(), pdf, 'bytes'), page['/Resources'])
    assert not active and not stack
    return result, spacing

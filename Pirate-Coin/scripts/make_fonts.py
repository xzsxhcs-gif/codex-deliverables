"""Rebuild two offline UI subsets from a local OFL Noto CJK collection."""
import argparse
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--directory', default='/usr/share/fonts/opentype/noto')
args = parser.parse_args()
files = [root / 'index.html', *list((root / 'src').rglob('*.ts'))]
chars = ''.join(chr(i) for i in range(32,127)) + ''.join(p.read_text() for p in files)
out = root / 'public/assets/fonts'
out.mkdir(parents=True, exist_ok=True)
for source, target, family in [('NotoSerifCJK-Bold.ttc','tide-serif','Tide Display'),('NotoSansCJK-Regular.ttc','tide-sans','Tide Interface')]:
    font = TTFont(Path(args.directory) / source, fontNumber=2)
    opts = subset.Options()
    opts.flavor = 'woff2'
    opts.layout_features = ['kern']
    sub = subset.Subsetter(options=opts)
    sub.populate(text=chars)
    sub.subset(font)
    for name in font['name'].names:
        if name.nameID in (1,3,4,6,16):
            name.string = (family.replace(' ','') if name.nameID in (3,6) else family).encode(name.getEncoding())
    font.flavor = 'woff2'
    font.save(out / (target+'.woff2'))


"""四つの色を検査する。
python shiraberu.py ECE8E1 6E6F44 DB8A8D 313131   （地 主 添え 文字）"""
import sys

from wairo import VISIONS, contrast, de2000, see

if len(sys.argv) != 5:
    sys.exit(__doc__)
ji, shu, soe, moji = (c.upper() if c.startswith("#") else "#" + c.upper() for c in sys.argv[1:])
for name, a, b, f, line in (("主と地", shu, ji, de2000, 15), ("添えと地", soe, ji, de2000, 15), ("添えと主", soe, shu, de2000, 15), ("文字と地", moji, ji, contrast, 4.5)):
    v = {k: f(see(a, k), see(b, k)) for k in VISIONS}
    low = min(v, key=v.get)
    print(f"{name}\t{'合格' if v[low] >= line else '落第'}\t{low}で {v[low]:.1f}（線は {line}）\t" + " ".join(f"{k}{x:.1f}" for k, x in v.items()))

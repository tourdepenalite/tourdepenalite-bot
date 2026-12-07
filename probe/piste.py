import pathlib, requests, io
from PIL import Image
out = pathlib.Path("probe_out"); out.mkdir(exist_ok=True)
base = "https://kdlsbxrhdxxwuethmvpx.supabase.co/storage/v1/object/public/tdp-posts/bilan/BT2627SWRLCP02/20261207070157_s_0{}.jpg"
for i in range(1, 6):
    r = requests.get(base.format(i), timeout=60)
    b = r.content; (out / f"s{i}.jpg").write_bytes(b)
    try:
        im = Image.open(io.BytesIO(b)); im.load(); st = f"ok {im.size}"
    except Exception as e:
        st = f"ERR {e}"
    print(i, r.status_code, len(b), b[-2:].hex(), st)

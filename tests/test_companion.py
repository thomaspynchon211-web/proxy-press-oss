import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from PIL import Image
from pypdf import PdfWriter
from proxy_press_oss.bleed import with_synthetic_bleed
from proxy_press_oss.sheet_studio import source_dpi, build_manifest, read_manifest, validate_sheet_number

class CompanionTests(unittest.TestCase):
    def test_bleed_preserves_pixels(self):
        img = Image.new("RGB", (630, 880), (19, 80, 120))
        img.putpixel((2, 7), (240, 100, 1))
        src = io.BytesIO(); img.save(src, "PNG")
        result = Image.open(io.BytesIO(with_synthetic_bleed(src.getvalue())))
        self.assertEqual(result.size, (690, 940))
        self.assertEqual(result.crop((30,30,660,910)).tobytes(), img.tobytes())
    def test_effective_dpi(self):
        self.assertEqual(source_dpi(630, 880, False), 254)
        self.assertEqual(source_dpi(690, 940, True), 254)
    def test_cli_engine_contract(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); engine = root / "engine"; engine.mkdir()
            (engine / "create_pdf.py").write_text(
                "import sys, pathlib\nfrom PIL import Image\nfrom pypdf import PdfWriter\n"
                "a=sys.argv; get=lambda k:a[a.index(k)+1]\n"
                "assert get('--paper_size')=='a4' and get('--registration')=='3' and get('--crop')=='3mm'\n"
                "fronts=sorted(pathlib.Path(get('--front_dir_path')).glob('*.png'))\n"
                "assert len(fronts)==9 and Image.open(fronts[0]).size==(690,940)\n"
                "w=PdfWriter(); w.add_blank_page(width=842,height=595); w.add_blank_page(width=842,height=595)\n"
                "w.add_metadata({'/Title':'x'*1200}); w.write(get('--output_path'))\n"
            )
            img = root / "original.png"; Image.new("RGB",(630,880)).save(img)
            output = root / "cards.pdf"
            args = [sys.executable,"-m","proxy_press_oss","--engine",str(engine),"--output",str(output)]+[str(img)]*9
            subprocess.run(args,check=True,capture_output=True)
            self.assertEqual(read_manifest(output,root)["total_cards"],9)
            self.assertNotEqual(subprocess.run(args,capture_output=True).returncode,0)
    def test_manifest_validates_sheet_and_stamp(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); f = root / "cards.pdf"
            pdf = PdfWriter()
            for _ in range(2): pdf.add_blank_page(width=842, height=595)
            pdf.add_metadata({"/Title": "Synthetic fixture " + "x"*1000})
            pdf.write(f)
            b = io.BytesIO(); Image.new("RGB", (630,880)).save(b, "PNG")
            row = dict(provider="local",identifier="1",side="front",name="Synthetic",quantity=9,has_bleed=False)
            m = build_manifest(f,[row],{("local","1","front"):(b.getvalue(),".png")},root)
            self.assertEqual((m["total_sheets"],m["cards"][8]["sheet"],m["cards"][8]["slot"]),(2,2,1))
            self.assertTrue(m["page_count_verified"])
            self.assertEqual(read_manifest(f,root)["total_cards"],9)
            with f.open("ab") as out: out.write(b"x")
            with self.assertRaises(ValueError): read_manifest(f,root)
            with self.assertRaises(ValueError): validate_sheet_number(3,2)

if __name__ == "__main__":
    unittest.main()

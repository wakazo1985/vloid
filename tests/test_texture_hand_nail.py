import tempfile,unittest
from pathlib import Path
from PIL import Image
from hand_nail import nail_overlay
from texture_fit import digest

class HandNailTests(unittest.TestCase):
    def test_mask_coverage_and_overlap(self):
        with tempfile.TemporaryDirectory() as d:
            lab=Path(d);(lab/"reviews").mkdir()
            masks=[]
            for i in range(10):
                p=lab/"reviews"/f"{i}.png"
                im=Image.new("RGBA",(16,16));im.putpixel((i,4),(255,255,255,255));im.save(p)
                masks.append({"nail_id":str(i),"path":str(p),"sha256":digest(p)})
            mapping={"texture":{"width":16,"height":16},"masks":masks}
            art=nail_overlay(mapping,[{"id":"2","color":[1,0,0,1]}],lab)
            self.assertEqual(art.getpixel((2,4)),(255,0,0,255))
            self.assertEqual(art.getpixel((3,4)),(0,0,0,0))
            masks[3]={**masks[2],"nail_id":"3"}
            with self.assertRaisesRegex(ValueError,"Shared nail pixels"):
                nail_overlay(mapping,[{"id":"2","color":[1,0,0,1]},{"id":"3","color":[0,1,0,1]}],lab)
    def test_reject_modified_mask(self):
        with tempfile.TemporaryDirectory() as d:
            lab=Path(d);(lab/"reviews").mkdir();p=lab/"reviews/a.png"
            Image.new("RGBA",(4,4)).save(p)
            mapping={"texture":{"width":4,"height":4},"masks":[{"nail_id":str(i),"path":str(p),"sha256":"bad"} for i in range(10)]}
            with self.assertRaises(RuntimeError):nail_overlay(mapping,[{"id":"0","color":[1,0,0,1]}],lab)
if __name__=="__main__":unittest.main()

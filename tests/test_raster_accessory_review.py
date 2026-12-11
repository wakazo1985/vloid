import tempfile,unittest
from pathlib import Path
from PIL import Image,ImageDraw
from raster_review import check_stack,validate
from accessory_review import crop_score,validate_edit
from review_regions import appearance_scores

class RasterAccessoryTests(unittest.TestCase):
    def test_pattern_metric(self):
        a=[.2,.8]*128;b=list(reversed(a))
        self.assertAlmostEqual(appearance_scores({"clothes":{"pattern":a}},{"clothes":{"pattern":a}})["clothes_pattern"],0)
        self.assertGreater(appearance_scores({"clothes":{"pattern":a}},{"clothes":{"pattern":b}})["clothes_pattern"],.5)
    def test_raster_stack_guards(self):
        row={"layer_id":"l","state_sha256":"old","Name":"VLOID mapped artwork","Visibility":True,"Opacity":.8}
        a={"layers":[row],"images":[{"image_id":"i","layer_ids":["l"]}]}
        b={"layers":[{**row,"Opacity":.7,"state_sha256":"new"}],"images":a["images"]}
        check_stack(a,b,"l",.7)
        with self.assertRaises(RuntimeError):check_stack(a,b,"l")
        with self.assertRaises(RuntimeError):check_stack(a,{**b,"images":[{"image_id":"x","layer_ids":["l"]}]},"l",.7)
        with self.assertRaises(RuntimeError):check_stack(a,{**b,"layers":[{**b["layers"][0],"Visibility":False}]},"l",.7)
    def test_raster_plan_bounds(self):
        p={"region_id":"r","layer_id":"l","rgb":[.1,.2,.3],"opacity":.8,"note":""}
        self.assertTrue(validate(p,{"r":{}},"clothes_color"))
        with self.assertRaises(ValueError):validate({**p,"rgb":[1,2,0]},{"r":{}},"clothes_color")
    def test_accessory_crop_real_ssim(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"a.png";b=Path(d)/"b.png"
            im=Image.new("RGB",(128,128),"white")
            ImageDraw.Draw(im).rectangle((35,35,48,55),fill="black");im.save(a)
            im.save(b);box=[.2,.2,.5,.5]
            self.assertAlmostEqual(crop_score(a,b,box,box),0,places=7)
            ImageDraw.Draw(im).rectangle((50,40,60,55),fill="black");im.save(b)
            self.assertGreater(crop_score(a,b,box,box),.01)
            with self.assertRaises(ValueError):crop_score(a,b,[0,0,1,1],box)
    def test_accessory_smaller_transform_bound(self):
        ident="accessories/a/PartOriginLocalPosition"
        rows={ident:{"type":"vector3","units":"meters","value":[0,0,0]}}
        self.assertEqual(len(validate_edit({"changes":[{"id":ident,"value":[.005,0,0]}],"note":""},rows)),1)
        with self.assertRaises(ValueError):validate_edit({"changes":[{"id":ident,"value":[.02,0,0]}],"note":""},rows)
if __name__=="__main__":unittest.main()

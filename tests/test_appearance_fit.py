import tempfile,unittest
from pathlib import Path
from PIL import Image,ImageDraw
from review_regions import region_features,appearance_scores,pose_compatible,usable_scores
from appearance_fit import validate
from test_review_fit import pose

class AppearanceTests(unittest.TestCase):
    def test_real_mask_color_and_shape(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);im=root/"reference.png";mask=root/"hair.png"
            Image.new("RGB",(64,64),(220,20,30)).save(im)
            layer=Image.new("RGBA",(64,64));ImageDraw.Draw(layer).rectangle((10,10,39,49),fill=(220,20,30,255));layer.save(mask)
            data={"regions":[{"name":"hair","file":"hair.png","mean_confidence":.95}]}
            first=region_features(im,root,data)
            self.assertAlmostEqual(first["hair"]["aspect"],.75)
            self.assertEqual(first["hair"]["fill"],1)
            self.assertEqual(appearance_scores(first,first)["hair_color"],0)
            Image.new("RGB",(64,64),(20,20,220)).save(im)
            second=region_features(im,root,data)
            self.assertGreater(appearance_scores(first,second)["hair_color"],.1)
            self.assertEqual(appearance_scores(first,second)["hair_shape"],0)
    def test_reject_cropped_or_low_confidence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);im=root/"ref.png";mask=root/"hair.png"
            Image.new("RGB",(32,32),"red").save(im)
            Image.new("RGBA",(32,32),(255,0,0,255)).save(mask)
            self.assertEqual(region_features(im,root,{"regions":[{"name":"hair","file":"hair.png","mean_confidence":.95}]}),{})
    def test_pose_gate(self):
        a=pose();b=pose(.8,.1)
        self.assertTrue(pose_compatible(a,b))
        b["pose"][15]["x"]=.9
        self.assertFalse(pose_compatible(a,b))
        self.assertTrue(all(v is None for v in usable_scores(a,b).values()))
    def test_guide_scale_bounds(self):
        rows={"g":{"domain":"hair","row":{"value":[1.,2.,3.]}}}
        self.assertEqual(validate({"id":"g","value":[1.05,2.,3.],"note":""},rows)[1]["value"],[1.05,2.,3.])
        with self.assertRaises(ValueError):validate({"id":"g","value":[1.2,2.,3.],"note":""},rows)
    def test_color_and_alpha_bounds(self):
        rows={"c":{"domain":"colors","row":{"value":[.4,.4,.4,1.]}}}
        self.assertIsNotNone(validate({"id":"c","value":[.45,.4,.4,1.],"note":""},rows))
        for v in ([.6,.4,.4,1.],[.4,.4,.4,.5]):
            with self.assertRaises(ValueError):validate({"id":"c","value":v,"note":""},rows)
if __name__=="__main__":unittest.main()

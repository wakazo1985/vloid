import unittest
from PIL import Image,ImageDraw
from uv_island import islands,warp_islands

class UVIslandTests(unittest.TestCase):
    def setup_case(self):
        mask=Image.new("L",(40,40));d=ImageDraw.Draw(mask);d.rectangle((2,2,17,17),fill=255);d.rectangle((22,22,37,37),fill=255)
        source=Image.new("RGBA",(40,40),(220,40,50,255))
        p={"maps":[{"island":1,"source_points":[[0,0],[1,0],[1,1],[0,1]],"uv_points":[[3/39,3/39],[16/39,3/39],[16/39,16/39],[3/39,16/39]]}],"note":""}
        return source,mask,p
    def test_two_islands(self):
        _,mask,_=self.setup_case()
        self.assertEqual(len(islands(mask)[1]),2)
    def test_real_warp_only_selected_region(self):
        source,mask,p=self.setup_case()
        result,stats=warp_islands(source,mask,p)
        self.assertEqual(result.getpixel((10,10)),(220,40,50,255))
        self.assertEqual(result.getpixel((30,30)),(0,0,0,0))
        self.assertEqual(result.getpixel((20,20)),(0,0,0,0))
        self.assertGreater(stats[0]["mapped_pixels"],100)
        self.assertLessEqual(stats[0]["mapped_pixels"],256)
    def test_reject_outside(self):
        source,mask,p=self.setup_case()
        p["maps"][0]["uv_points"][0]=[.5,.5]
        with self.assertRaises(ValueError):warp_islands(source,mask,p)
    def test_reject_fold(self):
        source,mask,p=self.setup_case()
        p["maps"][0]["source_points"]=[[1,0],[0,0],[0,1],[1,1]]
        with self.assertRaises(ValueError):warp_islands(source,mask,p)
    def test_reject_transparent_source(self):
        source,mask,p=self.setup_case()
        source.putpixel((0,0),(0,0,0,0))
        with self.assertRaises(ValueError):warp_islands(source,mask,p)
if __name__=="__main__":unittest.main()

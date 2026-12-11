import unittest
from face_landmark_validation import compare,measures,MOUTHS,BLINKS
class LandmarkTests(unittest.TestCase):
    def data(self):
        base={"mouth_open":.03,"mouth_width":.4,"left_open":.2,"right_open":.2}
        s={k:dict(base) for k in ("neutral","neutral-repeat","neutral-restored",*MOUTHS,*BLINKS)}
        for i,n in enumerate(MOUTHS):s[n]["mouth_open"]+=.03*(i+1)
        s["blinkLeft"]["left_open"]=.01;s["blinkRight"]["right_open"]=.01
        s["blink"]["left_open"]=s["blink"]["right_open"]=.01
        return s
    def test_full_observation(self):
        self.assertEqual(compare(self.data())["status"],"observed")
    def test_wrong_eye_not_confirmed(self):
        s=self.data();s["blinkLeft"]=s["blinkRight"]
        r=compare(s);self.assertEqual(r["status"],"not_confirmed")
        self.assertEqual(next(t for t in r["trials"] if t["name"]=="blinkLeft")["status"],"not_confirmed")
    def test_absent_detection(self):
        s=self.data();s["neutral"]=None
        self.assertEqual(compare(s)["status"],"unmeasured")
        s=self.data();s["aa"]=None
        self.assertEqual(compare(s)["status"],"not_confirmed")
    def test_noise_and_restoration(self):
        s=self.data();s["neutral-repeat"]["mouth_open"]+=.03
        self.assertEqual(compare(s)["status"],"not_confirmed")
        s=self.data();s["neutral-restored"]["left_open"]=.01
        self.assertFalse(compare(s)["neutral_restored"])
    def test_invalid_coordinates(self):
        self.assertIsNone(measures([],512,512))
        self.assertIsNone(measures([{"x":.5,"y":.5}]*478,512,512))
if __name__=="__main__":unittest.main()

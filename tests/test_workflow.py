"""Run with python -m unittest discover -s tests -v. No user footage, accounts or network."""
import json
import math
import os
from pathlib import Path
import tempfile
import unittest
import wave

import numpy as np
from PIL import Image

from arescut import compile_job, render
from arescut.effects import join
from arescut.look import time_curve
from arescut.media import ff, local, probe, run, source
from arescut.plan import CURVES, CUTS, defaults, srt_time


class Logic(unittest.TestCase):
    def test_monotonic_speed(self):
        for name in CURVES:
            pos=[time_curve(i/300, name) for i in range(301)]
            self.assertAlmostEqual(pos[0],0)
            self.assertAlmostEqual(pos[-1],1)
            self.assertGreaterEqual(min(np.diff(pos)), -1e-10)
        held=[time_curve(i/100,"freeze") for i in range(35,60)]
        self.assertEqual(len(set(held)),1)

    def test_transitions_end_on_actual_picture(self):
        before=Image.new("RGB",(90,160),"red")
        now=Image.new("RGB",before.size,"blue")
        for fx in CUTS:
            mid=join(before,now,fx,4,30)
            self.assertEqual(mid.size,now.size)
            if fx!="cut":
                c = np.asarray(mid)
                self.assertGreater(c[:,:,0].max(),10)
                self.assertGreater(c[:,:,2].max(),10)
            self.assertEqual(join(before,now,fx,20,30).tobytes(), now.tobytes())

    def test_untrusted_files(self):
        for p in ("https://site/video.mp4", "//server/clip.mp4", r"C:\video.mp4",
                  "../private.mp4", "ab.mp4:private", "nested/../a.mov", "clip.exe", "b\0.mp4"):
            with self.assertRaises(ValueError):
                local(Path.cwd(),p,{".mp4",".mov"})

    def test_template_has_coverage(self):
        for name in ("pulse","paper"):
            for n in range(1,25):
                used={i for shot in defaults(name,n) for i in shot["clips"]}
                self.assertEqual(used,set(range(n)))
        self.assertEqual(srt_time(59.9997),"00:01:00,000")


class LocalRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name)
        for i,(size,rate) in enumerate([("180x320",30),("320x180",24),("244x244",60)]):
            run([*ff(),"-f","lavfi","-i",f"testsrc2=size={size}:rate={rate}:d=1.6",
                 "-c:v","libx264","-threads","2",cls.root/f"{i}.mp4"])
        run([*ff(),"-f","lavfi","-i","color=black:s=180x320:r=30:d=1.5",
             "-f","lavfi","-i","testsrc2=s=180x320:r=30:d=2",
             "-filter_complex","[0:v][1:v]concat=n=2:v=1:a=0[v]","-map","[v]",
             "-c:v","libx264","-threads","2",cls.root/"lead.mp4"])
        with wave.open(str(cls.root/"empty.wav"),"wb") as f:
            f.setparams((1,2,24000,0,"NONE","NONE"))
            f.writeframes(bytes(24000))  # half a second of digital silence

    def save(self, **parts):
        path=self.root/"sample.json"
        path.write_text(json.dumps(parts),encoding="utf-8")
        return path

    def test_automatic_window(self):
        p=self.save(clips=["lead.mp4"],shots=[{"clips":[0],"frames":30}])
        info=compile_job(p)
        self.assertGreaterEqual(info.shots[0]["sources"][0]["in"],1.45)
        p=self.save(clips=[{"file":"lead.mp4","start":0}])
        self.assertEqual(compile_job(p).shots[0]["sources"][0]["in"],0)

    def test_bad_recipes(self):
        for data in [
            {"clips":[]}, {"clips":["0.mp4"],"template":"typo"},
            {"clips":[{"file":"0.mp4","matte":"2.mp4"}]},
            {"clips":[{"file":"0.mp4","focus":[.4,1.1]}]},
            {"clips":[{"file":"0.mp4","start":math.inf}]},
            {"clips":["0.mp4"],"captions":[{"start":0,"end":.2,"text":"A"},
                                           {"start":.13,"end":1,"text":"B"}]},
            {"clips":["0.mp4"],"shots":[{"clips":[0],"frames":30,"look":"triptych"}]},
            {"clips":["0.mp4"],"shots":[{"clips":[0],"frames":30,"command":"not allowed"}]},
            {"clips":["0.mp4"],"voice":"empty.wav","shots":[{"clips":[0],"frames":12}]},
        ]:
            with self.assertRaises(ValueError):
                compile_job(self.save(**data))

    def test_review_blocks_unmet_requirements(self):
        p=self.save(clips=["1.mp4"],needs=["subject_cutout","tracking","native_template"])
        info=compile_job(p).summary()
        self.assertEqual(info["route"],"review")
        self.assertEqual(len(info["review"]),3)
        with self.assertRaisesRegex(ValueError,"Needs review"):
            render(p,self.root/"blocked",360)
        self.assertFalse((self.root/"blocked").exists())

    def test_supplied_beats_round_cumulatively(self):
        p=self.save(clips=["1.mp4"],needs=["timed_cuts"],cut_at=[.654,1.411])
        info=compile_job(p).summary()
        self.assertEqual(info["route"],"local")
        self.assertEqual(info["frames"],42)
        self.assertEqual([c["frames"] for c in info["timeline"]],[20,22])
        with self.assertRaisesRegex(ValueError,"one end time"):
            compile_job(self.save(clips=["0.mp4"],cut_at=[.5]))

    def test_unmasked_multiformat_clips(self):
        shots=[dict(clips=[0],look="cover",frames=18,curve="rush"),
               dict(clips=[0,1,2],look="triptych",frames=18,curve="brake",transition="blades"),
               dict(clips=[1],look="echo",frames=18,curve="freeze",transition="iris"),
               dict(clips=[2],look="plain",frames=18,transition="diagonal")]
        path=self.save(clips=["0.mp4","1.mp4","2.mp4"],title="TEST",shots=shots,voice="empty.wav",
                       captions=[dict(start=.1,end=.48,text="TAKE 01")])
        dest=self.root/"result"
        result=render(path,dest,360)
        self.assertEqual(result["frames"],72)
        self.assertTrue(probe(dest/"edit.mp4").audio)
        self.assertFalse(probe(dest/"picture.mp4").audio)
        self.assertIn("TAKE 01",(dest/"captions.srt").read_text(encoding="utf-8-sig"))
        self.assertTrue((dest/"voice.wav").is_file())
        frame=[]
        for f in ("edit.mp4","picture.mp4"):
            out=run([*ff(),"-ss","0.3",*source(dest/f),"-an","-frames:v","1",
                     "-pix_fmt","gray","-f","rawvideo","pipe:1"])
            frame.append(np.frombuffer(out,"uint8").astype("float32"))
        self.assertGreater(np.count_nonzero(np.abs(frame[0]-frame[1])>50),1000)
        with self.assertRaises(FileExistsError):
            render(path,dest,360)

    def test_missing_file_cannot_overwrite_or_leave_result(self):
        path=self.save(clips=["missing.mp4"])
        dest=self.root/"absent"
        with self.assertRaises(ValueError):
            render(path,dest,360)
        self.assertFalse(dest.exists())


if __name__=="__main__":
    unittest.main()

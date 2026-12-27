"""Small deterministic renderer. Writes only into a brand-new destination."""
from contextlib import ExitStack
from dataclasses import asdict
import json
from pathlib import Path
import tempfile

from .effects import join, caption
from .look import Style, time_curve
from .media import FPS, Reader, ff, pipe, probe, run, source
from .plan import ReviewRequired, compile_job, srt


def pictures(job, style):
    previous = None
    for n, shot in enumerate(job.shots):
        with ExitStack() as inputs:
            streams = []
            for item in shot["sources"]:
                a = job.assets[item["clip"]]
                args = (a.info, style.w, item["in"], item["span"])
                streams.append((Reader(inputs, a.path, *args),
                                Reader(inputs, a.mask, *args, matte=True) if a.mask else None, a.focus))
            for k in range(shot["frames"]):
                t = k/(shot["frames"]-1)
                progress = time_curve(t, shot["curve"])
                data = []
                for (v, alpha, focus), slot in zip(streams, shot["sources"]):
                    if len(focus) == 4:
                        # Track a user-marked point on the original clip, even when retimed.
                        pos = (slot["in"] + slot["span"]*progress)/job.assets[slot["clip"]].info.duration
                        focus = tuple(a+(b-a)*pos for a,b in zip(focus[:2],focus[2:]))
                    data.append((v.sample(progress), alpha.sample(progress) if alpha else None, focus))
                frame = style.frame(data,n,shot,t)
                yield join(previous,frame,shot["transition"],k,shot["frames"])
            previous = frame


def encoder(stack, size, target):
    w,h=size
    cmd = [*ff(), "-f","rawvideo","-pix_fmt","rgb24","-video_size",f"{w}x{h}",
           "-framerate",str(FPS),"-i","pipe:0","-an","-sn","-map_metadata","-1",
           "-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
           "-c:v","libx264","-preset","veryfast","-crf","16","-g","30",
           "-threads","3","-movflags","+faststart",str(target)]
    return stack.enter_context(pipe(cmd, write=True, max_seconds=1800))


def verify(path, frames, size, audio):
    info = probe(path)
    if ((info.width,info.height)!=tuple(size) or info.codec!="h264" or info.frames!=frames
            or abs(info.duration-frames/FPS)>.01 or info.audio!=audio):
        raise ValueError(f"Output mismatch: {path.name}, {info}")
    # Check the entire bitstream, including the last frame.
    run([*ff(),"-xerror",*source(path),"-map","0:V:0","-map","0:a:0?","-f","null","-"], timeout=300)
    return asdict(info)


def create(job, stage, width):
    style=Style(job,width)
    movie=stage/"edit.mp4"
    base=stage/"picture.mp4" if job.captions else movie
    output=stage/"burned.mp4" if job.voice else movie
    if job.voice and not job.captions:
        base=output
    with ExitStack() as stack:
        video=encoder(stack,style.size,base)
        subtitled=encoder(stack,style.size,output) if job.captions else None
        i=0
        for n, im in enumerate(pictures(job, style)):
            raw=im.tobytes()
            video.write(raw)
            if subtitled:
                t=n/FPS
                while i < len(job.captions) and job.captions[i]["end"] <= t:
                    i+=1
                if i < len(job.captions) and job.captions[i]["start"] <= t:
                    raw=caption(im,style,job.captions[i],t,job.shots).tobytes()
                subtitled.write(raw)
    report=job.summary()
    if job.captions:
        (stage/"captions.srt").write_text(srt(job.captions),encoding="utf-8-sig")
        report["picture"]=verify(base,job.frames,style.size,False)
    if job.voice:
        cmd=[*ff(), *source(output), *source(job.voice), "-map","0:V:0","-map","1:a:0",
             "-c:v","copy","-af","apad","-t",str(job.frames/FPS),"-c:a","aac",
             "-b:a","192k","-map_metadata","-1","-movflags","+faststart",str(movie)]
        run(cmd,timeout=200)
        if job.captions:
            output.unlink()
        else:
            output.rename(stage/"picture.mp4")
        run([*ff(),*source(job.voice),"-map","0:a:0","-vn","-c:a","pcm_s16le","-ar","48000",
             "-map_metadata","-1",str(stage/"voice.wav")])
    report["output"]=verify(movie,job.frames,style.size,bool(job.voice))
    (stage/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return report


def render(brief, directory, width=720, *, decision=None):
    if width not in (360,540,720,1080):
        raise ValueError("Use 360, 540, 720 or 1080 pixels")
    directory=Path(directory).absolute()
    if directory.exists() or directory.is_symlink():
        raise FileExistsError("Destination already exists. Choose a new directory.")
    job=compile_job(brief, decision=decision)
    if job.review:
        raise ReviewRequired("Needs review: " + " ".join(note["reason"] for note in job.review))
    directory.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent,prefix=".arescut-") as temp:
        stage=Path(temp)/"result"
        stage.mkdir()
        report=create(job,stage,width)
        if directory.exists() or directory.is_symlink():
            raise FileExistsError("Destination appeared during render")
        stage.rename(directory)
    return report

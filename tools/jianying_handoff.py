"""Optional, local-only experiment. Create an isolated draft, never open or drive an editor."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import uuid


def read_json(file):
    if file.is_symlink() or file.stat().st_size > 1_000_000:
        raise ValueError("Invalid edit report")
    return json.loads(file.read_text(encoding="utf-8-sig"))


def subtitles(file):
    def micros(t):
        h, m, s, ms = (int(x) for x in re.split("[:,]",t))
        return ((3600*h + 60*m + s)*1000 + ms)*1000
    if file.is_symlink() or file.stat().st_size > 512000:
        raise ValueError("Invalid SRT")
    for part in re.split(r"\n\s*\n",file.read_text(encoding="utf-8-sig").strip()):
        _, timing, text = part.split("\n",2)
        a, b = map(micros,timing.split(" --> "))
        yield a,b,text


def export(source, destination):
    # Optional dependency. Never load an adapter specified by a customer's JSON.
    root = os.environ.get("JY_SKILL_ROOT")
    if root:
        where = Path(root)
        if not where.is_absolute() or not (where/"scripts/vendor/pyJianYingDraft").is_dir():
            raise ValueError("JY_SKILL_ROOT must identify a trusted local installation")
        sys.path.insert(0,str(where/"scripts/vendor"))
    import pyJianYingDraft as jy
    src=source.resolve(strict=True)
    report=read_json(src/"report.json")
    fps=report["fps"]
    if fps != 30:
        raise ValueError("Expected 30 fps")
    output=report["output"]
    dest=destination.resolve()
    if dest.exists() or not re.fullmatch(r"[\w -]{1,60}",dest.name):
        raise ValueError("Use a fresh, simple name in the workspace")
    picture=src/("picture.mp4" if report["captions"] or report["audio"]=="voice" else "edit.mp4")
    if not picture.is_file() or picture.is_symlink():
        raise ValueError("Missing clean picture")
    cues=list(subtitles(src/"captions.srt")) if report["captions"] else []
    if len(cues)!=report["captions"]:
        raise ValueError("Cue count changed")
    dest.parent.mkdir(parents=True,exist_ok=True)
    df=jy.DraftFolder(str(dest.parent))
    script=df.create_draft(dest.name,output["width"],output["height"],fps,allow_replace=False)
    uid=str(uuid.uuid4()).upper()
    script.content["id"]=uid
    script.add_track(jy.TrackType.video,"Shots")
    video=jy.VideoMaterial(str(picture))
    cursor=0
    for shot in report["timeline"]:
        start=round(shot["frame"]*1e6/fps)
        end=round((shot["frame"]+shot["frames"])*1e6/fps)
        if start!=cursor or end<=start:
            raise ValueError("Non-contiguous edit")
        segment=jy.VideoSegment(video,jy.trange(start,end-start),
                                source_timerange=jy.trange(start,end-start))
        script.add_segment(segment,"Shots")
        cursor=end
    if cues:
        script.add_track(jy.TrackType.text,"Captions")
        for a,b,text in cues:
            if not 0<=a<b<=cursor:
                raise ValueError("Cue outside edit")
            script.add_segment(jy.TextSegment(
                text,jy.trange(a,b-a),style=jy.TextStyle(size=5.3,bold=True,align=1),
                clip_settings=jy.ClipSettings(transform_y=-.68),
                border=jy.TextBorder(width=28)),"Captions")
    if report["audio"]=="voice":
        voice=src/"voice.wav"
        if not voice.is_file() or voice.is_symlink():
            raise ValueError("Missing voice")
        script.add_track(jy.TrackType.audio,"Voice")
        sound=jy.AudioMaterial(str(voice))
        script.add_segment(jy.AudioSegment(sound,jy.trange(0,min(sound.duration,cursor))),"Voice")
    script.save()
    meta_file=dest/"draft_meta_info.json"
    meta=read_json(meta_file)
    meta.update(draft_name=dest.name,draft_fold_path=dest.as_posix(),
                draft_root_path=dest.parent.as_posix(),draft_id=uid,tm_duration=cursor)
    meta_file.write_text(json.dumps(meta,ensure_ascii=False),encoding="utf-8")
    data=read_json(dest/"draft_content.json")
    tracks={track["type"]:len(track["segments"]) for track in data["tracks"]}
    if (data["duration"]!=cursor or cursor!=round(report["frames"]*1e6/fps)
            or tracks["video"]!=len(report["timeline"]) or tracks.get("text",0)!=len(cues)
            or tracks.get("audio",0)!=int(report["audio"]=="voice")):
        raise ValueError("Draft track readback failed")
    for group in ("videos","audios"):
        for item in data["materials"].get(group,[]):
            if not Path(item["path"]).is_file():
                raise ValueError("Unresolved material")
    return {"tracks":tracks,"duration_us":cursor,"checked":"file_readback_only",
            "editor_opened":False,"media":"external_local_references"}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    cli.add_argument("destination",type=Path)
    args=cli.parse_args()
    print(json.dumps(export(args.source,args.destination)))

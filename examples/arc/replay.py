"""Run with the Ares Cut 0.2.0 checkout or installed package."""
import argparse,os,sys,subprocess
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--repo",type=Path,help="Path to the Ares Cut source checkout")
    parser.add_argument("--preview",action="store_true")
    opt=parser.parse_args()
    if opt.repo:
        repo=opt.repo.resolve(strict=True)
        if not all((repo/n/'__init__.py').is_file() for n in ('arescut','cutfx')):
            parser.error('Choose the repository root with arescut/ and cutfx/.')
        sys.path.insert(0,str(repo))
    from arescut.media import ff,source,run
    from arescut.render import verify
    from promo import go
    from shutil import copy2
    src=Path(__file__).resolve().parent
    folder=opt.folder.absolute()
    folder.mkdir(exist_ok=False,parents=True)
    for name in ('util','nature','cosmos','cut'):
        copy2(src/(name+'.cl'),folder)
    os.chdir(folder)
    go(opt.preview)
    if opt.preview:
        print(folder/'comp.jpg')
        return
    subprocess.run([sys.executable,'-B',src/'sync.py'],check=True)
    movie=folder/'arc-master.mp4'
    run([*ff(),*source(folder/'arc-picture.mp4'),*source(folder/'kinetics.wav'),'-map','0:v:0','-map','1:a:0','-map_metadata','-1','-c:v','copy','-af','volume=-1.2dB','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart',str(movie)],timeout=300)
    verify(movie,720,(1080,1920),True)
    print(movie)
if __name__=='__main__':main()

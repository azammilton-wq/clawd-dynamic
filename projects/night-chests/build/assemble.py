"""Join the finished shots of each part, burn in the captions, add the mix. usage: assemble.py [part ...]"""
import json,subprocess,sys
from pathlib import Path
A=Path('projects/night-chests/audio');O=Path('out/reels');O.mkdir(parents=True,exist_ok=True)
for p in [int(x) for x in sys.argv[1:]] or [1,2,3]:
    sh=json.load(open(f'public/mc-preview/night/part{p}/plan.json'))['shots'];n=sh[-1]['endFrame']
    miss=[s['shotId'] for s in sh if not Path(f"out/final/{s['shotId']}.mp4").exists()]
    if miss:print('part',p,'waiting for',miss);continue
    L=O/f'part{p}.txt';L.write_text(''.join(f"file '{Path('out/final/'+s['shotId']+'.mp4').resolve()}'\n" for s in sh));f=O/f'night-chests-part{p}.mp4'
    subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',str(L),'-i',str(A/f'mix{p}.wav'),'-vf',f'ass={A}/cap{p}.ass,format=yuv420p','-c:v','libx264','-preset','medium','-crf','18','-maxrate','14M','-bufsize','20M','-r','30','-c:a','aac','-b:a','192k','-t',str(n/30),'-movflags','+faststart',str(f)],check=True)
    q=subprocess.run(['ffprobe','-v','error','-count_packets','-show_entries','stream=codec_name,width,height,nb_read_packets,duration','-of','csv=p=0',str(f)],capture_output=True,text=True).stdout.split();print(f.name,q,'want',n,'frames',round(f.stat().st_size/1e6,1),'MB')

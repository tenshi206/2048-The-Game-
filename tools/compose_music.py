"""Sixteen-bar ambient themes with soft attacks and circular stereo ambience."""
from array import array
import math
from pathlib import Path
import sys
import wave

# tempo, tonic, chord roots, melodic scale degrees, brightness
SCORES = {
 'classic': (76, 60, [0,5,9,7,0,9,5,7], [4,7,12,7,9,7,4,2], .22),
 'polar': (60, 62, [0,9,5,7,0,5,9,7], [12,7,4,2,7,9,14,7], .55),
 'neon': (88, 57, [9,5,0,7,9,0,5,7], [9,12,16,14,12,7,9,4], .32),
 'obsidian': (56, 48, [9,5,0,7,9,5,7,7], [9,7,4,2,0,4,7,2], .18),
 'sakura': (72, 62, [0,5,0,7,9,5,0,7], [2,4,7,12,9,7,4,2], .65),
 'forest': (66, 55, [0,5,9,5,0,7,5,7], [7,9,12,9,4,2,4,7], .12),
 'sunset': (70, 58, [0,9,5,7,0,5,9,7], [4,7,11,12,9,7,4,2], .28),
 'moon': (62, 60, [5,0,9,7,5,9,0,7], [16,14,12,7,9,12,14,7], .48),
}

def compose():
 rate=22050
 folder=Path(__file__).resolve().parents[1]/'sounds'/'music'
 folder.mkdir(exist_ok=True)
 for theme,(bpm,tonic,roots,melody,bright) in SCORES.items():
  beat=60/bpm; n=round(64*beat*rate); mix=array('f',[0])*n
  def note(start,duration,midi,gain,pad=False):
   freq=440*2**((midi-69)/12); length=int(duration*rate)
   for i in range(length):
    t=i/rate; u=i/length
    env=(math.sin(math.pi*u)**2 if pad else (1-math.exp(-t*24))*math.exp(-t*1.8)*min(1,(duration-t)/.25))
    tone=math.sin(math.tau*freq*t)+bright*.45*math.sin(math.tau*freq*2*t)*math.exp(-t*2)
    mix[(round(start*rate)+i)%n]+=gain*env*tone
  for bar,root in enumerate(roots*2):
   minor=root==9
   chord=[root,root+(3 if minor else 4),root+7]
   # Voice chords in a narrow register for gentle harmonic movement.
   for pitch in chord:
    voiced=pitch if pitch < 12 else pitch-12
    note(bar*4*beat,5*beat,tonic+voiced,.017,True)
   note(bar*4*beat,3.8*beat,tonic+root-24,.025,True)
   phrase=bar//8
   pitches=(melody[bar%8],chord[1],melody[(bar+1+phrase)%8])
   for j,pitch in enumerate(pitches):
    # Leave a breath at phrase endings and answer more sparsely on the repeat.
    if (bar%4==3 and j==2) or (phrase and j==1):
     continue
    consonant=min((p+octave for p in chord for octave in (-12,0,12)),
                  key=lambda p: abs(p-pitch))
    register=0 if theme in ('obsidian','forest','sunset') else 12
    note((bar*4+j*1.25+.25+phrase*.125)*beat,3*beat,
         tonic+consonant+register,.025*(1-.12*j))
   if theme in ('neon','sakura','classic'):
    for j in range(4 if not phrase else 2):
     note((bar*4+j+.5)*beat,beat,tonic+chord[j%3],.008)
  # Circular delay preserves the phrase boundary including release tails.
  delays=[round(seconds*rate) for seconds in (.113,.173,beat*.75,beat*1.5)]
  pcm=array('h')
  for i,v in enumerate(mix):
   shared=mix[(i-delays[2])%n]*.10+mix[(i-delays[3])%n]*.06
   for side in (0,1):
    wet=mix[(i-delays[side])%n]*.16
    pcm.append(round(max(-.95,min(.95,v*.88+wet+shared))*32767))
  if sys.byteorder!='little': pcm.byteswap()
  with wave.open(str(folder/f'{theme}.wav'),'wb') as out:
   out.setparams((2,2,rate,0,'NONE','not compressed'));out.writeframes(pcm.tobytes())
  print(theme,round(n/rate,1),flush=True)
if __name__=='__main__': compose()

#!/usr/bin/env python3
"""Synthetic polyphonic audio, real encoded MP3/FLAC, actual Kotlin gain policy.
Requires Python 3, ffmpeg, ffprobe and kotlinc. No user audio or network.
"""
import array, hashlib, json, math, pathlib, re, subprocess, tempfile, wave

ROOT = pathlib.Path(__file__).resolve().parent
RATE = 48000

def run(*args, input=None):
    return subprocess.run(args, input=input, text=True, capture_output=True, check=True)

def measure(path):
    log = run('ffmpeg', '-hide_banner', '-i', str(path), '-af',
              'loudnorm=I=-18:TP=-1:LRA=11:print_format=json', '-f', 'null', '-').stderr
    data = json.loads(re.findall(r'\{[^{}]+\}', log)[-1])
    return float(data['input_i']), float(data['input_tp'])

def synth(path, amplitude):
    pcm = array.array('h')
    for i in range(6 * RATE):
        t = i / RATE
        beat = (t * 2) % 1
        env = .30 + .55 * math.exp(-beat * 5)
        tone = (.40 * math.sin(2*math.pi*110*t) + .22 * math.sin(2*math.pi*220*t)
                + .19 * math.sin(2*math.pi*330*t) + .12 * math.sin(2*math.pi*660*t))
        for phase in (0, .35):
            value = amplitude * env * (tone + .06 * math.sin(2*math.pi*440*t + phase))
            pcm.append(round(32767 * value))
    if __import__('sys').byteorder != 'little': pcm.byteswap()
    with wave.open(str(path), 'wb') as out:
        out.setparams((2, 2, RATE, 0, 'NONE', 'not compressed')); out.writeframes(pcm.tobytes())

def gain(jar, path, mode):
    info = json.loads(run('ffprobe', '-v', 'error', '-show_format', '-of', 'json', str(path)).stdout)
    tags = info['format'].get('tags', {})
    assert any(k.upper() == 'REPLAYGAIN_TRACK_GAIN' for k in tags)
    raw = ''.join(f'{k}\t{v}\n' for k,v in tags.items())
    output = run('java', '-cp', str(jar), 'app.remix.player.research.ReplayGainFileProbe', mode, input=raw).stdout
    factor, limited, source = output.strip().split('\t')
    return float(factor), limited == 'true', source

def main():
    with tempfile.TemporaryDirectory() as tmp:
        d = pathlib.Path(tmp); jar = d/'gain.jar'
        run('kotlinc', str(ROOT/'ReplayGainProbe.kt'), str(ROOT/'ReplayGainMetadata.kt'), '-include-runtime', '-d', str(jar))
        print(run('java', '-cp', str(jar), 'app.remix.player.research.ReplayGainFileProbe', '--selftest').stdout.strip())
        for codec in ('mp3', 'flac'):
            results=[]
            for name, amp in [('quiet', .12), ('loud', .85)]:
                wav=d/f'{name}.wav'; encoded=d/f'{name}.{codec}'; tagged=d/f'{name}-tagged.{codec}'
                synth(wav, amp)
                run('ffmpeg','-v','error','-y','-i',str(wav),'-c:a','libmp3lame' if codec=='mp3' else 'flac',str(encoded))
                before, tp=measure(encoded)
                run('ffmpeg','-v','error','-y','-i',str(encoded),'-c','copy',
                    '-metadata',f'REPLAYGAIN_TRACK_GAIN={-18-before:+.2f} dB',
                    '-metadata',f'REPLAYGAIN_TRACK_PEAK={10**(tp/20):.9f}',
                    '-metadata','REPLAYGAIN_ALBUM_GAIN=-4.00 dB','-metadata','REPLAYGAIN_ALBUM_PEAK=1.000000000',str(tagged))
                original=hashlib.sha256(tagged.read_bytes()).digest()
                g, limited, mode=gain(jar, tagged, 'TRACK'); assert mode=='TRACK'
                assert gain(jar,tagged,'OFF')[0]==1.0
                assert abs(gain(jar,tagged,'ALBUM')[0]-10**(-4/20))<1e-12
                out=d/'normalized.wav'
                run('ffmpeg','-v','error','-y','-i',str(tagged),'-af',f'volume={g:.17g}','-c:a','pcm_f32le',str(out))
                after, peak=measure(out)
                assert peak<=-0.9 and abs(after+18)<=.2
                assert original==hashlib.sha256(tagged.read_bytes()).digest()
                results.append((before,after))
                print(f'{codec.upper()} {name}: {before:.2f} -> {after:.2f} LUFS, peak {peak:.2f} dBTP, gain {g:.6f}, limited={limited}')
            assert abs(results[0][0]-results[1][0])>10
            assert abs(results[0][1]-results[1][1])<=.2
        print('PASS: 4 encoded files, real tags, track/album/off, source SHA unchanged, independent measured output')

if __name__=='__main__': main()

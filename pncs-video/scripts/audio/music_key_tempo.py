import sys, subprocess, numpy as np
def load(p, t0=0, t1=None, sr=22050):
    a = ["ffmpeg", "-v", "error", "-ss", str(t0)] + (["-t", str(t1 - t0)] if t1 else []) + ["-i", p, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.check_output(a), np.float32), sr
MAJ = np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88]); MIN = np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
N = ["C","C#","D","Eb","E","F","F#","G","Ab","A","Bb","B"]
def analyse(p, t0=0, t1=None):
    x, sr = load(p, t0, t1); n = 8192; hop = 4096
    w = np.hanning(n); f = np.fft.rfftfreq(n, 1 / sr); m = (f > 60) & (f < 2000)
    pc = np.round(12 * np.log2(f[m] / 440) + 9).astype(int) % 12
    chroma = np.zeros(12); flux = []; prev = None
    for i in range(0, len(x) - n, hop):
        s = np.abs(np.fft.rfft(x[i:i + n] * w)); sm = s[m] ** 2
        chroma += np.bincount(pc, sm, 12)
    chroma /= chroma.sum()
    sc = [(np.corrcoef(np.roll(MAJ, k), chroma)[0, 1], N[k] + " major") for k in range(12)] + [(np.corrcoef(np.roll(MIN, k), chroma)[0, 1], N[k] + " minor") for k in range(12)]
    sc.sort(reverse=True)
    # tempo from onset envelope
    hop2 = 512; e = np.array([np.sum(x[i:i + 1024] ** 2) for i in range(0, len(x) - 1024, hop2)]); o = np.maximum(0, np.diff(np.log(e + 1e-9)))
    o -= o.mean(); ac = np.correlate(o, o, "full")[len(o) - 1:]; fps = sr / hop2
    lags = np.arange(int(fps * 60 / 180), int(fps * 60 / 60)); bpm = 60 * fps / lags[np.argmax(ac[lags])]
    # brightness
    S = np.abs(np.fft.rfft(x[: sr * 30] * 1.0)); F = np.fft.rfftfreq(len(x[: sr * 30]), 1 / sr); cent = (S * F).sum() / S.sum()
    maj = max(v for v, k in sc if "major" in k); mn = max(v for v, k in sc if "minor" in k)
    print(f"{p.split('/')[-1][:40]:40s} key {sc[0][1]:9s} ({sc[0][0]:.2f}; 2nd {sc[1][1]} {sc[1][0]:.2f}) major-minor {maj - mn:+.2f}  ~{bpm:.0f} BPM  centroid {cent:.0f} Hz")
for a in sys.argv[1:]:
    p, *r = a.split("@"); analyse(p, *(float(v) for v in r[0].split("-")) if r else ())

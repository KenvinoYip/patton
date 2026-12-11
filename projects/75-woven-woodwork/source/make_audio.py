from math import sin, exp, tau, pi, tanh
from pathlib import Path
from random import Random
import array, subprocess, sys, wave

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'engine'))
import imageio_ffmpeg

PROJECT = Path(__file__).resolve().parents[1]
SR = 48000
DURATION = 60
N_SAMPLES = SR * DURATION


def generate_audio():
    buf = [0.0] * N_SAMPLES
    rng = Random(75)

    def add_tone(at, dur, f0, f1, amp, decay=4.5, harm=0.10, harm3=0.0, attack=0.006):
        start = round(at * SR)
        count = round(dur * SR)
        if start >= N_SAMPLES or start + count <= 0:
            return
        i0 = max(0, -start)
        i1 = min(count, N_SAMPLES - start)
        for i in range(i0, i1):
            t = i / SR
            frac = t / dur
            freq = f0 + (f1 - f0) * (frac * 0.5)
            phase = tau * freq * t
            env = min(1.0, t / attack) * exp(-decay * frac) * (1.0 - frac)
            sig = sin(phase) + harm * sin(phase * 2.0)
            if harm3:
                sig += harm3 * sin(phase * 3.0)
            buf[start + i] += amp * env * sig

    # 1. Warm acoustic cello/woodwind pad in G major
    chords = [
        (98.00, 146.83, 196.00, 246.94, 293.66),   # G
        (82.41, 123.47, 164.81, 246.94, 293.66),   # Em7
        (65.41, 130.81, 164.81, 196.00, 246.94),   # Cmaj7
        (73.42, 146.83, 185.00, 220.00, 293.66),   # D6
    ]
    for idx in range(11):
        chord = chords[idx % len(chords)]
        at = 5.6 * idx - 1.2
        for n, f in enumerate(chord):
            i0 = max(0, round(at * SR))
            i1 = min(N_SAMPLES, round((at + 7.6) * SR))
            for i in range(i0, i1):
                t = i / SR
                local = t - at
                att = min(1.0, local / 2.0)
                rel = min(1.0, (7.6 - local) / 2.4)
                env = (sin(pi / 2 * att) ** 2) * (sin(pi / 2 * rel) ** 2)
                sway = 0.88 + 0.12 * sin(tau * (0.14 + n * 0.02) * t + n)
                amp = 0.025 if n < 2 else 0.014
                buf[i] += env * sway * amp * (sin(tau * f * t) + 0.15 * sin(tau * f * 1.0012 * t + n))

    # 2. Sunlit Wooden Music Box & Acoustic Kalimba/Guitar melody running throughout 60s
    melody_bars = [
        (392.00, 493.88, 587.33, 739.99, 880.00, 739.99, 587.33, 493.88),  # Gmaj9
        (329.63, 493.88, 587.33, 659.25, 739.99, 659.25, 587.33, 493.88),  # Em9
        (261.63, 392.00, 493.88, 587.33, 659.25, 587.33, 493.88, 392.00),  # Cmaj9
        (293.66, 440.00, 554.37, 659.25, 739.99, 659.25, 554.37, 440.00),  # Dmaj9
    ]
    step_dur = 0.34
    for s_idx in range(int(DURATION / step_dur)):
        bar = melody_bars[(s_idx // 8) % len(melody_bars)]
        nf = bar[s_idx % 8]
        nt = s_idx * step_dur + 0.05
        # Bright woody music-box pluck + warm bass pluck on beat 0 & 4
        add_tone(nt, 0.95, nf, nf, 0.095, decay=3.2, harm=0.26, harm3=0.08, attack=0.004)
        if s_idx % 4 == 0:
            add_tone(nt, 1.10, nf * 0.5, nf * 0.5, 0.055, decay=2.8, harm=0.14, attack=0.006)

    # 3. Gentle Sunlit Forest Breeze & Leaf Rustle (800-2600 Hz airy breeze, NOT ocean surf)
    lp, hp1, hp2 = 0.0, 0.0, 0.0
    for i in range(N_SAMPLES):
        t = i / SR
        w = rng.uniform(-1.0, 1.0)
        lp = lp * 0.68 + w * 0.32
        hp1 = hp1 * 0.91 + lp * 0.09
        breeze = lp - hp1
        hp2 = hp2 * 0.97 + breeze * 0.03
        gust = 0.55 + 0.30 * sin(tau * 0.16 * t) + 0.15 * sin(tau * 0.43 * t + 1.2)
        buf[i] += (breeze - hp2 * 0.4) * 0.13 * gust

    taps = [1.5, 4.0, 8.05, 11.10, 15.0]
    wood_pent = [587.33, 659.25, 783.99, 880.00, 1174.66]

    for stage in range(3):
        base = stage * 19.0

        for j, tap_u in enumerate(taps):
            tap_t = base + tap_u
            hit_t = tap_t + 0.29

            # Crisp bubble/wood tap
            add_tone(tap_t, 0.070, 340, 620, 0.072, decay=4.5, harm=0.10, attack=0.003)
            # Soft airy breeze brush during flight
            add_tone(tap_t + 0.06, 0.17, 720, 980, 0.014, decay=3.8, harm=0.05, attack=0.04)

            # Warm rosewood marimba + crisp woodblock "tok!" on lock hit
            f_lock = wood_pent[j]
            add_tone(hit_t, 0.48 if j < 4 else 0.78, f_lock, f_lock, 0.110, decay=3.4, harm=0.18, harm3=0.05, attack=0.003)
            add_tone(hit_t, 0.040, f_lock * 2.1, f_lock * 1.5, 0.095, decay=5.2, harm=0.06, attack=0.002)

            # Tap 1 (2nd hit): Warm wooden resonance box thump (no underwater sub-pulse)
            if j == 1:
                add_tone(hit_t, 0.42, 146.83, 110.0, 0.105, decay=4.2, harm=0.12, attack=0.005)
                add_tone(hit_t + 0.18, 0.35, 220.0, 165.0, 0.055, decay=4.2, harm=0.10, attack=0.006)

            # Tap 4 (5th hit): Warm wooden frame drum + music-box arpeggio bloom
            if j == 4:
                add_tone(hit_t, 0.75, 110.0, 65.0, 0.155, decay=4.0, harm=0.10, attack=0.005)
                for k, af in enumerate((587.33, 739.99, 880.00, 1174.66)):
                    add_tone(hit_t + k * 0.055, 0.85, af, af, 0.052, decay=2.8, harm=0.18)

        # Layer dissolve & next-layer bloom: delicate wind-chime / wooden xylophone sweep
        if stage < 2:
            for k in range(6):
                add_tone(base + 15.65 + k * 0.11, 0.14, 520 + k * 105, 520 + k * 105, 0.028, decay=3.6, harm=0.12)

        # Three-phase Reward Shower (20 / 32 amber gems & golden beads)
        reward_count = 20 if stage < 2 else 32
        step = 0.042 if stage < 2 else 0.028
        for j in range(reward_count):
            drop_t = base + 15.55 + j * step
            add_tone(drop_t, 0.045, 920 + (j % 12) * 30, 1180 + (j % 12) * 32, 0.018, decay=4.5, harm=0.06)
            # Loud, juicy Q-elastic bubble-bounce pop
            bounce_t = drop_t + 1.15
            bf = 275 + (j % 5) * 52
            add_tone(bounce_t, 0.13, bf, bf * 1.75, 0.340, decay=3.5, harm=0.16, attack=0.002)
            add_tone(bounce_t, 0.055, bf * 2.1, bf * 2.6, 0.115, decay=4.2, harm=0.06, attack=0.002)
            # Ascending golden music-box collect ding
            collect_t = drop_t + 2.45
            cf = 880.0 * (1.022 ** j)
            add_tone(collect_t, 0.22, cf, cf * 1.003, 0.090, decay=4.2, harm=0.20, attack=0.003)

    pcm = array.array('h')
    for i, s in enumerate(buf):
        t = i / SR
        fade = min(1.0, t / 0.25, max(0.0, (DURATION - t) / 1.0))
        val = tanh(s * fade * 1.15)
        pcm.append(max(-32767, min(32767, round(val * 32767))))

    wav_path = PROJECT / '.render-cache' / 'soundtrack.wav'
    wav_path.parent.mkdir(exist_ok=True)
    with wave.open(str(wav_path), 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    m4a_path = PROJECT / 'assets' / 'soundtrack.m4a'
    subprocess.run([ff, '-v', 'error', '-y', '-i', str(wav_path), '-c:a', 'aac', '-b:a', '192k', str(m4a_path)], check=True)
    print(f'Generated {m4a_path}')


if __name__ == '__main__':
    generate_audio()

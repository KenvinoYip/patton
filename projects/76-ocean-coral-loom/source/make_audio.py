from math import sin, exp, tau, pi, tanh
from pathlib import Path
from random import Random
import array, subprocess, sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'engine'))
import imageio_ffmpeg

PROJECT = Path(__file__).resolve().parents[1]
SR = 48000
DURATION = 60
N_SAMPLES = SR * DURATION


def generate_audio():
    buf = [0.0] * N_SAMPLES
    rng = Random(76)

    def add_tone(at, dur, f0, f1, amp, decay=4.5, harm=0.10, attack=0.006):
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
            buf[start + i] += amp * env * (sin(phase) + harm * sin(phase * 2.01))

    ff = imageio_ffmpeg.get_ffmpeg_exe()
    splash_mp3 = PROJECT / '水花.mp3'
    splash_samples = []
    if splash_mp3.is_file():
        splash_wav = PROJECT / '.render-cache' / 'splash.wav'
        splash_wav.parent.mkdir(exist_ok=True)
        subprocess.run([ff, '-v', 'error', '-y', '-i', str(splash_mp3), '-ac', '1', '-ar', str(SR),
                        '-af', 'silenceremove=start_periods=1:start_silence=0.01:start_threshold=-45dB',
                        str(splash_wav)], check=True)
        import wave
        with wave.open(str(splash_wav), 'rb') as sw:
            raw = array.array('h', sw.readframes(sw.getnframes()))
            splash_samples = [x / 32767.0 for x in raw]

    def add_sample(at, samples, gain):
        if not samples:
            return
        start = round(at * SR)
        n = len(samples)
        fade_tail = min(720, n // 4)
        for i in range(max(0, -start), min(n, N_SAMPLES - start)):
            env = 1.0 if i < n - fade_tail else (n - i) / fade_tail
            buf[start + i] += samples[i] * gain * env

    # 1. Dreamy underwater ambient score: warm pad + gentle ocean harp arpeggio
    chords = [
        (98.00, 146.83, 196.00, 246.94, 293.66),
        (82.41, 130.81, 196.00, 246.94, 329.63),
        (73.42, 110.00, 146.83, 220.00, 261.63),
        (87.31, 130.81, 174.61, 220.00, 261.63),
        (98.00, 146.83, 196.00, 246.94, 293.66),
    ]
    for idx in range(11):
        chord = chords[idx % len(chords)]
        at = 5.6 * idx - 1.2
        for n, f in enumerate(chord):
            i0 = max(0, round(at * SR))
            i1 = min(N_SAMPLES, round((at + 7.8) * SR))
            for i in range(i0, i1):
                t = i / SR
                local = t - at
                att = min(1.0, local / 2.2)
                rel = min(1.0, (7.8 - local) / 2.6)
                env = (sin(pi / 2 * att) ** 2) * (sin(pi / 2 * rel) ** 2)
                sway = 0.86 + 0.14 * sin(tau * (0.15 + n * 0.02) * t + n)
                amp = 0.032 if n < 2 else 0.020
                buf[i] += env * sway * amp * (sin(tau * f * t + 0.25 * sin(tau * 0.11 * t + n)) + 0.18 * sin(tau * f * 1.0015 * t + n))

    # Continuous dreamy underwater harp arpeggio running seamlessly throughout all 60 seconds
    arp_bars = [
        (261.63, 392.00, 493.88, 587.33, 659.25, 587.33, 493.88, 392.00),  # Cmaj9
        (220.00, 329.63, 392.00, 493.88, 523.25, 493.88, 392.00, 329.63),  # Am9
        (174.61, 261.63, 329.63, 392.00, 440.00, 392.00, 329.63, 261.63),  # Fmaj9
        (196.00, 293.66, 369.99, 440.00, 493.88, 440.00, 369.99, 293.66),  # Gmaj9
    ]
    step_dur = 0.36
    total_steps = int(DURATION / step_dur)
    for s_idx in range(total_steps):
        bar = arp_bars[(s_idx // 8) % len(arp_bars)]
        nf = bar[s_idx % 8]
        nt = s_idx * step_dur + 0.05
        add_tone(nt, 1.35, nf, nf * 1.002, 0.120, decay=2.2, harm=0.22, attack=0.010)

    # Audible, silky underwater ocean-current white noise (300-1800 Hz band + slow tide swell)
    lp1, lp2, dc = 0.0, 0.0, 0.0
    for i in range(N_SAMPLES):
        t = i / SR
        w = rng.uniform(-1.0, 1.0)
        lp1 = lp1 * 0.78 + w * 0.22
        lp2 = lp2 * 0.75 + lp1 * 0.25
        dc = dc * 0.992 + lp2 * 0.008
        ocean_hush = lp2 - dc
        tide = 0.68 + 0.32 * sin(tau * 0.11 * t)
        buf[i] += ocean_hush * 0.19 * tide

    # Gentle ambient deep-sea bubbles scattered throughout
    for _ in range(36):
        bt = rng.uniform(0.4, 58.5)
        bf = rng.uniform(320, 680)
        add_tone(bt, 0.065, bf, bf * 1.55, 0.016, decay=3.5, harm=0.05)

    taps = [1.5, 4.0, 8.05, 11.10, 15.0]
    pentatonic = [523.25, 587.33, 659.25, 783.99, 1046.50]

    for stage in range(3):
        base = stage * 19.0

        # 2. Bubble tap + letter flight + 5-stage ascending lock chimes
        for j, tap_u in enumerate(taps):
            tap_t = base + tap_u
            hit_t = tap_t + 0.29

            # Cute underwater bubble pluck on tap
            add_tone(tap_t, 0.080, 290, 560, 0.068, decay=4.2, harm=0.08, attack=0.004)
            # Soft water-whoosh during flight
            add_tone(tap_t + 0.06, 0.19, 640, 920, 0.018, decay=3.5, harm=0.04, attack=0.04)

            # Lock hit: real 水花.mp3 splash sample
            if splash_samples:
                add_sample(hit_t, splash_samples, 0.28 if j < 4 else 0.36)
            else:
                f_lock = pentatonic[j]
                add_tone(hit_t, 0.42 if j < 4 else 0.70, f_lock, f_lock * 1.003, 0.078, decay=4.0, harm=0.14)

            # Tap 1 (2nd hit): Sub-bass water-wave pulse matching the double ripple rings
            if j == 1:
                add_tone(hit_t, 0.65, 96, 52, 0.115, decay=3.6, harm=0.06, attack=0.010)
                add_tone(hit_t + 0.22, 0.55, 118, 64, 0.060, decay=3.8, harm=0.05, attack=0.012)

            # Tap 4 (5th hit): Grand bloom deep ocean drum + arpeggio
            if j == 4:
                add_tone(hit_t, 0.95, 76, 38, 0.165, decay=3.8, harm=0.08, attack=0.008)
                for k, af in enumerate((523.25, 659.25, 783.99, 1046.50)):
                    add_tone(hit_t + k * 0.055, 0.85, af, af, 0.042, decay=2.8, harm=0.12)

        # 3. Layer dissolve & next-layer pearl bloom shimmer
        if stage < 2:
            for k in range(6):
                add_tone(base + 15.65 + k * 0.11, 0.12, 420 + k * 95, 620 + k * 110, 0.024, decay=3.2, harm=0.06)

        # 4. Three-phase Reward Shower (Fountain -> Bubble Bounce -> HUD Collect Ding!)
        reward_count = 20 if stage < 2 else 32
        step = 0.042 if stage < 2 else 0.028
        for j in range(reward_count):
            drop_t = base + 15.55 + j * step
            # Phase 1: Fountain pop sparkle
            add_tone(drop_t, 0.045, 860 + (j % 12) * 28, 1120 + (j % 12) * 32, 0.018, decay=4.5, harm=0.05)
            # Phase 2: Bounce on lower bubble pile (extra-loud, juicy Q-elastic water-bubble pop)
            bounce_t = drop_t + 1.15
            bf = 275 + (j % 5) * 52
            add_tone(bounce_t, 0.13, bf, bf * 1.75, 0.340, decay=3.5, harm=0.16, attack=0.002)
            add_tone(bounce_t, 0.055, bf * 2.1, bf * 2.6, 0.115, decay=4.2, harm=0.06, attack=0.002)
            # Phase 3: Arrive at HUD counter (joyful ascending crystal collect ding!)
            collect_t = drop_t + 2.45
            cf = 880.0 * (1.022 ** j)
            add_tone(collect_t, 0.22, cf, cf * 1.005, 0.088, decay=4.4, harm=0.16, attack=0.004)

    # Fade in/out + gentle soft-clipping
    pcm = array.array('h')
    for i, s in enumerate(buf):
        t = i / SR
        fade = min(1.0, t / 0.25, max(0.0, (DURATION - t) / 1.0))
        val = tanh(s * fade * 1.15)
        pcm.append(max(-32767, min(32767, round(val * 32767))))

    wav_path = PROJECT / '.render-cache' / 'soundtrack.wav'
    wav_path.parent.mkdir(exist_ok=True)
    import wave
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

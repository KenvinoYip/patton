#!/usr/bin/env python3
"""
Multi-Platform Playable Ad Packager for 85-tile-globe-drop-playable.
Bundles index.html + optimized inlined assets + platform-specific SDK adapters
into 6 standalone single-file HTML builds (< 2 MB each, zero external requests):
  - applovin   (MRAID 2.0/3.0)
  - google     (Google Ads ExitApi + ad.size meta)
  - ironsource (IronSource DAPI / MRAID)
  - mintegral  (Mintegral gameReady / gameStart / gameClose / install / gameEnd)
  - moloco     (Moloco / FbPlayableAd.onCTAClick)
  - unity      (Unity Ads MRAID)
"""

from __future__ import annotations

import base64
import io
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
DIST_DIR = ROOT / "dist"
PREFIX = "BubbleWordDrop_PL_85_TileGlobeDrop"

IOS_URL = "https://apps.apple.com/us/app/id6833274128"
ANDROID_URL = "https://play.google.com/store/apps/details?id=com.game.bubble.word.drop"

USED_IMAGES = [
    ("assets/bubble_frozen.png", "webp", (240, 240), 86),
    ("assets/fishpot1.png", "webp", (420, 420), 86),
    ("assets/MSSK-1793614052362.png", "webp", (420, 120), 86),
    ("assets/logo.png", "webp", (560, 560), 88),
    ("assets/cover_mandala.jpg", "jpeg", (360, 640), 82),
    ("assets/cover_heart.jpg", "jpeg", (360, 640), 82),
    ("assets/hand.png", "webp", (220, 220), 86),
]
for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    USED_IMAGES.append((f"assets/Letter_{ch}_Color.png", "webp", (128, 128), 85))
    USED_IMAGES.append((f"assets/Alphabet_{ch}_1.png", "webp", (112, 112), 85))

USED_AUDIO = [
    ("assets/bgm.m4a", None, "48k"),
    ("assets/tap.mp3", None, "56k"),
    ("assets/splash.mp3", None, "56k"),
    ("assets/bomb.mp3", None, "56k"),
    ("assets/cross.mp3", None, "56k"),
    ("assets/chain.mp3", None, "56k"),
    ("assets/rainbow.mp3", None, "56k"),
    ("assets/win.mp3", None, "56k"),
]


def encode_image(rel_path: str, fmt: str, max_size: tuple[int, int], quality: int) -> str:
    src = ROOT / rel_path
    im = Image.open(src)
    im.thumbnail(max_size, Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    if fmt == "jpeg":
        im.convert("RGB").save(buf, format="JPEG", quality=quality, optimize=True)
        mime = "image/jpeg"
    else:
        im.convert("RGBA").save(buf, format="WEBP", quality=quality, method=6)
        mime = "image/webp"
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def encode_audio(rel_path: str, max_dur: float | None, bitrate: str) -> str:
    import wave
    import struct
    src = ROOT / rel_path
    br_num = str(int(bitrate.rstrip("k")) * 1000)
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        in_for_aac = src
        if max_dur is not None:
            wav_full = td_path / "full.wav"
            wav_trim = td_path / "trim.wav"
            subprocess.run(
                ["/usr/bin/afconvert", "-f", "WAVE", "-d", "LEI16@24000", "-c", "1", str(src), str(wav_full)],
                check=True,
            )
            with wave.open(str(wav_full), "rb") as wf:
                sr = wf.getframerate()
                n_keep = min(wf.getnframes(), int(sr * max_dur))
                raw_pcm = bytearray(wf.readframes(n_keep))
            n_samp = len(raw_pcm) // 2
            fade_n = min(n_samp, int(sr * 1.5))
            samples = list(struct.unpack(f"<{n_samp}h", raw_pcm))
            for i in range(fade_n):
                idx = n_samp - fade_n + i
                samples[idx] = int(samples[idx] * (1.0 - i / fade_n))
            with wave.open(str(wav_trim), "wb") as wo:
                wo.setnchannels(1)
                wo.setsampwidth(2)
                wo.setframerate(sr)
                wo.writeframes(struct.pack(f"<{n_samp}h", *samples))
            in_for_aac = wav_trim

        m4a_out = td_path / "out.m4a"
        subprocess.run(
            ["/usr/bin/afconvert", "-f", "m4af", "-d", "aac@24000", "-c", "1", "-b", br_num, str(in_for_aac), str(m4a_out)],
            check=True,
        )
        raw = m4a_out.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:audio/mp4;base64,{b64}"


def make_sdk_snippet(platform: str) -> tuple[str, str]:
    """Returns (head_extra_html, sdk_script_js) for each ad network."""
    head_extra = ""
    if platform == "google":
        head_extra = '<meta name="ad.size" content="width=320,height=480">\n'

    common_store = f"""
  const IOS_LINK = {json.dumps(IOS_URL)};
  const ANDROID_LINK = {json.dumps(ANDROID_URL)};
  function getStoreUrl() {{
    const ua = (navigator.userAgent || '').toLowerCase();
    return /iphone|ipad|ipod|macintosh/i.test(ua) ? IOS_LINK : ANDROID_LINK;
  }}
  function bindMraidAudioAndVisibility() {{
    if (typeof mraid === 'undefined') return;
    const onReady = function() {{
      try {{ mraid.removeEventListener('ready', onReady); }} catch (_) {{}}
      try {{
        mraid.addEventListener('viewableChange', function(v) {{
          if (window.__PLAYABLE_SET_MUTED__) window.__PLAYABLE_SET_MUTED__(!v);
        }});
        mraid.addEventListener('audioVolumeChange', function(vol) {{
          if (window.__PLAYABLE_SET_MUTED__) window.__PLAYABLE_SET_MUTED__(!vol);
        }});
      }} catch (_) {{}}
    }};
    try {{
      if (mraid.getState && mraid.getState() === 'loading') mraid.addEventListener('ready', onReady);
      else onReady();
    }} catch (_) {{}}
  }}
"""

    if platform in ("applovin", "unity"):
        sdk_js = f"""
(function() {{
  window.source = {json.dumps("AppLovin" if platform == "applovin" else "Unity")};
  {common_store}
  bindMraidAudioAndVisibility();
  window.__PLAYABLE_SDK__ = {{
    platform: {json.dumps(platform)},
    onEnd: function() {{}},
    openStore: function() {{
      const url = getStoreUrl();
      if (typeof mraid !== 'undefined' && mraid.open) mraid.open(url);
      else window.open(url, '_blank');
    }}
  }};
}})();
"""
    elif platform == "google":
        sdk_js = f"""
(function() {{
  window.source = "Google";
  {common_store}
  bindMraidAudioAndVisibility();
  window.__PLAYABLE_SDK__ = {{
    platform: "google",
    onEnd: function() {{}},
    openStore: function() {{
      if (typeof ExitApi !== 'undefined' && ExitApi.exit) {{
        ExitApi.exit();
      }} else {{
        const url = getStoreUrl();
        if (typeof mraid !== 'undefined' && mraid.open) mraid.open(url);
        else window.open(url, '_blank');
      }}
    }}
  }};
}})();
"""
    elif platform == "ironsource":
        sdk_js = f"""
(function() {{
  window.source = "IronSource";
  {common_store}
  if (typeof dapi !== 'undefined') {{
    const onDapiReady = function() {{
      try {{ dapi.removeEventListener('ready', onDapiReady); }} catch (_) {{}}
      try {{
        dapi.addEventListener('viewableChange', function(e) {{
          if (window.__PLAYABLE_SET_MUTED__) window.__PLAYABLE_SET_MUTED__(!(e && e.isViewable));
        }});
        dapi.addEventListener('audioVolumeChange', function(vol) {{
          if (window.__PLAYABLE_SET_MUTED__) window.__PLAYABLE_SET_MUTED__(!vol);
        }});
      }} catch (_) {{}}
    }};
    try {{
      if (dapi.isReady && !dapi.isReady()) dapi.addEventListener('ready', onDapiReady);
      else onDapiReady();
    }} catch (_) {{}}
  }} else {{
    bindMraidAudioAndVisibility();
  }}
  window.__PLAYABLE_SDK__ = {{
    platform: "ironsource",
    onEnd: function() {{}},
    openStore: function() {{
      const url = getStoreUrl();
      if (typeof dapi !== 'undefined' && dapi.openStoreUrl) dapi.openStoreUrl();
      else if (typeof mraid !== 'undefined' && mraid.open) mraid.open(url);
      else window.open(url, '_blank');
    }}
  }};
}})();
"""
    elif platform == "mintegral":
        sdk_js = f"""
(function() {{
  window.source = "Mtg";
  {common_store}
  window.gameStart = function() {{
    if (window.__PLAYABLE_SET_MUTED__) window.__PLAYABLE_SET_MUTED__(false);
  }};
  window.gameClose = function() {{
    if (window.__PLAYABLE_SET_MUTED__) window.__PLAYABLE_SET_MUTED__(true);
  }};
  if (typeof window.gameReady === 'function') {{
    try {{ window.gameReady(); }} catch (_) {{}}
  }}
  window.__PLAYABLE_SDK__ = {{
    platform: "mintegral",
    onEnd: function() {{
      if (typeof window.gameEnd === 'function') {{
        try {{ window.gameEnd(); }} catch (_) {{}}
      }}
    }},
    openStore: function() {{
      if (typeof window.install === 'function') {{
        try {{ window.install(); }} catch (_) {{}}
      }} else {{
        window.open(getStoreUrl(), '_blank');
      }}
      if (typeof window.gameEnd === 'function') {{
        try {{ window.gameEnd(); }} catch (_) {{}}
      }}
    }}
  }};
}})();
"""
    elif platform == "moloco":
        sdk_js = f"""
(function() {{
  window.source = "Moloco";
  {common_store}
  bindMraidAudioAndVisibility();
  window.__PLAYABLE_SDK__ = {{
    platform: "moloco",
    onEnd: function() {{}},
    openStore: function() {{
      if (typeof FbPlayableAd !== 'undefined' && FbPlayableAd.onCTAClick) {{
        FbPlayableAd.onCTAClick();
      }} else {{
        const url = getStoreUrl();
        if (typeof mraid !== 'undefined' && mraid.open) mraid.open(url);
        else window.open(url, '_blank');
      }}
    }}
  }};
}})();
"""
    else:
        raise ValueError(f"Unknown platform: {platform}")

    return head_extra, sdk_js.strip()


def main():
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    html_src = (ROOT / "index.html").read_text(encoding="utf-8")

    print("1. Optimizing & encoding images...")
    inlined = {}
    img_bytes = 0
    for rel, fmt, max_sz, q in USED_IMAGES:
        uri = encode_image(rel, fmt, max_sz, q)
        inlined[rel] = uri
        img_bytes += len(uri)
    print(f"   Encoded {len(USED_IMAGES)} images -> {img_bytes / 1024:.1f} KB base64")

    print("2. Optimizing & encoding audio...")
    aud_bytes = 0
    for rel, max_dur, br in USED_AUDIO:
        uri = encode_audio(rel, max_dur, br)
        inlined[rel] = uri
        aud_bytes += len(uri)
    print(f"   Encoded {len(USED_AUDIO)} audio files -> {aud_bytes / 1024:.1f} KB base64")

    assets_script = f"<script>window.__INLINED_ASSETS__={json.dumps(inlined, separators=(',', ':'))};</script>"

    platforms = ["applovin", "google", "ironsource", "mintegral", "moloco", "unity"]
    print("3. Writing 6 single-file platform HTML builds...")
    for plat in platforms:
        head_extra, sdk_js = make_sdk_snippet(plat)
        out_html = html_src
        if head_extra:
            out_html = out_html.replace("<head>", "<head>\n" + head_extra, 1)
        sdk_tag = f"<script>{sdk_js}</script>\n{assets_script}\n<script>"
        out_html = out_html.replace("<script>", sdk_tag, 1)
        out_path = DIST_DIR / f"{PREFIX}_{plat}.html"
        out_path.write_text(out_html, encoding="utf-8")
        sz_mb = out_path.stat().st_size / (1024 * 1024)
        print(f"   ✓ {out_path.name:56s} {sz_mb:.2f} MB")


if __name__ == "__main__":
    main()

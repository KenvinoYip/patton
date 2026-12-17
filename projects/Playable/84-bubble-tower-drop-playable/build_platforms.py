#!/usr/bin/env python3
"""
Multi-Platform Playable Ad Packager for 84-bubble-tower-drop-playable.
Bundles index.html + optimized inlined WebP/JPEG images + inlined AAC audio bank
+ platform-specific SDK adapters into 6 standalone single-file HTML builds (< 1 MB each, zero external requests):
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
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
ASSETS_DIR = ROOT / "assets"
DIST_DIR = ROOT / "dist"
PREFIX = "BubbleWordDrop_PL_84_BubbleTowerDrop"

IOS_URL = "https://apps.apple.com/us/app/id6833274128"
ANDROID_URL = "https://play.google.com/store/apps/details?id=com.game.bubble.word.drop"

USED_IMAGES = [
    ("logo.png", "webp", (560, 560), 86),
    ("fishpot.png", "webp", (420, 420), 86),
    ("hand.png", "webp", (200, 200), 86),
    ("bubble.png", "webp", (160, 160), 86),
    ("card_tower.jpg", "jpeg", (340, 620), 82),
    ("card_mandala.jpg", "jpeg", (340, 620), 82),
    ("card_heart.jpg", "jpeg", (340, 620), 82),
]
for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    USED_IMAGES.append((f"letters/{ch}.png", "webp", (96, 96), 84))
    USED_IMAGES.append((f"letters_dim/{ch}.png", "webp", (72, 72), 84))


def encode_image(rel_key: str, fmt: str, max_size: tuple[int, int], quality: int) -> str:
    src = ASSETS_DIR / rel_key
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
      }} else if (typeof mraid !== 'undefined' && mraid.open) {{
        mraid.open(getStoreUrl());
      }} else {{
        window.open(getStoreUrl(), '_blank');
      }}
    }}
  }};
}})();
"""
    else:
        raise ValueError(f"Unknown platform: {platform}")
    return head_extra, sdk_js


def main() -> None:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    html_src = (ROOT / "index.html").read_text(encoding="utf-8")
    audio_bank_js = (ASSETS_DIR / "audio_bank.js").read_text(encoding="utf-8")

    inline_assets: dict[str, str] = {}
    for rel_key, fmt, max_sz, q in USED_IMAGES:
        inline_assets[rel_key] = encode_image(rel_key, fmt, max_sz, q)

    inline_assets_js = "window.__INLINE_ASSETS__ = " + json.dumps(inline_assets, separators=(",", ":")) + ";\n"

    # Replace external <script src="./assets/audio_bank.js"></script> with inlined assets + audio + SDK
    marker = '<script src="./assets/audio_bank.js"></script>'
    assert marker in html_src, f"Expected {marker} in index.html"

    platforms = ["applovin", "google", "ironsource", "mintegral", "moloco", "unity"]
    for plat in platforms:
        head_extra, sdk_js = make_sdk_snippet(plat)
        out_html = html_src
        if head_extra:
            out_html = out_html.replace("</head>", head_extra + "</head>", 1)
        injected = f"<script>\n{sdk_js}\n{inline_assets_js}\n{audio_bank_js}\n</script>"
        out_html = out_html.replace(marker, injected, 1)
        out_path = DIST_DIR / f"{PREFIX}_{plat}.html"
        out_path.write_text(out_html, encoding="utf-8")
        print(f"Built {out_path.name} ({out_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()

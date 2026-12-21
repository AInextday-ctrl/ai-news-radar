#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=============================================================================
OpenAI Official Blog & Research Dedicated Crawler (`openai.com`)
=============================================================================
Source: OpenAI (`openai.com/index/...`, `openai.com/business/...`, etc.)
Scope: Handles all openai.com official announcements, product launches,
       research posts, and customer stories across both Contentful CMS pages
       and Next.js MDX interactive launch pages:
       - Authentic headline (`<h1>` / `og:title`), clean English `author`
         (`OpenAI` — preventing Chinese `OpenAI 官方动态` leakage on EN pages),
         and ISO publication timestamp.
       - Single-pass `<article>` DOM traversal preserving inline `### `
         subheadings and exact `after_para` + `dom_order` chart/image anchors,
         with a hard stop at `Author` / `Footnotes` / `Keep reading` / `Related`
         sections so related-article cards never pollute `inline_images`.
       - Strips OpenAI UI artifacts (`(opens in a new window)`, `Share`, etc.)
         and small customer quote logos (`-quote-logo`).
       - Next.js RSC (`self.__next_f.push`) Vimeo/MP4 demo video extraction
         with automatic portrait (`9x16`) vs landscape (`16x9`) detection and
         exact `after_para` anchoring against extracted paragraphs/headings.
       - Cover photo localization to `public/images/openai_<hash>.jpg`.

Separation of Concerns:
- Completely isolated from all 15 locked crawlers (Reuters, Bloomberg, Fortune,
  WSJ, The Verge, NYT, Washington Post, Washington Sun, Financial Times, WIRED,
  MIT Technology Review, TechCrunch, Ars Technica, CNBC, THE DECODER).
=============================================================================
"""

from __future__ import annotations

import os
import re
import html
import json
import time
import hashlib
from typing import Dict, Any, List, Optional, Tuple
from .content_filters import detect_low_value_roundup_or_promo

try:
    from curl_cffi import requests as cffi_requests
    HAS_CURL_CFFI = True
except ImportError:
    cffi_requests = None
    HAS_CURL_CFFI = False

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    requests = None
    HAS_REQUESTS = False

try:
    from selectolax.lexbor import LexborHTMLParser
    HAS_SELECTOLAX = True
except ImportError:
    LexborHTMLParser = None
    HAS_SELECTOLAX = False


_OPENAI_CACHE: Dict[str, Dict[str, Any]] = {}
_DISK_CACHE_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "openai_cache.json",
)

DEFAULT_PROXIES = ["http://127.0.0.1:7890", "http://127.0.0.1:7897"]

STOP_SECTION_HEADINGS = {
    "author",
    "authors",
    "footnotes",
    "footnote",
    "keep reading",
    "related",
    "related articles",
    "related stories",
    "more from openai",
    "acknowledgments",
    "acknowledgements",
    "share",
}

NOISE_HEADING_EXACT = {
    "astra sol",
    "table of contents",
    "share",
    "copy link",
    "listen to article",
    "back to index",
    "loading",
    "loading...",
}

OPENAI_NOISE_PHRASES = [
    "keep reading",
    "all rights reserved",
    "sign up for",
    "subscribe to our",
    "copy link",
    "listen to article",
    "view all articles",
    "view all research",
    "cookies policy",
    "privacy policy",
    "terms of use",
]

BAD_IMAGE_TOKENS = (
    "-quote-logo",
    "quote-logo",
    "openai-logo",
    "site-logo",
    "brand-logo",
    "wordmark",
    "lockup",
    "avatar",
    "headshot",
    "favicon",
    "sprite",
    "pixel",
    "tracker",
    "1x1",
    "placeholder",
    "doubleclick",
    "googlesyndication",
)

AUDIO_ONLY_IFRAME_DOMAINS = (
    "simplecast.com",
    "open.spotify.com",
    "megaphone.fm",
    "omny.fm",
    "podcasts.apple.com",
    "soundcloud.com",
)


def is_openai_url(url: str) -> bool:
    """Returns True if URL belongs to OpenAI official site (`openai.com`)."""
    if not url or not isinstance(url, str):
        return False
    low = url.lower()
    return "://openai.com/" in low or "://www.openai.com/" in low


def _canonical_openai_key(url: str) -> str:
    return (url or "").split("?")[0].split("#")[0].strip().rstrip("/").lower()


def _get_proxies() -> Optional[Dict[str, str]]:
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        return None
    for env_key in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
        val = os.environ.get(env_key)
        if val:
            return {"http": val, "https": val}
    import socket
    for p in DEFAULT_PROXIES:
        try:
            host_port = p.replace("http://", "").replace("https://", "")
            host, port_s = host_port.split(":")
            s = socket.create_connection((host, int(port_s)), timeout=0.4)
            s.close()
            return {"http": p, "https": p}
        except Exception:
            continue
    return None


def _clean_text(text: str) -> str:
    if not text:
        return ""
    t = html.unescape(str(text))
    t = t.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "").replace("\u2060", "")
    # Strip OpenAI link accessibility suffix: `(opens in a new window)`
    t = re.sub(r"\s*\(opens in a new window\)", "", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r"([(“\"])\s+", r"\1", t)
    t = re.sub(r"\s+([)”])", r"\1", t)
    return t.strip()


def _clean_openai_title(title: str) -> str:
    t = _clean_text(re.sub(r"<[^>]+>", "", title or ""))
    t = re.sub(r"\s*[\|\-–—]\s*OpenAI\s*$", "", t, flags=re.I)
    return t.strip()


def _clean_openai_author(raw: str) -> str:
    t = _clean_text(raw or "")
    t = re.sub(r"^by\s+", "", t, flags=re.I).strip(" ,|·")
    if not t or any("\u4e00" <= c <= "\u9fff" for c in t):
        return "OpenAI"
    if t.lower() in ("openai", "openai team", "openai staff", "staff", "editors"):
        return "OpenAI"
    return t


def _is_stop_heading(h: str) -> bool:
    return _clean_text(h).lower().strip(": ") in STOP_SECTION_HEADINGS


def _is_noise_heading(h: str) -> bool:
    if not h:
        return True
    t = _clean_text(h)
    if len(t) < 4 or len(t) > 160:
        return True
    low = t.lower().strip(": ")
    if low in NOISE_HEADING_EXACT or low in STOP_SECTION_HEADINGS:
        return True
    if any(phrase in low for phrase in OPENAI_NOISE_PHRASES):
        return True
    return False


def _is_noise_paragraph(p: str) -> bool:
    if not p:
        return True
    t = _clean_text(p)
    if len(t) < 22:
        return True
    low = t.lower()
    if any(phrase in low for phrase in OPENAI_NOISE_PHRASES):
        return True
    return False


def _media_stem(url: str) -> str:
    if not url:
        return ""
    return html.unescape(url).split("?")[0].split("#")[0].strip().lower()


def _is_valid_openai_image(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    u = html.unescape(url.strip())
    if not u.startswith(("http://", "https://")):
        return False
    low = u.lower()
    if any(tok in low for tok in BAD_IMAGE_TOKENS):
        return False
    clean_path = low.split("?")[0].split("#")[0]
    if clean_path.endswith((".svg", ".ico", ".mp4", ".webm", ".mov", ".m4v", ".m3u8")):
        return False
    return True


def _load_disk_cache() -> None:
    if _OPENAI_CACHE:
        return
    try:
        if os.path.exists(_DISK_CACHE_FILE):
            with open(_DISK_CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    _OPENAI_CACHE.update(data)
    except Exception:
        pass


def _save_disk_cache() -> None:
    try:
        os.makedirs(os.path.dirname(_DISK_CACHE_FILE), exist_ok=True)
        tmp = _DISK_CACHE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_OPENAI_CACHE, f, ensure_ascii=False, indent=2)
        os.replace(tmp, _DISK_CACHE_FILE)
    except Exception:
        pass


def _localize_openai_image(img_url: str, proxies: Optional[Dict[str, str]] = None) -> str:
    """Downloads OpenAI cover image to `public/images/openai_<hash>.jpg`."""
    img_url = html.unescape((img_url or "").strip())
    if not _is_valid_openai_image(img_url):
        return img_url
    if "ainewsradar.xyz/images/" in img_url:
        return img_url
    try:
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        img_dir = os.path.join(root_dir, "public", "images")
        os.makedirs(img_dir, exist_ok=True)
        h = hashlib.md5(_media_stem(img_url).encode("utf-8")).hexdigest()[:16]
        fname = f"openai_{h}.jpg"
        fpath = os.path.join(img_dir, fname)
        public_url = f"https://ainewsradar.xyz/images/{fname}"
        if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
            return public_url

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Referer": "https://openai.com/",
            "Accept": "image/jpeg,image/png,image/webp,image/*;q=0.8,*/*;q=0.5",
        }
        content = None
        if HAS_CURL_CFFI:
            for _ in range(2):
                try:
                    r = cffi_requests.get(img_url, impersonate="chrome124", headers=headers, proxies=proxies, timeout=16)
                    if r.status_code == 200 and len(r.content) > 5000:
                        ct = r.headers.get("content-type", "").lower()
                        if "image/" in ct or r.content[:2] in (b"\xff\xd8", b"\x89P") or r.content[:4] == b"RIFF":
                            content = r.content
                            break
                except Exception:
                    pass
        if content is None and HAS_REQUESTS:
            try:
                r = requests.get(img_url, headers=headers, proxies=proxies, timeout=16)
                if r.status_code == 200 and len(r.content) > 5000:
                    ct = r.headers.get("content-type", "").lower()
                    if "image/" in ct or r.content[:2] in (b"\xff\xd8", b"\x89P") or r.content[:4] == b"RIFF":
                        content = r.content
            except Exception:
                pass
        if content:
            try:
                from io import BytesIO
                from PIL import Image
                im = Image.open(BytesIO(content))
                need_convert = (
                    len(content) > 1_200_000
                    or im.width > 1600
                    or (im.format or "").upper() not in ("JPEG", "JPG")
                )
                if need_convert:
                    if im.width > 1600:
                        ratio = 1600 / float(im.width)
                        im = im.resize((1600, max(1, int(im.height * ratio))), Image.LANCZOS)
                    if im.mode in ("RGBA", "P", "LA"):
                        im = im.convert("RGB")
                    buf = BytesIO()
                    im.save(buf, format="JPEG", quality=86, optimize=True)
                    content = buf.getvalue()
            except Exception:
                pass
            with open(fpath, "wb") as f:
                f.write(content)
            return public_url
    except Exception:
        pass
    return img_url


OPENAI_THEME_COLORS = {
    "theme1_blue": "#60A5FA",
    "theme2_blue": "#3B82F6",
    "theme3_blue": "#3B82F6",
    "theme4_blue": "#2563EB",
    "theme5_blue": "#1D4ED8",
    "theme1_yellow": "#FDE047",
    "theme2_yellow": "#FACC15",
    "theme3_yellow": "#EAB308",
    "theme4_yellow": "#CA8A04",
    "theme5_yellow": "#A16207",
    "theme1_green": "#34D399",
    "theme2_green": "#10B981",
    "theme3_green": "#059669",
    "theme1_purple": "#C084FC",
    "theme2_purple": "#A855F7",
    "theme3_purple": "#9333EA",
    "theme1_red": "#F87171",
    "theme2_red": "#EF4444",
    "theme1_gray": "#CBD5E1",
    "theme2_gray": "#94A3B8",
    "theme3_gray": "#94A3B8",
    "theme4_gray": "#64748B",
    "theme5_gray": "#64748B",
}

FALLBACK_SERIES_PALETTE = [
    "#3B82F6", "#FACC15", "#94A3B8", "#10B981", "#A855F7", "#F97316", "#64748B", "#38BDF8",
]


def _resolve_openai_color(token: str, model_name: str, idx: int) -> str:
    if isinstance(token, str):
        if token.startswith("#"):
            return token
        if token in OPENAI_THEME_COLORS:
            return OPENAI_THEME_COLORS[token]
    low = (model_name or "").lower()
    if "6.2 astra" in low or "astra for law" in low:
        return "#3B82F6"
    if "6 astra" in low:
        return "#1D4ED8"
    if "6.2 sol" in low:
        return "#FACC15"
    if "6.1 sol" in low:
        return "#CA8A04"
    if "gemini" in low:
        return "#10B981"
    if "claude" in low:
        return "#94A3B8"
    return FALLBACK_SERIES_PALETTE[idx % len(FALLBACK_SERIES_PALETTE)]


def _resolve_openai_marker(model_name: str, idx: int) -> str:
    low = (model_name or "").lower()
    if "astra" in low:
        return "*"
    if "sol" in low:
        return "o"
    if "gemini" in low:
        return "^"
    if "fable" in low:
        return "s"
    if "opus" in low:
        return "D"
    return ["o", "s", "^", "D", "P", "v"][idx % 6]


def _extract_encoding_axis(spec: Dict[str, Any], channel: str) -> Dict[str, Any]:
    enc = spec.get("encoding")
    if isinstance(enc, dict) and isinstance(enc.get(channel), dict):
        return enc[channel]
    for lay in (spec.get("layer") or []):
        if not isinstance(lay, dict):
            continue
        l_enc = lay.get("encoding")
        if isinstance(l_enc, dict) and isinstance(l_enc.get(channel), dict):
            return l_enc[channel]
        for sub in (lay.get("layer") or []):
            if isinstance(sub, dict):
                s_enc = sub.get("encoding")
                if isinstance(s_enc, dict) and isinstance(s_enc.get(channel), dict):
                    return s_enc[channel]
    return {}


def _render_openai_vegalite_chart(spec: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """
    Renders an OpenAI official Vega-Lite v6 `DotcomChartView` JSON spec into a
    crisp dark-theme high-DPI PNG saved to `public/images/openai_chart_<hash>.png`.
    Returns `(public_url, chart_title)` or `None` if rendering is unavailable.
    """
    if not isinstance(spec, dict):
        return None
    vals = (spec.get("data") or {}).get("values")
    if not isinstance(vals, list) or len(vals) < 2:
        return None

    raw_title = spec.get("title")
    title_txt = _clean_text(raw_title.get("text") if isinstance(raw_title, dict) else str(raw_title or ""))
    if not title_txt:
        return None

    try:
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        img_dir = os.path.join(root_dir, "public", "images")
        os.makedirs(img_dir, exist_ok=True)
        sig_payload = json.dumps({"t": title_txt, "v": vals}, sort_keys=True, ensure_ascii=False)
        h = hashlib.md5(sig_payload.encode("utf-8")).hexdigest()[:16]
        fname = f"openai_chart_{h}.png"
        fpath = os.path.join(img_dir, fname)
        public_url = f"https://ainewsradar.xyz/images/{fname}"
        if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
            return public_url, title_txt

        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.ticker import FuncFormatter

        x_enc = _extract_encoding_axis(spec, "x")
        y_enc = _extract_encoding_axis(spec, "y")
        c_enc = _extract_encoding_axis(spec, "color")

        x_field = x_enc.get("field")
        y_field = y_enc.get("field")
        c_field = c_enc.get("field") or ("model" if any("model" in r for r in vals if isinstance(r, dict)) else None)
        if not x_field or not y_field:
            return None

        # Determine chart type: bar vs quantitative scatter/line Pareto frontier
        marks_str = json.dumps(spec.get("layer") or spec.get("mark") or "").lower()
        is_bar = ('"type": "bar"' in marks_str or '"type":"bar"' in marks_str) or x_enc.get("type") in ("ordinal", "nominal")

        # Build color map from Vega-Lite color scale if present
        color_scale = (c_enc.get("scale") or {}) if isinstance(c_enc, dict) else {}
        c_dom = color_scale.get("domain") or []
        c_rng = color_scale.get("range") or []
        token_by_name = {d: r for d, r in zip(c_dom, c_rng) if isinstance(d, str)}

        fig, ax = plt.subplots(figsize=(8.6, 5.2), dpi=180)
        bg = "#0B0D12"
        fig.patch.set_facecolor(bg)
        ax.set_facecolor(bg)

        def _fmt_axis(enc_dict):
            ax_obj = enc_dict.get("axis") or {}
            fmt = str(ax_obj.get("format") or "")
            l_expr = str(ax_obj.get("labelExpr") or "")
            title_s = str(ax_obj.get("title") or enc_dict.get("title") or "")
            if "$" in fmt or "$" in l_expr or "cost" in title_s.lower():
                return FuncFormatter(lambda v, _: f"${v:,.0f}" if abs(v - round(v)) < 1e-6 else f"${v:,.2f}"), title_s
            if "%" in fmt or re.search(r"['\"][^'\"]*%['\"]", l_expr):
                return FuncFormatter(lambda v, _: f"{v * 100:.0f}%" if abs(v * 100 - round(v * 100)) < 1e-6 else f"{v * 100:.1f}%"), title_s
            return None, title_s

        if is_bar:
            sort_order = x_enc.get("sort")
            rows = [r for r in vals if isinstance(r, dict) and r.get(x_field) is not None and r.get(y_field) is not None]
            if isinstance(sort_order, list):
                rank = {k: i for i, k in enumerate(sort_order)}
                rows.sort(key=lambda r: rank.get(r.get(x_field), 999))
            labels = []
            heights = []
            colors = []
            for idx_r, r in enumerate(rows):
                raw_x = str(r.get(x_field))
                clean_x = re.sub(r"^\d+\|", "", raw_x).strip()
                prompt_s = str(r.get("prompt") or "").replace("\n", " ").strip()
                if prompt_s and prompt_s.lower() not in clean_x.lower():
                    clean_x = f"{clean_x}\n({prompt_s[:28]})"
                labels.append(clean_x)
                heights.append(float(r.get(y_field)))
                m_name = str(r.get(c_field) or clean_x)
                colors.append(_resolve_openai_color(token_by_name.get(m_name, ""), m_name, idx_r))

            xs = list(range(len(labels)))
            bars = ax.bar(xs, heights, width=0.58, color=colors, edgecolor="none", zorder=3)
            y_fmt, y_title = _fmt_axis(y_enc)
            is_pct_y = "%" in str((y_enc.get("axis") or {}).get("format") or "") or bool(re.search(r"['\"][^'\"]*%['\"]", str((y_enc.get("axis") or {}).get("labelExpr") or "")))
            for bar, val in zip(bars, heights):
                lbl = f"{val * 100:.1f}%" if is_pct_y else f"{val:.2f}"
                ax.text(bar.get_x() + bar.get_width() / 2.0, val + (max(heights) * 0.025 if heights else 0.01), lbl,
                        ha="center", va="bottom", color="#E2E8F0", fontsize=8.5, fontweight="bold")
            ax.set_xticks(xs)
            ax.set_xticklabels(labels, color="#CBD5E1", fontsize=8, rotation=24, ha="right")
            if y_fmt:
                ax.yaxis.set_major_formatter(y_fmt)
            if y_title:
                ax.set_ylabel(y_title, color="#94A3B8", fontsize=9.5, labelpad=8)
            y_dom = (y_enc.get("scale") or {}).get("domain")
            if isinstance(y_dom, list) and len(y_dom) == 2:
                ax.set_ylim(float(y_dom[0]), float(y_dom[1]) * 1.08)
        else:
            # Group points by series (model) in domain order
            series_map: Dict[str, List[Dict[str, Any]]] = {}
            for r in vals:
                if not isinstance(r, dict):
                    continue
                if r.get(x_field) is None or r.get(y_field) is None:
                    continue
                try:
                    float(r[x_field])
                    float(r[y_field])
                except Exception:
                    continue
                sname = str(r.get(c_field) or "Series") if c_field else "Series"
                series_map.setdefault(sname, []).append(r)

            if not series_map:
                plt.close(fig)
                return None

            ordered_names = [d for d in c_dom if d in series_map] + [k for k in series_map if k not in c_dom]
            for idx_s, sname in enumerate(ordered_names):
                pts = series_map[sname]
                pts.sort(key=lambda r: (float(r.get("order")) if r.get("order") is not None else float(r[x_field])))
                xs = [float(r[x_field]) for r in pts]
                ys = [float(r[y_field]) for r in pts]
                col = _resolve_openai_color(token_by_name.get(sname, ""), sname, idx_s)
                mk = _resolve_openai_marker(sname, idx_s)
                ms = 9.5 if mk == "*" else 6.2
                lw = 2.0 if "6.2" in sname else 1.4
                alpha = 0.96 if "6.2" in sname else 0.78
                if len(xs) >= 2:
                    ax.plot(xs, ys, color=col, linewidth=lw, alpha=alpha, zorder=4 if "6.2" in sname else 3)
                ax.scatter(xs, ys, color=col, marker=mk, s=ms * ms, label=sname, alpha=alpha, edgecolors="#0B0D12", linewidths=0.4, zorder=5 if "6.2" in sname else 4)

            x_fmt, x_title = _fmt_axis(x_enc)
            y_fmt, y_title = _fmt_axis(y_enc)
            if x_fmt:
                ax.xaxis.set_major_formatter(x_fmt)
            if y_fmt:
                ax.yaxis.set_major_formatter(y_fmt)
            if x_title:
                ax.set_xlabel(x_title, color="#94A3B8", fontsize=9.5, labelpad=8)
            if y_title:
                ax.set_ylabel(y_title, color="#94A3B8", fontsize=9.5, labelpad=8)
            x_dom = (x_enc.get("scale") or {}).get("domain")
            if isinstance(x_dom, list) and len(x_dom) == 2:
                ax.set_xlim(float(x_dom[0]) - (float(x_dom[1]) - float(x_dom[0])) * 0.03, float(x_dom[1]) * 1.03)
            x_ticks = (x_enc.get("axis") or {}).get("values")
            if isinstance(x_ticks, list) and len(x_ticks) >= 2:
                ax.set_xticks([float(v) for v in x_ticks])
            y_dom = (y_enc.get("scale") or {}).get("domain")
            if isinstance(y_dom, list) and len(y_dom) == 2:
                ax.set_ylim(float(y_dom[0]), float(y_dom[1]))
            y_ticks = (y_enc.get("axis") or {}).get("values")
            if isinstance(y_ticks, list) and len(y_ticks) >= 2:
                ax.set_yticks([float(v) for v in y_ticks])
            if len(ordered_names) > 1:
                leg = ax.legend(
                    loc="upper center",
                    bbox_to_anchor=(0.5, 1.15),
                    ncol=min(4, len(ordered_names)),
                    frameon=False,
                    fontsize=8.0,
                    labelcolor="#E2E8F0",
                    handletextpad=0.4,
                    columnspacing=1.1,
                )

        ax.grid(True, axis="y", color="#1E293B", linestyle="--", linewidth=0.7, alpha=0.85, zorder=1)
        ax.grid(True, axis="x", color="#1E293B", linestyle=":", linewidth=0.5, alpha=0.45, zorder=1)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("bottom", "left"):
            ax.spines[sp].set_color("#334155")
            ax.spines[sp].set_linewidth(0.8)
        ax.tick_params(colors="#94A3B8", labelsize=8.5, length=3)
        fig.suptitle(title_txt, x=0.05, y=0.96, ha="left", color="#F8FAFC", fontsize=12.5, fontweight="bold")
        plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.89])
        fig.savefig(fpath, dpi=180, facecolor=bg)
        plt.close(fig)
        if os.path.exists(fpath) and os.path.getsize(fpath) > 5000:
            return public_url, title_txt
    except Exception:
        pass
    return None


def _parse_rsc_flight_nodes(html_text: str) -> Dict[str, Any]:
    """
    Properly decodes Next.js App Router React Flight stream chunks, including
    length-prefixed `T<hex_len>,` UTF-8 records that omit trailing newlines
    before the next chunk ID (such as OpenAI `DotcomChartView` Vega-Lite specs).
    """
    chunks_raw = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html_text or "", re.S)
    if not chunks_raw:
        return {}
    decoded_parts: List[str] = []
    for c in chunks_raw:
        try:
            decoded_parts.append(json.loads('"' + c + '"'))
        except Exception:
            decoded_parts.append(c.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\"))
    decoded = "".join(decoded_parts)

    raw_b = decoded.encode("utf-8")
    i = 0
    n = len(raw_b)
    nodes: Dict[str, Any] = {}
    while i < n:
        colon = raw_b.find(b":", i)
        if colon == -1:
            break
        cid = raw_b[i:colon].decode("utf-8", "ignore").strip()
        pos = colon + 1
        if pos < n and raw_b[pos:pos + 1] == b"T":
            comma = raw_b.find(b",", pos)
            if comma == -1:
                break
            try:
                blen = int(raw_b[pos + 1:comma].decode("ascii"), 16)
            except Exception:
                i = comma + 1
                continue
            nodes[cid] = raw_b[comma + 1:comma + 1 + blen].decode("utf-8", "ignore")
            i = comma + 1 + blen
            continue
        nl = raw_b.find(b"\n", pos)
        end = nl if nl != -1 else n
        body = raw_b[pos:end].decode("utf-8", "ignore")
        if body.startswith(("[", "{")):
            try:
                nodes[cid] = json.loads(body)
            except Exception:
                pass
        i = end + 1
    return nodes


def _extract_rsc_flight_media(
    html_text: str,
    paragraphs: List[str],
    seen_stems: set,
    seen_vids: set,
    base_dom_seq: int = 500,
    include_images: bool = True,
    render_charts: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Parses the actual Next.js App Router React Flight chunk graph
    (`self.__next_f.push([1,"..."])`), locates the `<article>` root chunk, and
    walks every `$<hex>` / `$L<hex>` reference in **true DOM order** (stopping
    at `Author` / `Footnotes` / `Keep reading`).

    Extracts:
    - Embedded Vimeo/YouTube videos at exact `after_para` positions
    - Official Vega-Lite `DotcomChartView` benchmark charts rendered to PNGs at
      exact `after_para` positions
    - High-res MDX showcase visuals (`Workbooks`, `Slideshows`) capped at 2 per slot
    """
    if not html_text or not paragraphs:
        return [], []
    nodes = _parse_rsc_flight_nodes(html_text)
    if not nodes:
        return [], []

    # Locate the `<article>` React element root inside the Flight graph
    art_root = None

    def _find_article(obj: Any) -> None:
        nonlocal art_root
        if art_root is not None:
            return
        if isinstance(obj, list):
            if len(obj) >= 4 and obj[0] == "$" and obj[1] == "article":
                art_root = obj
                return
            for x in obj:
                _find_article(x)
        elif isinstance(obj, dict):
            for v in obj.values():
                _find_article(v)

    for val in nodes.values():
        _find_article(val)
        if art_root is not None:
            break

    if art_root is None:
        return [], []

    # Precompute normalized signatures for `paragraphs` so we track exact `cur_para_idx`
    def _norm_sig(s: str) -> str:
        t = _clean_text(s.lstrip("#").strip()).lower()
        t = re.sub(r"[^a-z0-9]+", " ", t).strip()
        return t

    para_sigs = [_norm_sig(p) for p in paragraphs]
    cur_para_idx = -1
    stopped = False
    dom_seq = base_dom_seq
    found_videos: List[Dict[str, Any]] = []
    found_images: List[Dict[str, Any]] = []
    slot_img_counts: Dict[int, int] = {}
    slot_chart_counts: Dict[int, int] = {}
    slot_vid_counts: Dict[int, int] = {}
    visited_refs = set()
    seen_chart_titles = set()

    def _advance_para(txt: str) -> None:
        nonlocal cur_para_idx, stopped
        clean_t = _clean_text(txt)
        if not clean_t:
            return
        if _is_stop_heading(clean_t):
            stopped = True
            return
        sig = _norm_sig(clean_t)
        if len(sig) < 4:
            return
        # Match forward (with small lookahead window) against `paragraphs` so `cur_para_idx`
        # stays locked monotonically to the exact paragraph in `paragraphs`.
        start_i = max(0, cur_para_idx + 1)
        end_i = min(len(para_sigs), start_i + 12)
        for cand_i in range(start_i, end_i):
            ps = para_sigs[cand_i]
            if not ps:
                continue
            if sig == ps or (len(sig) >= 24 and (sig[:36] in ps or ps[:36] in sig)):
                cur_para_idx = cand_i
                return

    def _extract_node_text(o: Any, d: int = 0) -> str:
        if d > 25 or o is None:
            return ""
        if isinstance(o, str):
            m = re.match(r"^\$L?([0-9a-f]+)$", o)
            if m:
                ref = m.group(1)
                if ref in nodes:
                    return _extract_node_text(nodes[ref], d + 1)
                return ""
            if o.startswith("$"):
                return ""
            return o
        if isinstance(o, list):
            if len(o) >= 4 and o[0] == "$" and isinstance(o[3], dict):
                return _extract_node_text(o[3].get("children"), d + 1)
            return "".join(_extract_node_text(x, d + 1) for x in o)
        if isinstance(o, dict):
            return _extract_node_text(o.get("children"), d + 1)
        return ""

    def _walk(obj: Any, depth: int = 0, portrait_ctx: bool = False) -> None:
        nonlocal dom_seq, stopped
        if stopped or depth > 140 or obj is None:
            return

        if isinstance(obj, str):
            m = re.match(r"^\$L?([0-9a-f]+)$", obj)
            if m:
                ref = m.group(1)
                if ref in nodes and ref not in visited_refs:
                    visited_refs.add(ref)
                    _walk(nodes[ref], depth + 1, portrait_ctx=portrait_ctx)
            return

        if isinstance(obj, dict):
            cls_str = str(obj.get("className") or "")
            is_port = portrait_ctx or ("aspect-9/16" in cls_str) or ("portrait-video" in cls_str)

            # Skip customer quote testimonial carousels & navigation/TOC/related widgets
            if "testimonials" in obj or "relatedPosts" in obj:
                return

            # Structured MDX heading component: `{"headlineTag":"h2"|"h3","headline":"..."}`
            if isinstance(obj.get("headline"), str) and obj.get("headlineTag") in ("h2", "h3", "h4"):
                _advance_para(obj["headline"])
                return

            # Official Vega-Lite v6 benchmark chart (`DotcomChartView`)
            if render_charts and isinstance(obj.get("vegaLiteSpec"), dict):
                spec = obj["vegaLiteSpec"]
                c_slot = max(0, cur_para_idx)
                raw_t = spec.get("title")
                t_key = _clean_text(raw_t.get("text") if isinstance(raw_t, dict) else str(raw_t or "")).lower()
                if t_key and t_key not in seen_chart_titles and slot_chart_counts.get(c_slot, 0) < 2:
                    rendered = _render_openai_vegalite_chart(spec)
                    if rendered:
                        c_url, c_title = rendered
                        seen_chart_titles.add(t_key)
                        slot_chart_counts[c_slot] = slot_chart_counts.get(c_slot, 0) + 1
                        dom_seq += 1
                        found_images.append({
                            "url": c_url,
                            "caption": f"{c_title} (OpenAI Benchmark Data)",
                            "caption_en": f"{c_title} (OpenAI Benchmark Data)",
                            "after_para": c_slot,
                            "dom_order": dom_seq,
                        })
                return

            # Embedded Vimeo / YouTube video component
            if isinstance(obj.get("videoEmbedUrl"), str):
                v_url = html.unescape(obj["videoEmbedUrl"].strip())
                low_u = v_url.lower()
                if "player.vimeo.com/video/" in low_u or "youtube.com/embed/" in low_u or "youtube-nocookie.com/embed/" in low_u:
                    m_vid = re.search(r"(?:vimeo\.com/video/|embed/)([A-Za-z0-9_-]+)", v_url)
                    vid_id = m_vid.group(1) if m_vid else None
                    dk = ("iframe", vid_id or v_url.split("?")[0].lower())
                    v_slot = max(-1, cur_para_idx)
                    # Cap large tabbed partner carousels to at most 3 videos per paragraph slot
                    if dk not in seen_vids and slot_vid_counts.get(v_slot, 0) < 3:
                        seen_vids.add(dk)
                        slot_vid_counts[v_slot] = slot_vid_counts.get(v_slot, 0) + 1
                        dom_seq += 1
                        alt_txt = _clean_text(str(obj.get("altText") or ""))
                        poster = html.unescape(str(obj.get("posterImageUrl") or "").strip())
                        v_obj: Dict[str, Any] = {
                            "url": v_url,
                            "provider": "iframe",
                            "after_para": v_slot,
                            "aspect": "9x16" if is_port else "16x9",
                            "dom_order": dom_seq,
                        }
                        if vid_id:
                            v_obj["video_id"] = vid_id
                        if alt_txt:
                            v_obj["title"] = alt_txt[:200]
                            v_obj["caption"] = alt_txt[:240]
                        if poster and _is_valid_openai_image(poster):
                            v_obj["poster"] = poster
                        found_videos.append(v_obj)
                return

            # Embedded MDX showcase image (`posterImage` or `image` with `src`)
            if include_images:
                for img_key in ("posterImage", "image"):
                    im_dict = obj.get(img_key)
                    if isinstance(im_dict, dict) and isinstance(im_dict.get("src"), str):
                        src = html.unescape(im_dict["src"].strip())
                        if _is_valid_openai_image(src):
                            w = int(im_dict.get("width") or 0) if str(im_dict.get("width") or "").isdigit() else 0
                            h = int(im_dict.get("height") or 0) if str(im_dict.get("height") or "").isdigit() else 0
                            if not (w and h and (w < 400 or h < 220)):
                                stem = _media_stem(src)
                                slot = max(0, cur_para_idx)
                                # Cap carousel dumps to at most 2 cleanest visuals per section slot
                                if stem and stem not in seen_stems and slot_img_counts.get(slot, 0) < 2:
                                    seen_stems.add(stem)
                                    slot_img_counts[slot] = slot_img_counts.get(slot, 0) + 1
                                    dom_seq += 1
                                    cap_txt = _clean_text(str(obj.get("alt") or im_dict.get("alt") or ""))
                                    im_obj: Dict[str, Any] = {
                                        "url": src,
                                        "after_para": slot,
                                        "dom_order": dom_seq,
                                    }
                                    if cap_txt and len(cap_txt) >= 5:
                                        im_obj["caption"] = cap_txt[:240]
                                        im_obj["caption_en"] = cap_txt[:240]
                                    found_images.append(im_obj)

            for k, v in obj.items():
                if k in ("tableOfContents", "toc", "relatedPosts", "footer", "keepReading", "testimonials", "posterImage"):
                    continue
                _walk(v, depth + 1, portrait_ctx=is_port)
            return

        if isinstance(obj, list):
            if len(obj) >= 4 and obj[0] == "$" and isinstance(obj[1], str) and isinstance(obj[3], dict):
                tag = obj[1]
                props = obj[3]
                cls_str = str(props.get("className") or "")
                is_port = portrait_ctx or ("aspect-9/16" in cls_str) or ("portrait-video" in cls_str)
                if tag in ("h2", "h3", "h4"):
                    txt = _extract_node_text(props.get("children"))
                    if txt:
                        _advance_para(txt)
                    return
                if tag == "p":
                    txt = _extract_node_text(props.get("children"))
                    if len(txt.strip()) >= 22:
                        _advance_para(txt)
                    return
                if tag in ("nav", "footer", "aside", "svg"):
                    return
                _walk(props, depth + 1, portrait_ctx=is_port)
                return
            for x in obj:
                _walk(x, depth + 1, portrait_ctx=portrait_ctx)

    _walk(art_root, depth=0, portrait_ctx=False)
    return found_images[:24], found_videos[:12]


def _parse_openai_html(html_text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "title": "",
        "summary": "",
        "author": "OpenAI",
        "published_at": None,
        "cover_image": None,
        "paragraphs": [],
        "subheadings": [],
        "inline_images": [],
        "inline_videos": [],
        "has_video": False,
        "video_url": None,
        "video_id": None,
        "video_provider": None,
        "video_aspect": "",
        "video_poster": None,
        "video_title": "",
        "raw_content_text": "",
    }
    if not html_text:
        return out

    m_og_t = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if m_og_t:
        out["title"] = _clean_openai_title(m_og_t.group(1))
    m_og_d = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if not m_og_d:
        m_og_d = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if m_og_d:
        out["summary"] = _clean_text(m_og_d.group(1))
    m_og_i = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if not m_og_i:
        m_og_i = re.search(r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if m_og_i:
        cand = html.unescape(m_og_i.group(1).strip())
        if _is_valid_openai_image(cand):
            out["cover_image"] = cand
    m_pub = re.search(r'<meta[^>]+property=["\']article:published_time["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
    if m_pub:
        out["published_at"] = m_pub.group(1).strip()

    # Check JSON-LD for published date / headline if present
    for m_ld in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html_text, re.S | re.I):
        try:
            ld = json.loads(m_ld.group(1).strip())
            if isinstance(ld, list):
                ld = next((x for x in ld if isinstance(x, dict)), None)
            if isinstance(ld, dict):
                if not out["published_at"] and ld.get("datePublished"):
                    out["published_at"] = str(ld["datePublished"]).strip()
                if not out["title"] and ld.get("headline"):
                    out["title"] = _clean_openai_title(str(ld["headline"]))
        except Exception:
            pass

    if not (HAS_SELECTOLAX and LexborHTMLParser is not None):
        return out

    tree = LexborHTMLParser(html_text)
    h1 = tree.css_first("article h1") or tree.css_first("main h1") or tree.css_first("h1")
    if h1:
        h1_txt = _clean_openai_title(h1.text(separator=" "))
        has_spaced_anim = bool(re.search(r"\b[a-z]\s+[a-z]\s+[a-z]\s+[a-z]\b", h1_txt)) or ("→" in h1_txt and out.get("title") and "→" not in str(out["title"]))
        if len(h1_txt) >= 6 and (not out["title"] or not has_spaced_anim):
            out["title"] = h1_txt

    if not out["published_at"]:
        t_el = tree.css_first("article time[datetime]") or tree.css_first("time[datetime]")
        if t_el and t_el.attributes.get("datetime"):
            out["published_at"] = t_el.attributes["datetime"].strip()

    body = tree.css_first("article") or tree.css_first("main")
    if not body:
        return out

    # Decompose UI chrome, navigation, and hidden accessibility widgets inside body
    for sel in (
        "script", "style", "noscript", "nav", "footer", "aside", "button", "svg",
        "[aria-label*='Share']", "[class*='keep-reading']", "[class*='related']",
        ".sr-only", ".screen-reader-text",
    ):
        for n in body.css(sel):
            n.decompose()

    paragraphs: List[str] = []
    subheadings: List[str] = []
    inline_images: List[Dict[str, Any]] = []
    inline_videos: List[Dict[str, Any]] = []
    seen_p = set()
    seen_stems = set()
    seen_vids = set()
    dom_seq = 0
    if out["cover_image"]:
        seen_stems.add(_media_stem(out["cover_image"]))

    def _add_img(img_el, cap_txt: str = "") -> None:
        nonlocal dom_seq
        src = html.unescape((img_el.attributes.get("data-src") or img_el.attributes.get("src") or "").strip())
        if src.startswith("//"):
            src = "https:" + src
        if not _is_valid_openai_image(src):
            return
        stem = _media_stem(src)
        if not stem or stem in seen_stems:
            return
        seen_stems.add(stem)
        dom_seq += 1
        final_cap = _clean_text(cap_txt or img_el.attributes.get("alt") or "")
        obj: Dict[str, Any] = {
            "url": src,
            "after_para": max(-1, len(paragraphs) - 1),
            "dom_order": dom_seq,
        }
        if final_cap and len(final_cap) >= 5:
            obj["caption"] = final_cap[:240]
            obj["caption_en"] = final_cap[:240]
        inline_images.append(obj)

    def _add_vid(v_url: str, provider: str, vid_id: Optional[str] = None, v_title: str = "", aspect: str = "16x9", poster: str = "") -> None:
        nonlocal dom_seq
        u = html.unescape((v_url or "").strip())
        if not u.startswith(("http://", "https://")):
            return
        low = u.lower()
        if any(aud in low for aud in AUDIO_ONLY_IFRAME_DOMAINS):
            return
        dedup_k = (provider, vid_id or u.split("?")[0].lower())
        if dedup_k in seen_vids:
            return
        seen_vids.add(dedup_k)
        dom_seq += 1
        v_obj: Dict[str, Any] = {
            "url": u,
            "provider": provider,
            "after_para": max(-1, len(paragraphs) - 1),
            "aspect": aspect or "16x9",
            "dom_order": dom_seq,
        }
        if vid_id:
            v_obj["video_id"] = vid_id
        ct = _clean_text(v_title)
        if ct:
            v_obj["title"] = ct[:200]
            v_obj["caption"] = ct[:240]
        if poster and _is_valid_openai_image(poster):
            v_obj["poster"] = poster
        inline_videos.append(v_obj)

    # Single-pass DOM walk with hard stop at Author / Footnotes / Keep reading
    for node in body.css("h2, h3, figure, img, video, iframe, p, blockquote, li"):
        tag = (node.tag or "").lower()

        if tag in ("h2", "h3"):
            h_txt = _clean_text(node.text(separator=" "))
            if _is_stop_heading(h_txt):
                break
            if not _is_noise_heading(h_txt):
                subheadings.append(h_txt)
                h_key = f"h:{h_txt.lower()}"
                if h_key not in seen_p:
                    seen_p.add(h_key)
                    paragraphs.append(f"### {h_txt}")
            continue

        if tag == "figure":
            cap_el = node.css_first("figcaption")
            cap_txt = _clean_text(cap_el.text(separator=" ") if cap_el else "")
            vid_el = node.css_first("video")
            if vid_el:
                v_src = (vid_el.attributes.get("src") or "").strip()
                if not v_src:
                    s_el = vid_el.css_first("source")
                    if s_el:
                        v_src = (s_el.attributes.get("src") or "").strip()
                if v_src:
                    _add_vid(v_src, "mp4", v_title=cap_txt, poster=(vid_el.attributes.get("poster") or "").strip())
                    continue
            img_el = node.css_first("img")
            if img_el:
                _add_img(img_el, cap_txt=cap_txt)
            continue

        if tag == "img":
            # Avoid duplicating images already handled via parent <figure>
            p_anc = node.parent
            in_fig = False
            while p_anc is not None and p_anc != body:
                if (p_anc.tag or "").lower() == "figure":
                    in_fig = True
                    break
                p_anc = p_anc.parent
            if not in_fig:
                _add_img(node)
            continue

        if tag == "video":
            v_src = (node.attributes.get("src") or "").strip()
            if not v_src:
                s_el = node.css_first("source")
                if s_el:
                    v_src = (s_el.attributes.get("src") or "").strip()
            if v_src:
                _add_vid(v_src, "mp4", poster=(node.attributes.get("poster") or "").strip())
            continue

        if tag == "iframe":
            src = html.unescape((node.attributes.get("src") or node.attributes.get("data-src") or "").strip())
            low = src.lower()
            v_title = (node.attributes.get("title") or "").strip()
            if "youtube.com/embed/" in low or "youtube-nocookie.com/embed/" in low:
                m_yt = re.search(r"embed/([A-Za-z0-9_-]{8,15})", src)
                _add_vid(src, "iframe", vid_id=(m_yt.group(1) if m_yt else None), v_title=v_title)
            elif "player.vimeo.com/video/" in low:
                m_vm = re.search(r"player\.vimeo\.com/video/(\d+)", src, re.I)
                _add_vid(src, "iframe", vid_id=(m_vm.group(1) if m_vm else None), v_title=v_title)
            continue

        if tag in ("p", "li", "blockquote"):
            # Skip paragraphs nested inside <figure> / <figcaption>
            p_anc = node.parent
            in_fig = False
            while p_anc is not None and p_anc != body:
                if (p_anc.tag or "").lower() in ("figure", "figcaption"):
                    in_fig = True
                    break
                p_anc = p_anc.parent
            if in_fig:
                continue
            txt = _clean_text(node.text(separator=" "))
            if not txt:
                continue
            if tag == "li" and len(txt) < 35:
                continue
            if _is_noise_paragraph(txt):
                continue
            key = txt.lower()[:120]
            if key not in seen_p:
                seen_p.add(key)
                paragraphs.append(txt)

    # Supplement with Next.js React Flight Tree media in 100% exact DOM order
    rsc_imgs, rsc_vids = _extract_rsc_flight_media(
        html_text,
        paragraphs,
        seen_stems=seen_stems,
        seen_vids=seen_vids,
        base_dom_seq=dom_seq + 10,
        include_images=(len(inline_images) == 0),
    )
    inline_images.extend(rsc_imgs)
    inline_videos.extend(rsc_vids)

    out["paragraphs"] = paragraphs
    out["subheadings"] = subheadings
    out["inline_images"] = inline_images[:30]
    out["inline_videos"] = inline_videos[:12]
    out["raw_content_text"] = "\n\n".join(paragraphs)

    if inline_videos:
        first_v = inline_videos[0]
        out["has_video"] = True
        out["video_url"] = first_v["url"]
        out["video_id"] = first_v.get("video_id")
        out["video_provider"] = first_v.get("provider") or "iframe"
        out["video_aspect"] = first_v.get("aspect") or "16x9"
        out["video_poster"] = first_v.get("poster")
        out["video_title"] = first_v.get("title") or first_v.get("caption") or ""

    return out


def _fetch_openai_html(url: str, proxies: Optional[Dict[str, str]] = None) -> Tuple[Optional[str], str]:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if HAS_CURL_CFFI:
        for imp in ("chrome124", "safari17_2_ios", "chrome124"):
            try:
                r = cffi_requests.get(url, impersonate=imp, headers=headers, proxies=proxies, timeout=16)
                if r.status_code == 200 and len(r.text) > 12000 and ("<article" in r.text or "<h1" in r.text):
                    return r.text, f"openai_html_{imp}"
            except Exception:
                pass
            time.sleep(0.8)
    if HAS_REQUESTS:
        try:
            r = requests.get(url, headers=headers, proxies=proxies, timeout=16)
            if r.status_code == 200 and len(r.text) > 12000:
                return r.text, "openai_html_requests"
        except Exception:
            pass
    return None, "failed"


def crawl_openai(
    url: str,
    title: str = "",
    html_text: Optional[str] = None,
    localize_cover: bool = True,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """Main isolated entrypoint for OpenAI official blog (`openai.com`)."""
    result: Dict[str, Any] = {
        "url": url,
        "status": "failed",
        "domain": "openai.com",
        "source": "OpenAI",
        "title": _clean_openai_title(title) if title else "",
        "summary": "",
        "author": "OpenAI",
        "published_at": None,
        "cover_image": None,
        "image_url": None,
        "inline_images": [],
        "inline_videos": [],
        "lead_paragraph": "",
        "paragraphs": [],
        "full_text": "",
        "article_content": "",
        "article_content_en": "",
        "subheadings": [],
        "key_metrics": [],
        "quotes": [],
        "paras_count": 0,
        "is_substantive": False,
        "is_paywalled": False,
        "has_video": False,
        "video_url": None,
        "video_id": None,
        "video_provider": None,
        "video_aspect": "",
        "video_poster": None,
        "video_title": "",
        "is_filtered_out": False,
        "filter_reason": "",
        "extraction_tier": "failed",
    }

    if not url or not is_openai_url(url):
        return result

    pre_flagged, pre_reason = detect_low_value_roundup_or_promo(title=title, url=url)
    if pre_flagged:
        result["status"] = "filtered_promo_or_roundup"
        result["is_filtered_out"] = True
        result["filter_reason"] = pre_reason
        return result

    cache_key = _canonical_openai_key(url)
    if use_cache and html_text is None:
        _load_disk_cache()
        cached = _OPENAI_CACHE.get(cache_key)
        if isinstance(cached, dict) and cached.get("is_substantive") and len(cached.get("full_text", "")) >= 300:
            merged = dict(result)
            merged.update(cached)
            merged["url"] = url
            return merged

    proxies = _get_proxies() if html_text is None else None
    raw_html = html_text
    tier = "openai_injected_html"
    if raw_html is None:
        raw_html, tier = _fetch_openai_html(url, proxies=proxies)

    if not raw_html:
        return result

    parsed = _parse_openai_html(raw_html)
    if not parsed:
        return result

    post_flagged, post_reason = detect_low_value_roundup_or_promo(
        title=parsed.get("title") or title,
        url=url,
        body=parsed.get("raw_content_text") or "",
        summary=parsed.get("summary") or "",
    )
    if post_flagged:
        result["status"] = "filtered_promo_or_roundup"
        result["is_filtered_out"] = True
        result["filter_reason"] = post_reason
        return result

    cover = parsed.get("cover_image")
    inlines = list(parsed.get("inline_images") or [])
    if cover and not _is_valid_openai_image(cover):
        cover = None
    if not cover and inlines:
        first_cand = inlines[0]["url"] if isinstance(inlines[0], dict) else str(inlines[0])
        if _is_valid_openai_image(first_cand):
            cover = first_cand
    if cover:
        c_stem = _media_stem(cover)
        inlines = [
            e for e in inlines
            if _media_stem(e["url"] if isinstance(e, dict) else str(e)) != c_stem
        ]
        if localize_cover and html_text is None:
            cover = _localize_openai_image(cover, proxies=proxies)

    paras = parsed.get("paragraphs") or []
    full_text = "\n\n".join(paras).strip()

    if parsed.get("title"):
        result["title"] = parsed["title"]
    if parsed.get("summary"):
        result["summary"] = parsed["summary"]
    result["author"] = _clean_openai_author(parsed.get("author") or "OpenAI")
    if parsed.get("published_at"):
        result["published_at"] = parsed["published_at"]
    if cover:
        result["cover_image"] = cover
        result["image_url"] = cover
    result["inline_images"] = inlines
    result["inline_videos"] = list(parsed.get("inline_videos") or [])
    if parsed.get("subheadings"):
        result["subheadings"] = parsed["subheadings"]
    if parsed.get("has_video") and parsed.get("video_url"):
        result["has_video"] = True
        result["video_url"] = parsed["video_url"]
        result["video_id"] = parsed.get("video_id")
        result["video_provider"] = parsed.get("video_provider") or "iframe"
        for vk in ("video_aspect", "video_poster", "video_title"):
            if parsed.get(vk):
                result[vk] = parsed[vk]

    result["paragraphs"] = paras
    result["paras_count"] = len(paras)
    result["lead_paragraph"] = paras[0] if paras else ""
    result["full_text"] = full_text
    result["article_content"] = full_text
    result["article_content_en"] = full_text
    result["extraction_tier"] = tier

    if len(paras) >= 2 and len(full_text) >= 400:
        result["status"] = "success"
        result["is_substantive"] = True
        result["is_paywalled"] = False
        if use_cache and html_text is None:
            _load_disk_cache()
            _OPENAI_CACHE[cache_key] = dict(result)
            _save_disk_cache()
    elif result["title"] or cover:
        result["status"] = "metadata_only"

    return result

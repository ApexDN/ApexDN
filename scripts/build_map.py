"""Builds map.svg: an animated map of your public repos, with your avatar in the centre.
Runs inside GitHub Actions (daily). Uses only the Python standard library."""
import base64, json, math, os, sys, urllib.request
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GH_USER", "ApexDN")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
MAX_PROJECTS = 8
EXCLUDE = {USERNAME.lower(), ".github"}  # the profile repo itself
W, H, CX, CY = 900, 340, 450, 170
RX, RY = 330, 105


def get(url, raw=False):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-map"})
    if TOKEN and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    return data if raw else json.loads(data)


def fetch_repos():
    repos = get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=pushed&type=owner")
    repos = [r for r in repos if not r["fork"] and not r["archived"] and r["name"].lower() not in EXCLUDE]
    repos.sort(key=lambda r: r["pushed_at"], reverse=True)
    return [r["name"] for r in repos[:MAX_PROJECTS]]


def fetch_avatar():
    try:
        user = get(f"https://api.github.com/users/{USERNAME}")
        img = get(user["avatar_url"] + ("&" if "?" in user["avatar_url"] else "?") + "s=160", raw=True)
        return base64.b64encode(img).decode()
    except Exception as e:
        print("avatar failed:", e)
        return None


def short(name, n=16):
    return name if len(name) <= n else name[: n - 1] + "…"


def build(names, avatar_b64):
    # positions around an ellipse
    pts = []
    n = len(names)
    for i, name in enumerate(names):
        a = math.radians(-90 + 360 * (i + 0.5) / n)
        pts.append((name, round(CX + RX * math.cos(a)), round(CY + RY * math.sin(a))))

    if avatar_b64:
        center = (f'<image href="data:image/jpeg;base64,{avatar_b64}" x="{CX-40}" y="{CY-40}" width="80" height="80" '
                  f'clip-path="url(#avClip)" preserveAspectRatio="xMidYMid slice"/>')
    else:
        center = (f'<circle cx="{CX}" cy="{CY}" r="40" fill="#fff3b0"/><text x="{CX}" y="{CY+9}" text-anchor="middle" '
                  f'fill="#0a1f44" font-size="28" font-weight="700" font-family="monospace">{escape(USERNAME[:1].upper())}</text>')

    # deterministic star field
    stars = ""
    seed = 7
    for i in range(40):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = 15 + seed % 870
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = 12 + seed % 316
        r = (1, 1.4, 1.8)[i % 3]
        stars += f'<circle class="star" cx="{x}" cy="{y}" r="{r}" style="animation-delay:{(i*0.37)%4:.1f}s;animation-duration:{2.5+(i*0.31)%2.5:.1f}s"/>'

    lines = "".join(f'<line class="line" x1="{CX}" y1="{CY}" x2="{x}" y2="{y}"/>' for _, x, y in pts)
    dots = "".join(
        f'<circle class="node" r="3"><animateMotion dur="{3.5+i*0.7:.1f}s" repeatCount="indefinite" path="M{CX},{CY} L{x},{y}"/></circle>'
        f'<circle class="node" r="2" opacity="0.6"><animateMotion dur="{4+i*0.6:.1f}s" begin="-2s" repeatCount="indefinite" path="M{x},{y} L{CX},{CY}"/></circle>'
        for i, (_, x, y) in enumerate(pts))

    nodes = ""
    for i, (name, x, y) in enumerate(pts):
        d = i * 0.6
        ly = y + 30 if y >= CY - 10 else y + 30
        nodes += f'''
  <g transform="translate({x},{y})">
    <circle class="ring" r="7" style="animation-delay:{d}s"/>
    <circle r="16" fill="none" stroke="#fff3b0" stroke-opacity="0.35" stroke-dasharray="3 5">
      <animateTransform attributeName="transform" type="rotate" from="0" to="{360 if i%2==0 else -360}" dur="{8+i}s" repeatCount="indefinite"/>
    </circle>
    <g><circle cx="16" r="2.2" class="node"/>
      <animateTransform attributeName="transform" type="rotate" from="0" to="{-360 if i%2==0 else 360}" dur="{5+i*0.5}s" repeatCount="indefinite"/>
    </g>
    <circle class="node" r="7"><animate attributeName="r" values="7;8.5;7" dur="2.5s" begin="{d}s" repeatCount="indefinite"/></circle>
  </g>
  <text class="label" x="{x}" y="{ly}">{escape(short(name))}</text>'''

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="Map of {escape(USERNAME)}'s projects">
  <defs>
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fff3b0" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="#fff3b0" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="avClip"><circle cx="{CX}" cy="{CY}" r="40"/></clipPath>
  </defs>
  <style>
    .bg {{ fill: #0a1f44; }}
    .line {{ stroke: #fff3b0; stroke-opacity: 0.45; stroke-width: 1.5; stroke-dasharray: 5 7; animation: flow 2.5s linear infinite; }}
    .node {{ fill: #fff3b0; }}
    .ring {{ fill: none; stroke: #fff3b0; stroke-width: 1.5; transform-box: fill-box; transform-origin: center; animation: pulse 3s ease-out infinite; }}
    .label {{ fill: #fff3b0; font-family: 'Fira Code', Consolas, Menlo, monospace; font-size: 14px; text-anchor: middle; }}
    .star {{ fill: #fff3b0; opacity: 0.1; animation: twinkle 4s ease-in-out infinite; }}
    .glow {{ transform-box: fill-box; transform-origin: center; animation: breathe 4s ease-in-out infinite; }}
    @keyframes flow {{ to {{ stroke-dashoffset: -24; }} }}
    @keyframes pulse {{ 0% {{ transform: scale(1); opacity: 0.7; }} 100% {{ transform: scale(3.2); opacity: 0; }} }}
    @keyframes twinkle {{ 0%,100% {{ opacity: 0.08; }} 50% {{ opacity: 0.7; }} }}
    @keyframes breathe {{ 0%,100% {{ transform: scale(0.9); opacity: 0.7; }} 50% {{ transform: scale(1.15); opacity: 1; }} }}
  </style>

  <rect class="bg" width="{W}" height="{H}" rx="14"/>
  {stars}
  {lines}
  {dots}
  {nodes}

  <circle class="glow" cx="{CX}" cy="{CY}" r="95" fill="url(#glow)"/>
  <circle class="ring" cx="{CX}" cy="{CY}" r="42"/>
  <circle class="ring" cx="{CX}" cy="{CY}" r="42" style="animation-delay:1.5s"/>
  <circle cx="{CX}" cy="{CY}" r="56" fill="none" stroke="#fff3b0" stroke-opacity="0.5" stroke-dasharray="4 8">
    <animateTransform attributeName="transform" type="rotate" from="0 {CX} {CY}" to="360 {CX} {CY}" dur="18s" repeatCount="indefinite"/>
  </circle>
  <circle cx="{CX}" cy="{CY}" r="70" fill="none" stroke="#fff3b0" stroke-opacity="0.25" stroke-dasharray="2 10">
    <animateTransform attributeName="transform" type="rotate" from="360 {CX} {CY}" to="0 {CX} {CY}" dur="28s" repeatCount="indefinite"/>
  </circle>
  <g>
    <circle cx="{CX+70}" cy="{CY}" r="3" class="node"/>
    <animateTransform attributeName="transform" type="rotate" from="0 {CX} {CY}" to="360 {CX} {CY}" dur="10s" repeatCount="indefinite"/>
  </g>
  {center}
  <circle cx="{CX}" cy="{CY}" r="40" fill="none" stroke="#fff3b0" stroke-width="3"/>
</svg>
'''


if __name__ == "__main__":
    if "--demo" in sys.argv:
        names, avatar = ["gestureboard", "scent-discovery", "Full-Stack", "RepLog-API", "CollabBoard", "studymate_ai", "a-very-long-repository-name"], None
    else:
        names, avatar = fetch_repos(), fetch_avatar()
    out = sys.argv[-1] if sys.argv[-1].endswith(".svg") else "map.svg"
    with open(out, "w", encoding="utf-8") as f:
        f.write(build(names, avatar))
    print(f"wrote {out} with {len(names)} projects: {names}")

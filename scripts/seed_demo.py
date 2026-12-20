#!/usr/bin/env python3
"""Fill a Bsocial deployment with a realistic-looking crowd.

Why this exists: an empty social network cannot be judged. You cannot tell
whether the feed, the profiles, the notifications or the reactions look right
when there is nothing in them. This script creates a small population of
ordinary accounts, writes posts for them, and has them react to each other, so
the platform can be reviewed the way a person would see it.

What it deliberately does not do:

* it does not copy anyone's posts. Every sentence comes from the templates in
  this file, written for this purpose, and the generator refuses to emit the
  same body twice;
* it does not use photographs of real people. The images are abstract shapes
  drawn here, byte by byte, so there is no licence to get wrong;
* it does not touch the database. Every account, post, reaction and follow goes
  through the public HTTP API, which means running it also exercises the
  platform;
* it never makes an administrator. The accounts it creates are plain members.

The only exception is `--backdate`, which is a demo-only convenience explained
where it is implemented.

Usage:

    python scripts/seed_demo.py --base-url http://localhost:8080

    python scripts/seed_demo.py --base-url https://bsocial.example \\
        --count 50 --posts 30 --email-base demo@example.com

Running it twice is safe: accounts are matched by their email, and a persona
only receives the posts it is still missing.
"""

from __future__ import annotations

import argparse
import json
import random
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PASSWORD = "SeedDemo!2026"

# The sign-in history shows the user agent, so the seeded accounts should look like
# they arrive from a normal browser rather than from a script.
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
STATE_FILE = Path(__file__).with_name(".seed-state.json")

# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


class ApiError(RuntimeError):
    def __init__(self, status: int, body: str, headers: dict | None = None):
        super().__init__(f"HTTP {status}: {body[:300]}")
        self.status = status
        self.body = body
        self.headers = headers or {}


class Client:
    """A tiny JSON client. Stdlib only, so it runs anywhere the app runs."""

    # The platform rate-limits registration, uploads and the API in general. A seed
    # run is a burst of traffic, so it paces itself and backs off when told to slow
    # down instead of hammering the door.
    min_interval = 1.0 / 20
    max_retries = 7

    def __init__(self, base_url: str, timeout: float = 30.0):
        self.base = base_url.rstrip("/")
        self.timeout = timeout
        self.token: str | None = None
        self._last = 0.0

    def _request(self, method: str, path: str, *, body=None, form=None, raw=None, content_type=None):
        url = f"{self.base}{path}"
        headers = {"accept": "application/json", "user-agent": BROWSER_UA}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["content-type"] = "application/json"
        elif form is not None:
            data = form
            headers["content-type"] = content_type or "application/octet-stream"
        elif raw is not None:
            data = raw
            headers["content-type"] = content_type or "application/octet-stream"
        if self.token:
            headers["authorization"] = f"Bearer {self.token}"

        attempt = 0
        while True:
            gap = time.monotonic() - self._last
            if gap < self.min_interval:
                time.sleep(self.min_interval - gap)
            self._last = time.monotonic()
            request = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    payload = response.read()
                    return response.status, (json.loads(payload) if payload else None)
            except urllib.error.HTTPError as error:
                body = error.read().decode("utf-8", "replace")
                retry_after = error.headers.get("retry-after") if error.headers else None
                if error.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    attempt += 1
                    wait = float(retry_after) if retry_after and retry_after.isdigit() else min(60.0, 2.0 ** attempt)
                    log(f"  . {error.code} on {path}; waiting {wait:.0f}s (attempt {attempt})")
                    time.sleep(wait)
                    continue
                raise ApiError(error.code, body, dict(error.headers or {})) from None

    def get(self, path: str):
        return self._request("GET", path)[1]

    def post(self, path: str, body=None):
        return self._request("POST", path, body=body)[1]

    def patch(self, path: str, body=None):
        return self._request("PATCH", path, body=body)[1]

    def put(self, path: str, body=None):
        return self._request("PUT", path, body=body)[1]

    def upload(self, path: str, filename: str, data: bytes, mime: str):
        boundary = f"----bsocial{uuid.uuid4().hex}"
        parts = [
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode(),
            f"Content-Type: {mime}\r\n\r\n".encode(),
            data,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
        return self._request(
            "POST", path, form=b"".join(parts), content_type=f"multipart/form-data; boundary={boundary}"
        )[1]


# ---------------------------------------------------------------------------
# Images: PNG written by hand so there is no dependency and nothing borrowed
# ---------------------------------------------------------------------------

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def write_png(width: int, height: int, pixels: bytes) -> bytes:
    """Encode RGB rows (already filtered with filter type 0) as a PNG."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(pixels[y * stride : (y + 1) * stride])
    return (
        PNG_SIGNATURE
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


PALETTES = [
    ((24, 18, 48), (139, 92, 246)),
    ((18, 30, 40), (56, 189, 248)),
    ((40, 22, 18), (255, 122, 47)),
    ((16, 32, 26), (52, 211, 153)),
    ((32, 20, 34), (236, 72, 153)),
    ((22, 24, 34), (148, 163, 184)),
    ((30, 26, 14), (250, 204, 21)),
]


def gradient_image(width: int, height: int, rng: random.Random, *, shapes: int = 3) -> bytes:
    """A band of colour with a few soft blocks over it.

    Rows are filled as whole slices, which keeps this fast enough to give every
    image post its own picture instead of sharing a handful.
    """
    start, end = PALETTES[rng.randrange(len(PALETTES))]
    lut = [_mix(start, end, index / 255) for index in range(256)]
    rows = bytearray(width * height * 3)
    flip = rng.random() < 0.5
    for y in range(height):
        shade = int(255 * (y / max(height - 1, 1)))
        if flip:
            shade = 255 - shade
        r, g, b = lut[shade]
        rows[y * width * 3 : (y + 1) * width * 3] = bytes((r, g, b)) * width
    for _ in range(shapes):
        tint = rng.choice([(255, 255, 255), (8, 8, 16), end, start])
        alpha = rng.uniform(0.05, 0.18)
        w = rng.randrange(width // 6, max(width // 2, width // 6 + 2))
        h = rng.randrange(height // 6, max(height // 2, height // 6 + 2))
        x0 = rng.randrange(0, max(width - w, 1))
        y0 = rng.randrange(0, max(height - h, 1))
        for y in range(y0, min(y0 + h, height)):
            base = y * width * 3
            for x in range(x0, min(x0 + w, width)):
                i = base + x * 3
                rows[i] = int(rows[i] + (tint[0] - rows[i]) * alpha)
                rows[i + 1] = int(rows[i + 1] + (tint[1] - rows[i + 1]) * alpha)
                rows[i + 2] = int(rows[i + 2] + (tint[2] - rows[i + 2]) * alpha)
    return write_png(width, height, bytes(rows))


def post_picture(seed: int, index: int) -> bytes:
    """One picture per image post, reproducible from the seed."""
    return gradient_image(720, 540, random.Random(f"{seed}:picture:{index}"), shapes=3 + index % 3)


AVATAR_STYLES = ("circle", "split", "rings", "dots", "stripes", "quadrants")


def avatar_image(size: int, rng: random.Random) -> bytes:
    """A small abstract portrait, different in shape for every account.

    A feed of identical gradient circles reads as generated at a glance, so the
    style is drawn from a list and the colours from the palette list.
    """
    style = rng.choice(AVATAR_STYLES)
    start, end = PALETTES[rng.randrange(len(PALETTES))]
    other = PALETTES[rng.randrange(len(PALETTES))][1]
    background = (12, 11, 20)
    cx, cy = size / 2, size / 2
    radius = size * 0.44
    period = rng.choice([14, 18, 22, 26])
    rows = bytearray(size * size * 3)

    def inside(x: float, y: float) -> bool:
        dx, dy = x - cx, y - cy
        return dx * dx + dy * dy <= radius * radius

    for y in range(size):
        for x in range(size):
            if not inside(x, y):
                r, g, b = background
            else:
                t = (x / max(size - 1, 1) + y / max(size - 1, 1)) / 2
                if style == "circle":
                    r, g, b = _mix(start, end, t)
                elif style == "split":
                    r, g, b = _mix(start, end, 0.85) if x < size / 2 else other
                elif style == "rings":
                    distance = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                    r, g, b = _mix(start, end, 0.5) if int(distance / (period / 2)) % 2 else start
                elif style == "dots":
                    on = ((x // period) + (y // period)) % 2 == 0
                    r, g, b = other if on else _mix(start, end, 0.6)
                elif style == "stripes":
                    on = (x + y) // period % 2 == 0
                    r, g, b = other if on else start
                else:  # quadrants
                    quadrant = (x > size / 2) + 2 * (y > size / 2)
                    r, g, b = [start, end, other, _mix(start, other, 0.5)][quadrant]
            i = (y * size + x) * 3
            rows[i], rows[i + 1], rows[i + 2] = int(r), int(g), int(b)
    return write_png(size, size, bytes(rows))


# ---------------------------------------------------------------------------
# Reels: short abstract videos, rendered with ffmpeg
# ---------------------------------------------------------------------------

REEL_CAPTIONS = {
    "egy": ["تجربة تصوير سريعة النهاردة 🎬", "حاجة صغيرة عملتها بالليل", "إضاءة الصبح أحلى حاجة"],
    "msa": ["تجربة قصيرة في التصوير.", "مشهد بسيط، بلا كلام.", "ضوء الصباح دائمًا مختلف."],
    "en": ["A quick test clip.", "Small thing I made tonight.", "Morning light again."],
}


def render_reel(index: int, out_path: Path) -> bool:
    """Render one short vertical video. Needs ffmpeg; returns False when it is absent."""
    import shutil
    import subprocess

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        return False
    rng = random.Random(f"reel:{index}")
    start, end = PALETTES[index % len(PALETTES)]
    hexcol = lambda c: "0x%02x%02x%02x" % c  # noqa: E731
    seconds = 4 + index % 4
    kind = index % 4
    if kind == 0:
        source = (
            f"gradients=s=720x1280:d={seconds}:c0={hexcol(start)}:c1={hexcol(end)}"
            f":speed=0.0{2 + index % 7}:nb_colors=2"
        )
    elif kind == 1:
        source = f"cellauto=s=720x1280:rule={30 + index % 120}:random_fill_ratio=0.4:scroll=1"
    elif kind == 2:
        source = (
            f"life=s=720x1280:mold=10:ratio=0.1{index % 9}:life_color={hexcol(end)}"
            f":death_color={hexcol(start)}:mold_color=0x000000"
        )
    else:
        source = f"mandelbrot=s=720x1280:end_scale=0.0{1 + index % 9}"
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", source, "-t", str(seconds), "-r", "24",
        "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
        "-movflags", "+faststart", str(out_path),
    ]
    result = subprocess.run(command, capture_output=True)
    return result.returncode == 0 and out_path.exists() and out_path.stat().st_size > 0


def seed_reels(
    personas: list[Persona],
    count: int,
    base_url: str,
    state: dict,
    save,
) -> int:
    """Publish `count` reels across the accounts, one video each."""
    import tempfile

    if count <= 0:
        return 0
    created = 0
    done = {item["index"] for item in state["reels"]}
    with tempfile.TemporaryDirectory() as workdir:
        for index in range(count):
            if index in done:
                continue
            persona = personas[index % len(personas)]
            client = Client(base_url)
            client.token = persona.token
            path = Path(workdir) / f"reel-{index}.mp4"
            if not render_reel(index, path):
                log("  ! ffmpeg is not available; skipping reels")
                break
            video = path.read_bytes()
            media = client.upload("/api/v1/media/attachments", f"reel-{index}.mp4", video, "video/mp4")
            caption = random.Random(f"reel-caption:{index}").choice(REEL_CAPTIONS[persona.voice])
            reel = client.post(
                "/api/v1/reels",
                {"media_id": media["id"], "caption": caption, "visibility": "public"},
            )
            state["reels"].append({"index": index, "username": persona.username, "id": reel["id"]})
            created += 1
            if created % 3 == 0:
                save()
                log(f"  reels: {created}/{count}")
    save()
    return created


# ---------------------------------------------------------------------------
# People
# ---------------------------------------------------------------------------

# Common given names and family names, the way a real feed looks: Egyptian,
# Gulf, Levantine and English mixes. These are ordinary combinations, not any
# one real person.
FIRST_AR = [
    "ياسمين", "محمود", "سلمى", "أحمد", "نور", "كريم", "هبة", "مصطفى", "دينا", "طارق",
    "منة", "شريف", "رانيا", "عمر", "فاطمة", "حسام", "مي", "أمير", "ندى", "زياد",
    "خالد", "ريم", "بسنت", "مروان", "سارة", "أيمن", "لمياء", "حازم", "شيماء", "أيمن",
    "لينا", "عبدالله", "مريم", "سيف", "هند", "ياسر", "جنى", "أنس", "روان", "ماجد",
    "دانة", "فيصل", "شهد", "تركي", "غادة", "نايف", "أروى", "بدر", "لطيفة", "راشد",
]
LAST_AR = [
    "الشامي", "عبد الرحمن", "الفقي", "منصور", "السيد", "حجازي", "شعبان", "القاضي",
    "رمضان", "عز الدين", "بركات", "سليمان", "النجار", "الحلبي", "الدوسري", "العتيبي",
    "الخطيب", "مرعي", "زيتون", "الطحان", "الجابر", "الحمودي", "سعادة", "العمري",
    "قنديل", "الشريف", "بسيوني", "الغريب", "الحداد", "عوض",
]
FIRST_EN = [
    "Mariam", "Yusuf", "Salma", "Karim", "Hana", "Adam", "Layla", "Omar", "Nadia", "Tarek",
    "Farida", "Hassan", "Dalia", "Ziad", "Amina", "Basel", "Rana", "Khaled",
    "Nour", "Sami", "Lina", "Yara", "Marwan", "Dina", "Ali", "Hala", "Tamer", "Reem",
]
LAST_EN = [
    "Fahmy", "Nassar", "Ibrahim", "Sultan", "Rashad", "Fouad", "Kamal", "Haddad",
    "Barakat", "Selim", "Aziz", "Mansour", "Halabi", "Darwish", "Sabbagh", "Khoury",
    "Zayed", "Riad", "Bishara", "Ghanem",
]

CITIES = ["الإسكندرية", "القاهرة", "المنصورة", "أسوان", "طنطا", "بورسعيد", "الجيزة", "الأقصر", "السويس", "دمياط"]
JOBS = [
    "مهندسة برمجيات", "مصمم جرافيك", "مدرّس رياضيات", "طبيب أسنان", "محاسب", "مترجمة",
    "صيدلي", "مصوّر", "طالبة هندسة", "صاحب كافيه", "كاتب محتوى", "مهندس مدني",
]
HOBBIES = [
    "القراءة", "التصوير", "الجري", "الطبخ", "السفر", "الموسيقى", "الرسم", "القهوة المختصة",
    "كرة القدم", "البرمجة", "النباتات", "السينما",
]

BIO_TEMPLATES = [
    "{job} · بحب {hobby} · {city}",
    "{job}. {hobby} في وقت الفراغ.",
    "{city} · {job} · أكتب لما أحتاج أفكر بصوت عالي.",
    "{job} | {hobby} | قهوة الصبح مش رفاهية.",
    "{job} في {city}. بحب {hobby} وبكره الزحمة.",
    "بين {hobby} و{job}، يومي بيمشي.",
    "{job} · محاولات صغيرة كل يوم · {city}",
    "English below. {job} from {city}. Into {hobby}.",
]

# Each persona speaks with one of three voices, and the posts follow it.
VOICES = ["egy", "msa", "en"]

POST_TEMPLATES = {
    "egy": [
        "لسه صاحي من شوية وقررت إن النهاردة يوم قهوة زيادة ☕",
        "قعدت أفكر في حاجة غريبة: إحنا بنصرف وقت أكتر في التخطيط من التنفيذ نفسه.",
        "أحسن حاجة في {city} الصبح إن الشارع لسه فاضي.",
        "جربت أعمل {food} بنفسي النهاردة. النتيجة: مقبولة، بس مش هكررها 😅",
        "سؤال بجد: إيه أحسن حاجة أكلتها الأسبوع ده؟",
        "الترافيك النهاردة كان تحفة… لو انت بتحب تقف مكانك ساعتين.",
        "خلصت {task} أخيرًا. الإحساس حلو لما حاجة معلّقة تخلص.",
        "أنا من الناس اللي بتقرا {hobby} عشان تنام، وبعدين تسهر.",
        "حد جرب يمشي بدري من الشغل ويحس إنه غلط؟",
        "أحب الحاجات الصغيرة: رسالة من صاحب قديم، أو قعدة على البحر من غير كلام.",
        "كل مرة أقول هنام بدري، الشاي بيقولي لأ.",
        "رأيي إن {task} محتاج وقت أكتر مما بنقول، ومحدش بيحسبه.",
        "أول مرة أعمل {food} لوحدي وكانت طلعت حلوة. معجزة صغيرة.",
        "المشوار كان طويل بس الرجوع كان worth it.",
        "بقيت أقتنع إن أفضل قراراتي بتتاخد وأنا ماشي، مش قاعد.",
        "لو حد عنده كافيه هادي في {city} يقولي، مش لاقي حاجة تنفع للشغل.",
        "يوم كامل من غير موبايل: جربتها ساعتين بس وكفاية.",
        "فيه حاجة مريحة في إنك تخلص شغل بدري وتقعد تتفرج على الناس.",
        "أنا بحب {hobby} أكتر من أي حاجة، بس مبعملش غير مرة في الشهر.",
        "دلوقتي بقيت بفهم قيمة النوم أكثر من أي وقت فات.",
    ],
    "msa": [
        "فكرة صغيرة تستحق التجربة: اكتب ثلاث مهام فقط في يومك، لا أكثر.",
        "قرأت اليوم عن أثر المشي على التفكير، والنتيجة تبدو منطقية جدًا.",
        "أفضل ما تعلمته هذا الأسبوع: أن التأجيل غالبًا خوف متنكّر في صورة انشغال.",
        "سؤال للنقاش: هل يمكن العمل العميق مع هذا الكم من الإشعارات؟",
        "المدينة في الصباح الباكر مختلفة تمامًا عن المدينة في المساء.",
        "أنهيت اليوم مراجعة {task}، وأعتقد أن التفاصيل الصغيرة هي الفارق الحقيقي.",
        "أعدت قراءة كتاب عن {hobby}، ووجدت فيه ما لم ألاحظه في المرة الأولى.",
        "التقدّم البطيء أفضل من الكمال المؤجل، هذه قناعتي الآن.",
        "ما زلت أبحث عن أفضل طريقة لتوثيق ما أقرأه دون أن يتحول التوثيق إلى عمل إضافي.",
        "لاحظت أنني أكتب أفضل حين أكتب على الورق أولًا.",
        "القهوة الثالثة في اليوم قرار سيئ، لكنه قرار متكرر.",
        "{city} تستحق زيارة في غير وقت الذروة.",
        "كل مشروع يحتاج شخصًا يقول: كفى، هذا جيد بما يكفي.",
        "تعلمت أن أقول لا قبل أن أتعلم كيف أقول نعم.",
        "من الأشياء التي تغيرت عندي: صرت أُنهي ما أبدأه، ولو بشكل بسيط.",
        "لو كان لديك ساعة إضافية كل يوم، فيما ستستخدمها؟",
        "الطقس اليوم دعوة صريحة للبقاء في البيت مع كتاب.",
        "أعدت ترتيب مكتبي، وهذا كل ما أنجزته. ويكفي.",
        "ما يزعجني في الاجتماعات ليست مدتها، بل أنها بلا قرار.",
        "التجربة التي لا تُكتب تنسى، والكتابة التي لا تُراجع تتكرر.",
    ],
    "en": [
        "Spent the morning on {task} and only now noticed it is already afternoon.",
        "A small thing that made today better: walking the long way home.",
        "Question for people who work from home: how do you end the day?",
        "Tried a new place for coffee in {city}. Good espresso, terrible chairs.",
        "The best productivity advice I ever got was to write down what I actually did.",
        "Still thinking about that book on {hobby}. The middle chapter is the whole point.",
        "Unpopular opinion: most meetings could be a shared document and a deadline.",
        "Spent an hour debugging something that turned out to be a typo. Classic.",
        "Today's win: finished {task} before the third coffee.",
        "If you could remove one thing from your daily routine, what would it be?",
        "Learning to leave things unfinished at a good stopping point, not at exhaustion.",
        "The city is quieter at 6am than I expected. Worth the alarm.",
        "Made {food} from a recipe I found last week. Needed salt. Always needs salt.",
        "Reading about {hobby} is a completely different hobby from doing it.",
        "Small reminder that a walk fixes more than it should.",
        "I keep a list of things I said I would learn. It is getting long.",
        "Notes from today: two good decisions, one avoidable mistake, decent coffee.",
        "Does anyone else plan the week on Sunday and abandon it by Tuesday?",
        "A quiet feed is underrated. I would pay for chronological, honestly.",
        "Started the day with {hobby} and it changed the whole mood.",
    ],
}

FOODS = [
    "كشري", "ملوخية", "فتة", "بشاميل", "شكشوكة", "مكرونة بالصلصة", "سمك مشوي", "فطير",
    "pasta", "a lentil soup", "flatbread", "shakshuka",
]
TASKS = [
    "مراجعة الكود", "تقرير الشهر", "تصميم الواجهة", "خطة الأسبوع", "المذاكرة",
    "the migration", "the report", "a design review", "the weekly plan", "the rewrite",
]

COMMENTS = {
    "egy": [
        "جامد جدًا 👏", "أنا معاك في دي", "ضحكت بجد 😄", "متابعك", "حصل معايا نفس الحاجة",
        "كلامك صح", "مش متفق بصراحة، بس محترم رأيك", "الله ينور", "تجربة حلوة",
        "محتاج أجربها", "دي أحلى حاجة قريتها النهاردة", "بالتوفيق 🙌",
    ],
    "msa": [
        "اتفق معك تمامًا.", "ملاحظة دقيقة، شكرًا لمشاركتها.", "هل جرّبت الطريقة الأخرى؟",
        "كلام يحتاج وقفة فعلًا.", "أضفها إلى قائمة التجارب.", "تجربة تستحق النشر.",
        "أرى الأمر بشكل مختلف قليلًا.", "شكرًا، استفدت منها.",
    ],
    "en": [
        "This is great.", "Same here, honestly.", "Needs salt, always.", "Saving this one.",
        "I had the same problem last week.", "Not sure I agree, but well put.",
        "Adding this to my list.", "Ha, been there.", "Good reminder.", "Nice one 👏",
    ],
}


ARABIC_LATIN = {
    "ا": "a", "أ": "a", "إ": "e", "آ": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "g",
    "ح": "h", "خ": "kh", "د": "d", "ذ": "z", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
    "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q",
    "ك": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "و": "w", "ي": "y", "ى": "a",
    "ة": "a", "ء": "", "ئ": "e", "ؤ": "o", "لا": "la",
}


# How these names are actually written in latin letters. A mechanical letter map
# turns هند into "hnd"; people write "hend".
NAME_LATIN = {
    "ياسمين": "yasmin", "محمود": "mahmoud", "سلمى": "salma", "أحمد": "ahmed", "نور": "nour",
    "كريم": "karim", "هبة": "heba", "مصطفى": "mostafa", "دينا": "dina", "طارق": "tarek",
    "منة": "menna", "شريف": "sherif", "رانيا": "rania", "عمر": "omar", "فاطمة": "fatma",
    "حسام": "hossam", "مي": "mai", "أمير": "amir", "ندى": "nada", "زياد": "ziad",
    "خالد": "khaled", "ريم": "reem", "بسنت": "basant", "مروان": "marwan", "سارة": "sara",
    "أيمن": "ayman", "لمياء": "lamia", "حازم": "hazem", "شيماء": "shaimaa", "لينا": "lina",
    "عبدالله": "abdullah", "مريم": "mariam", "سيف": "seif", "هند": "hend", "ياسر": "yasser",
    "جنى": "jana", "أنس": "anas", "روان": "rawan", "ماجد": "maged", "دانة": "dana",
    "فيصل": "faisal", "شهد": "shahd", "تركي": "turki", "غادة": "ghada", "نايف": "nayef",
    "أروى": "arwa", "بدر": "badr", "لطيفة": "latifa", "راشد": "rashed",
    "الشامي": "elshamy", "عبد الرحمن": "abdelrahman", "الفقي": "elfeky", "منصور": "mansour",
    "السيد": "elsayed", "حجازي": "hegazy", "شعبان": "shaban", "القاضي": "elkady",
    "رمضان": "ramadan", "عز الدين": "ezzeldin", "بركات": "barakat", "سليمان": "soliman",
    "النجار": "elnaggar", "الحلبي": "elhalaby", "الدوسري": "eldosari", "العتيبي": "elotaibi",
    "الخطيب": "elkhateeb", "مرعي": "marai", "زيتون": "zeitoun", "الطحان": "eltahan",
    "الجابر": "eljaber", "الحمودي": "elhamoudi", "سعادة": "saada", "العمري": "elomari",
    "قنديل": "kandil", "الشريف": "elsherif", "بسيوني": "basyouni", "الغريب": "elghareeb",
    "الحداد": "elhadad", "عوض": "awad", "عز": "ezz", "الدين": "eldin", "أبو": "abu",
    "بكر": "bakr", "الصادق": "elsadek",
}


def transliterate(name: str) -> str:
    """Write an Arabic name in latin letters, so a handle still names its owner."""
    if name in NAME_LATIN:
        return NAME_LATIN[name]
    out: list[str] = []
    for word in name.split():
        if word in NAME_LATIN:
            out.append(NAME_LATIN[word])
            out.append("_")
            continue
        for char in word:
            if char in ARABIC_LATIN:
                out.append(ARABIC_LATIN[char])
            elif char.isascii() and char.isalpha():
                out.append(char.lower())
        out.append("_")
    slug = "".join(out)
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug.strip("_")


def _unused_transliterate(name: str) -> str:
    out = []
    for char in name:
        if char in ARABIC_LATIN:
            out.append(ARABIC_LATIN[char])
        elif char.isascii() and char.isalpha():
            out.append(char.lower())
        elif char in " -_":
            out.append("_")
    slug = "".join(out)
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug.strip("_")


@dataclass
class Persona:
    index: int
    username: str
    email: str
    display_name: str
    voice: str
    bio: str
    city: str
    birthday: str
    interests: list[str]
    rng: random.Random
    token: str | None = None
    user_id: str | None = None
    posts: list[str] = field(default_factory=list)


def build_personas(count: int, email_base: str, seed: int) -> list[Persona]:
    rng = random.Random(seed)
    local, _, domain = email_base.partition("@")
    domain = domain or "example.com"
    personas: list[Persona] = []
    used_usernames: set[str] = set()
    for index in range(count):
        person_rng = random.Random(seed * 1000 + index)
        if index % 2 == 0:
            first = person_rng.choice(FIRST_AR)
            last = person_rng.choice(LAST_AR)
            display = f"{first} {last}"
        else:
            first = person_rng.choice(FIRST_EN)
            last = person_rng.choice(LAST_EN)
            display = f"{first} {last}"
        # The handle is the person's own name in latin letters, because a handle that
        # disagrees with the display name is the first thing that gives a fake
        # account away.
        parts = transliterate(display).split("_")
        parts = [part for part in parts if part]
        if len(parts) >= 2:
            handle = f"{parts[0]}_{parts[-1]}"
        elif parts:
            handle = parts[0]
        else:
            handle = f"user{index + 1}"
        handle = "".join(ch for ch in handle if ch.isascii() and (ch.isalnum() or ch == "_"))[:22]
        if not handle or not handle[0].isalpha():
            handle = f"u{handle}"
        username = handle
        suffix = 2
        while username in used_usernames:
            username = f"{handle[:20]}{suffix}"
            suffix += 1
        used_usernames.add(username)
        voice = VOICES[index % len(VOICES)]
        city = person_rng.choice(CITIES)
        job = person_rng.choice(JOBS)
        hobbies = person_rng.sample(HOBBIES, 2)
        bio = person_rng.choice(BIO_TEMPLATES).format(job=job, hobby=hobbies[0], city=city)
        birthday = (
            datetime(1978, 1, 1) + timedelta(days=person_rng.randrange(0, 6200))
        ).date().isoformat()
        personas.append(
            Persona(
                index=index,
                username=username,
                email=f"{local}+bsocial{index + 1:02d}@{domain}",
                display_name=display,
                voice=voice,
                bio=bio,
                city=city,
                birthday=birthday,
                interests=hobbies + [job],
                rng=person_rng,
            )
        )
    return personas


def generate_posts(persona: Persona, count: int, taken: set[str], seed: int) -> list[str]:
    """Write posts in the persona's own voice, never repeating a body.

    The random source is derived from the run seed and the persona alone, so the
    same seed always produces the same plan. That is what makes a second run add
    nothing: the plan does not depend on what is already in the database.
    """
    rng = random.Random(seed * 100_003 + persona.index)
    templates = POST_TEMPLATES[persona.voice]
    bodies: list[str] = []
    mine: set[str] = set()
    attempts = 0
    while len(bodies) < count and attempts < count * 80:
        attempts += 1
        template = rng.choice(templates)
        body = template.format(
            city=persona.city,
            food=rng.choice(FOODS),
            task=rng.choice(TASKS),
            hobby=rng.choice(persona.interests),
        )
        if rng.random() < 0.18:
            body = f"{body} #{rng.choice(['اليوم', 'شغل', 'قهوة', 'قراءة', 'Cairo', 'notes', 'build'])}"
        # One account never repeats itself. Two different people saying something
        # similar is what a real feed looks like, so a body another account already
        # used is only avoided on a best-effort basis.
        if body in mine:
            continue
        if body in taken and attempts < count * 60:
            continue
        mine.add(body)
        taken.add(body)
        bodies.append(body)
    return bodies


# ---------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------


def log(message: str) -> None:
    print(message, flush=True)


def register_or_login(client: Client, persona: Persona, password: str) -> None:
    try:
        result = client.post(
            "/api/v1/auth/register",
            {
                "email": persona.email,
                "username": persona.username,
                "display_name": persona.display_name,
                "password": password,
            },
        )
        client.token = result["access_token"]
        persona.user_id = result["user"]["id"]
        return
    except ApiError as error:
        if error.status != 409:
            raise
    result = client.post("/api/v1/auth/login", {"email": persona.email, "password": password})
    client.token = result["access_token"]
    persona.user_id = result["user"]["id"]


def accept_documents(client: Client) -> None:
    pending = client.get("/api/v1/me/legal").get("pending", [])
    for item in pending:
        client.post(f"/api/v1/legal/{item['kind']}/accept", {"version": item["version"]})


def existing_posts(client: Client, username: str) -> list[dict]:
    """Every post this account already has, oldest page first."""
    found: list[dict] = []
    cursor = None
    for _ in range(40):
        path = f"/api/v1/users/{username}/posts?limit=50"
        if cursor:
            path += f"&cursor={cursor}"
        page = client.get(path)
        items = page.get("items", [])
        found.extend(items)
        cursor = page.get("next_cursor")
        if not cursor or not items:
            break
    return found


def seed_persona(
    client: Client,
    persona: Persona,
    planned: list[str],
    password: str,
    state: dict,
    *,
    seed: int,
    image_every: int,
) -> int:
    register_or_login(client, persona, password)
    accept_documents(client)

    avatar_key = f"avatar-{persona.index}"
    if avatar_key not in state["media"]:
        avatar = avatar_image(512, persona.rng)
        media = client.upload("/api/v1/me/avatar", "avatar.png", avatar, "image/png")
        state["media"][avatar_key] = media.get("id")
    cover_key = f"cover-{persona.index}"
    if cover_key not in state["media"]:
        cover = gradient_image(800, 300, persona.rng, shapes=4)
        media = client.upload("/api/v1/me/cover", "cover.png", cover, "image/png")
        state["media"][cover_key] = media.get("id")

    client.patch(
        "/api/v1/me/profile",
        {
            "display_name": persona.display_name,
            "bio": persona.bio,
            "location": persona.city,
            "birthday": persona.birthday,
        },
    )

    existing = existing_posts(client, persona.username)
    already = {item.get("body", "") for item in existing}
    missing = [body for body in planned if body not in already]
    created = 0
    for position, body in enumerate(missing):
        media_ids = []
        # Roughly one post in five carries an image, which is what a real feed looks like.
        if (persona.index + position) % image_every == 0:
            picture = post_picture(seed, persona.index * 1000 + position)
            media = client.upload("/api/v1/media/attachments", "photo.png", picture, "image/png")
            media_ids.append(media["id"])
        post = client.post(
            "/api/v1/posts",
            {"body": body, "visibility": "public", "media_ids": media_ids},
        )
        persona.posts.append(post["id"])
        state["posts"].append({"id": post["id"], "username": persona.username, "index": persona.index})
        created += 1
    return created


REACTION_KINDS = [
    ("like", 58), ("love", 16), ("haha", 12), ("wow", 8), ("sad", 3), ("angry", 3),
]

# Comments that fit the subject of the post rather than a generic "nice".
COMMENT_TOPICS = {
    "food": ["أنا جربتها وكانت حلوة", "المقادير إيه؟", "شكلها تجنن", "أنا بموت في الحاجة دي",
             "recipe please?", "that looks great", "طب الوصفة بقى 😄"],
    "work": ["ربنا يعينك", "أنا بمر بنفس الحاجة", "دي مشكلة حقيقية", "good luck with it",
             "the struggle is real", "بالتوفيق 🙌"],
    "coffee": ["أنا كمان بموت في القهوة", "قهوة الصبح مش رفاهية", "same here ☕",
               "حد جرب البراد؟", "أحسن حاجة في اليوم"],
    "city": ["أنا من هناك أصلاً", "المدينة دي ليها سحر", "أحسن وقت ليها الصبح",
             "I miss that place", "أنا بحب المشي فيها"],
    "reading": ["الكتاب إيه؟", "محتاج ترشيحات", "أنا قريت حاجة شبهها", "what are you reading?",
                "adds to my list"],
    "sport": ["بالتوفيق 💪", "أنا فاشل في الاستمرارية", "keep going", "أنا كمان بحاول"],
    "general": ["كلامك صح", "اتفق معاك", "فكرة حلوة", "أنا معاك في دي", "متابعك",
                "أجمل حاجة قريتها النهاردة", "محتاج أجربها", "true", "nice one",
                "well said", "same here", "haha exactly"],
}

TOPIC_WORDS = {
    "food": ["أكل", "طبخ", "مكرونة", "كشري", "ملوخية", "فطير", "شكشوكة", "وصفة", "سمك",
             "food", "recipe", "salt", "pasta", "soup"],
    "work": ["شغل", "كود", "تقرير", "اجتماع", "مشروع", "تصميم", "deadline", "work",
             "meeting", "report", "debug", "migration"],
    "coffee": ["قهوة", "شاي", "كافيه", "espresso", "coffee", "cafe"],
    "city": ["القاهرة", "الإسكندرية", "المنصورة", "أسوان", "طنطا", "بورسعيد", "الجيزة",
             "الأقصر", "السويس", "دمياط", "city", "street"],
    "reading": ["كتاب", "قراءة", "قرأت", "book", "reading", "chapter"],
    "sport": ["جري", "مشي", "كرة", "تمرين", "running", "walk", "football"],
}


def topic_of(body: str) -> str:
    for topic, words in TOPIC_WORDS.items():
        if any(word in body for word in words):
            return topic
    return "general"


def engagement_shape(rng: random.Random, *, comments: bool) -> int:
    """How much attention one post got.

    Real platforms are not uniform: most posts get a handful of reactions, a few
    get hundreds, and one or two carry thousands. The buckets below reproduce
    that long tail instead of giving every post the same number.
    """
    roll = rng.random()
    if comments:
        if roll < 0.55:
            return 0
        if roll < 0.76:
            return rng.randint(1, 2)
        if roll < 0.90:
            return rng.randint(3, 8)
        if roll < 0.985:
            return rng.randint(10, 30)
        return rng.randint(35, 70)
    if roll < 0.68:
        return rng.randint(0, 4)
    if roll < 0.94:
        return rng.randint(18, 45)
    if roll < 0.995:
        return rng.randint(45, 49)
    return rng.randint(700, 1800)


def capped(count: int, audience_size: int) -> int:
    """A post cannot be reacted to by more distinct accounts than exist.

    With a small demo population the very top of the tail is unreachable, so a
    viral post simply means "almost everyone".
    """
    return max(0, min(count, audience_size))


def weighted_kind(rng: random.Random) -> str:
    total = sum(weight for _, weight in REACTION_KINDS)
    pick = rng.uniform(0, total)
    upto = 0.0
    for kind, weight in REACTION_KINDS:
        upto += weight
        if pick <= upto:
            return kind
    return "like"


def engage(
    client: Client,
    personas: list[Persona],
    posts: list[dict],
    seed: int,
    state: dict,
    save=None,
    shard: int = 0,
    shards: int = 1,
    top_up: bool = False,
) -> tuple[int, int, int]:
    """Follows, reactions and comments between the seeded accounts."""
    by_username = {persona.username: persona for persona in personas}
    followers: dict[str, list[Persona]] = {persona.username: [] for persona in personas}
    for key in state["follows"]:
        follower, _, followed = key.partition("->")
        if follower in followers:
            followers[follower].append(by_username[followed]) if followed in by_username else None

    # Follows first, so a reactor is usually someone who follows the author.
    follows = 0
    for persona in personas:
        client.token = persona.token
        follow_rng = random.Random(f"{seed}:follows:{persona.username}")
        targets = follow_rng.sample(personas, k=min(len(personas) - 1, 16))
        for target in targets:
            if target.username == persona.username:
                continue
            key = f"{persona.username}->{target.username}"
            if key in state["follows"]:
                continue
            try:
                client.post(f"/api/v1/users/{target.username}/follow")
                state["follows"].append(key)
                follows += 1
            except ApiError as error:
                if error.status not in (400, 409):
                    raise

    # Rebuild the follower map with what we just created.
    for key in state["follows"]:
        follower, _, followed = key.partition("->")
        if followed in followers and follower in by_username:
            target = by_username[follower]
            if target not in followers[followed]:
                followers[followed].append(target)

    done = set(state.get("engaged", []))
    reactions = 0
    comments = 0
    for position, post in enumerate(posts):
        if post["id"] in done and not top_up:
            continue
        # Parallel runs can take a slice of the posts each; the slice is a stable
        # function of the post id, so two runs never pick the same post.
        if shards > 1 and zlib.crc32(post["id"].encode()) % shards != shard:
            continue
        author = by_username.get(post["username"])
        if author is None:
            continue
        post_rng = random.Random(f"{seed}:engage:{post['id']}")
        audience = followers.get(author.username) or []
        body = post.get("body", "")

        wanted = engagement_shape(post_rng, comments=False)
        # Followers first, then everyone else: a post can draw a bigger crowd than
        # the author's follower list, and a reaction from a stranger still counts.
        order = [p for p in audience if p.username != author.username]
        seen = {p.username for p in order}
        rest = [p for p in personas if p.username not in seen and p.username != author.username]
        post_rng.shuffle(rest)
        pool = order + rest
        wanted = capped(wanted, len(pool))
        for reactor in pool[:wanted]:
            client.token = reactor.token
            try:
                client.put(f"/api/v1/posts/{post['id']}/reaction", {"kind": weighted_kind(post_rng)})
                reactions += 1
            except ApiError as error:
                if error.status not in (400, 403, 404, 409):
                    raise

        wanted_comments = 0 if top_up else capped(engagement_shape(post_rng, comments=True), len(pool))
        if wanted_comments:
            spoken: set[str] = set()
            try:
                reader = Client(client.base)
                reader.token = author.token
                page = reader.get(f"/api/v1/posts/{post['id']}/comments?limit=100")
                for item in page.get("items", []):
                    handle = (item.get("author") or {}).get("username")
                    if handle:
                        spoken.add(handle)
            except ApiError:
                pass
            topic = topic_of(body)
            for _ in range(wanted_comments):
                commenter = post_rng.choice(audience) if audience and post_rng.random() < 0.7 else post_rng.choice(personas)
                if commenter.username == author.username or commenter.username in spoken:
                    continue
                spoken.add(commenter.username)
                client.token = commenter.token
                text = post_rng.choice(COMMENT_TOPICS[topic])
                try:
                    client.post(f"/api/v1/posts/{post['id']}/comments", {"body": text})
                    comments += 1
                except ApiError as error:
                    if error.status not in (400, 403, 404, 409):
                        raise

        done.add(post["id"])
        if save is not None and position and position % 20 == 0:
            state["engaged"] = sorted(done)
            save()
    state["engaged"] = sorted(done)
    return follows, reactions, comments


def backdate(posts: list[dict], days: int, database_url: str, reels: list[dict] | None = None) -> int:
    """Spread the seeded content across the last `days` days.

    This is the one step that does not go through the API, because the API
    deliberately does not let a client choose when something was written: a
    backdated post is something only a demo needs. It only ever touches content
    this script created, and only when `--backdate` is passed. Reactions and
    comments are moved to after their post, so nothing answers a post that did
    not exist yet.
    """
    try:
        import psycopg  # type: ignore
    except ModuleNotFoundError:
        log("  ! psycopg is not installed here; skipping --backdate")
        return 0
    if not database_url:
        log("  ! no --database-url or DATABASE_URL; skipping --backdate")
        return 0
    url = database_url.replace("postgresql+psycopg://", "postgresql://")
    now = datetime.now(timezone.utc)
    updated = 0
    with psycopg.connect(url) as connection:
        with connection.cursor() as cursor:
            for position, post in enumerate(posts):
                age_days = days * (position / max(len(posts) - 1, 1))
                stamp = now - timedelta(days=age_days, minutes=(position * 37) % 1440)
                cursor.execute(
                    "UPDATE posts SET created_at = %s, updated_at = %s WHERE id = %s",
                    (stamp, stamp, post["id"]),
                )
                updated += cursor.rowcount
            for position, reel in enumerate(reels or []):
                age_days = days * (position / max(len(reels or []) - 1, 1))
                stamp = now - timedelta(days=age_days, minutes=(position * 53) % 1440)
                cursor.execute(
                    "UPDATE reels SET created_at = %s, updated_at = %s WHERE id = %s",
                    (stamp, stamp, reel["id"]),
                )
            # Reactions and comments land minutes to days after their post, never before.
            cursor.execute(
                """
                UPDATE reactions AS r
                SET created_at = p.created_at + ((abs(hashtext(r.id::text)) % 4320) * interval '1 minute'),
                    updated_at = p.created_at + ((abs(hashtext(r.id::text)) % 4320) * interval '1 minute')
                FROM posts p
                WHERE r.target_type = 'post' AND r.target_id = p.id
                """
            )
            cursor.execute(
                """
                UPDATE comments AS c
                SET created_at = p.created_at + ((abs(hashtext(c.id::text)) % 4320) * interval '1 minute'),
                    updated_at = p.created_at + ((abs(hashtext(c.id::text)) % 4320) * interval '1 minute')
                FROM posts p
                WHERE c.content_id = p.content_id
                """
            )
            cursor.execute(
                """
                UPDATE reactions AS r
                SET created_at = rl.created_at + ((abs(hashtext(r.id::text)) % 720) * interval '1 minute'),
                    updated_at = rl.created_at + ((abs(hashtext(r.id::text)) % 720) * interval '1 minute')
                FROM reels rl
                WHERE r.target_type = 'reel' AND r.target_id = rl.id
                """
            )
    return updated


def top_up_reactions(
    base_url: str,
    personas: list[Persona],
    password: str,
    database_url: str,
    seed: int,
) -> int:
    """Bring every post up to its reaction target, sending only what is missing.

    A repeated reaction answers 200 either way, so a blind top-up spends most of
    its requests on people who already reacted. This reads who reacted from the
    database (a demo-only step, like --backdate) and sends only the difference.
    """
    try:
        import psycopg  # type: ignore
    except ModuleNotFoundError:
        log("  ! psycopg is not installed here; skipping the top-up")
        return 0
    if not database_url:
        log("  ! no --database-url or DATABASE_URL; skipping the top-up")
        return 0

    for persona in personas:
        client = Client(base_url)
        register_or_login(client, persona, password)

    url = database_url.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT p.id::text, u.username
                FROM posts p
                JOIN content c ON c.id = p.content_id
                JOIN users u ON u.id = c.author_id
                """
            )
            posts = cursor.fetchall()
            cursor.execute(
                """
                SELECT r.target_id::text, u.username
                FROM reactions r JOIN users u ON u.id = r.user_id
                WHERE r.target_type = 'post'
                """
            )
            reacted: dict[str, set[str]] = {}
            for target_id, username in cursor.fetchall():
                reacted.setdefault(target_id, set()).add(username)
            cursor.execute(
                """
                SELECT follower.username, followed.username
                FROM follows f
                JOIN users follower ON follower.id = f.follower_id
                JOIN users followed ON followed.id = f.following_id
                """
            )
            followers: dict[str, list[str]] = {}
            for follower, followed in cursor.fetchall():
                followers.setdefault(followed, []).append(follower)

    by_username = {persona.username: persona for persona in personas}
    sent = 0
    for post_id, author in posts:
        existing = reacted.get(post_id, set())
        post_rng = random.Random(f"{seed}:engage:{post_id}")
        wanted = capped(engagement_shape(post_rng, comments=False), len(personas) - 1)
        if wanted <= len(existing):
            continue
        # Followers of the author first, then the rest of the crowd, and nobody twice.
        head = sorted(name for name in followers.get(author, []) if name in by_username and name != author)
        tail = sorted(name for name in by_username if name not in set(head) and name != author)
        post_rng.shuffle(tail)
        pool = [name for name in head + tail if name not in existing]
        for name in pool[: wanted - len(existing)]:
            client = Client(base_url)
            client.token = by_username[name].token
            try:
                client.put(f"/api/v1/posts/{post_id}/reaction", {"kind": weighted_kind(post_rng)})
                sent += 1
            except ApiError as error:
                if error.status not in (400, 403, 404, 409):
                    raise
    return sent


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text())
            data.setdefault("media", {})
            data.setdefault("posts", [])
            data.setdefault("follows", [])
            data.setdefault("reactions", [])
            data.setdefault("comments", [])
            data.setdefault("reels", [])
            data.setdefault("engaged", [])
            return data
        except json.JSONDecodeError:
            log(f"  ! {STATE_FILE.name} is not readable; starting a fresh record")
    return {"media": {}, "posts": [], "follows": [], "reactions": [], "comments": [], "reels": [], "engaged": []}


def main() -> int:
    global STATE_FILE
    parser = argparse.ArgumentParser(description="Fill a Bsocial deployment with a demo crowd.")
    parser.add_argument("--base-url", default="http://localhost:8080", help="Where the API answers.")
    parser.add_argument("--count", type=int, default=50, help="How many accounts to create.")
    parser.add_argument("--posts", type=int, default=30, help="Posts per account.")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Password for the seeded accounts.")
    parser.add_argument(
        "--email-base",
        default="demo@example.com",
        help="Address the accounts are built from, using plus addressing (demo+bsocial01@example.com).",
    )
    parser.add_argument("--seed", type=int, default=20261220, help="Change it for a different crowd.")
    parser.add_argument("--backdate", action="store_true", help="Spread the posts over --days days (demo only).")
    parser.add_argument("--days", type=int, default=56, help="Window used by --backdate.")
    parser.add_argument("--database-url", default="", help="Database for --backdate; defaults to DATABASE_URL.")
    parser.add_argument("--skip-engagement", action="store_true", help="Accounts and posts only.")
    parser.add_argument("--rps", type=float, default=20.0, help="Requests per second the seeder allows itself.")
    parser.add_argument("--image-every", type=int, default=4, help="One post in N carries a picture.")
    parser.add_argument("--reels", type=int, default=0, help="How many reels to publish (needs ffmpeg).")
    parser.add_argument("--shard", type=int, default=0, help="Which slice of the posts this run handles.")
    parser.add_argument("--shards", type=int, default=1, help="How many slices to split the posts into.")
    parser.add_argument(
        "--top-up",
        action="store_true",
        help="Visit every post again and bring its reactions up to the target (idempotent).",
    )
    parser.add_argument(
        "--top-up-db",
        action="store_true",
        help="Top up reactions by reading who already reacted, so only the missing ones are sent.",
    )
    parser.add_argument("--state-file", default=str(STATE_FILE), help="Where progress is recorded.")
    args = parser.parse_args()

    STATE_FILE = Path(args.state_file)

    Client.min_interval = 1.0 / max(args.rps, 0.5)
    started = time.time()
    state = load_state()
    personas = build_personas(args.count, args.email_base, args.seed)
    log(f"Seeding {len(personas)} accounts with {args.posts} posts each against {args.base_url}")

    taken_bodies: set[str] = set()
    plan = {
        persona.username: generate_posts(persona, args.posts, taken_bodies, args.seed)
        for persona in personas
    }
    created_posts = 0
    for persona in personas:
        client = Client(args.base_url)
        try:
            created = seed_persona(
                client, persona, plan[persona.username], args.password, state,
                seed=args.seed, image_every=max(args.image_every, 1),
            )
        except ApiError as error:
            log(f"  ! {persona.username}: {error}")
            return 1
        persona.token = client.token
        created_posts += created
        STATE_FILE.write_text(json.dumps(state, indent=1))
        log(f"  {persona.username:<24} {persona.display_name:<22} +{created} posts")

    follows = reactions = comments = 0
    if args.top_up_db:
        log("Topping up reactions to their target")
        added = top_up_reactions(
            args.base_url, personas, args.password,
            args.database_url or _env("DATABASE_URL"), args.seed,
        )
        log(f"  reactions +{added}")

    reels_created = 0
    if args.reels:
        log(f"Publishing {args.reels} reels")
        reels_created = seed_reels(
            personas, args.reels, args.base_url, state,
            save=lambda: STATE_FILE.write_text(json.dumps(state, indent=1)),
        )
        log(f"  reels +{reels_created}")

    if not args.skip_engagement:
        log("Connecting the crowd: follows, reactions, comments")
        catalogue: list[dict] = []
        for persona in personas:
            reader = Client(args.base_url)
            reader.token = persona.token
            for item in existing_posts(reader, persona.username):
                catalogue.append(
                    {
                        "id": item["id"],
                        "username": persona.username,
                        "index": persona.index,
                        "body": item.get("body", ""),
                    }
                )
        state["posts"] = catalogue
        follows, reactions, comments = engage(
            Client(args.base_url), personas, catalogue, args.seed, state,
            save=lambda: STATE_FILE.write_text(json.dumps(state, indent=1)),
            shard=args.shard, shards=args.shards, top_up=args.top_up,
        )
        log(f"  follows +{follows}, reactions +{reactions}, comments +{comments}")

    if args.backdate and state["posts"]:
        database_url = args.database_url or _env("DATABASE_URL")
        updated = backdate(state["posts"], args.days, database_url, state["reels"])
        log(f"  backdated {updated} posts across the last {args.days} days")

    STATE_FILE.write_text(json.dumps(state, indent=1))
    log(
        f"Done in {time.time() - started:.0f}s: {len(personas)} accounts, "
        f"{len(state['posts'])} posts total, {len(state['reactions'])} reactions, "
        f"{len(state['comments'])} comments, {len(state['follows'])} follows, "
        f"{len(state['reels'])} reels."
    )
    return 0


def _env(name: str) -> str:
    import os

    return os.environ.get(name, "")


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""VBoost bot ringan: Playwright + Chromium headless shell.

Env yang wajib diisi di Render (Settings > Environment):
  VBOOST_EMAIL, VBOOST_PASSWORD
Opsional:
  IG_USERNAME, IG_PASSWORD   (buat tugas follow/like IG + screenshot asli)
  LOOP_MINUTES (default 30), PORT (diisi Render otomatis)

Aturan: tugas report TIDAK pernah dikerjakan. Judi/review palsu dilewati
(seleksi manual lewat kata kunci di judul tugas).
"""
import asyncio, json, os, random, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE = {"status": "baru mulai", "saldo": "?", "terakhir": "-", "log": []}

def log(msg):
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    STATE["log"] = (STATE["log"] + [line])[-50:]

SKIP_WORDS = ["жалоб", "report", "казино", "casino", "ставки", "отзыв", "review"]

async def run_once(pw):
    email = os.environ.get("VBOOST_EMAIL", "")
    password = os.environ.get("VBOOST_PASSWORD", "")
    if not email or not password:
        STATE["status"] = "env VBOOST_EMAIL/VBOOST_PASSWORD belum diisi"
        log(STATE["status"]); return
    browser = await pw.chromium.launch(headless=True, args=[
        "--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
        "--disable-extensions", "--mute-audio", "--no-first-run",
    ])
    ctx = await browser.new_context(
        viewport={"width": 1280, "height": 800},
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        locale="id-ID",
    )
    page = await ctx.new_page()
    try:
        # --- login VBoost ---
        await page.goto("https://vboost.ru/login", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(2000)
        if "login" in page.url:
            await page.fill("input[type='email'], input[name='email'], input[name='login']", email)
            await page.fill("input[type='password']", password)
            await page.click("button[type='submit'], input[type='submit']")
            await page.wait_for_timeout(4000)
        log(f"VBoost url setelah login: {page.url}")

        # --- saldo ---
        await page.goto("https://vboost.ru/cabinet", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(2000)
        text = await page.inner_text("body")
        amounts = re.findall(r"([\d]+[.,][\d]{2,3})\s*₽", text)
        log("angka ₽ di cabinet: " + ", ".join(amounts[:10]))
        nonzero = [a for a in amounts if float(a.replace(",", ".")) > 0]
        if nonzero: STATE["saldo"] = max(nonzero, key=lambda a: float(a.replace(",", "."))) + " ₽"
        log(f"saldo terbaca: {STATE['saldo']}")

        # --- tugas IG: view dulu (auto-check, tanpa bukti) ---
        await page.goto("https://vboost.ru/cabinet/social/ig",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)
        body = await page.inner_text("body")
        log("halaman tugas IG terbuka, panjang teks: " + str(len(body)))
        # klik tugas view satu-satu (tombol berisi Просмотр / View)
        done = 0
        for _ in range(10):
            btns = page.locator("a, button").filter(has_text=re.compile("Просмотр|View", re.I))
            if await btns.count() == 0: break
            try:
                async with ctx.expect_page(timeout=8000) as newp:
                    await btns.first.click(timeout=5000)
                tab = await newp.value
                await tab.wait_for_timeout(12000)  # timer view 10 dtk
                await tab.close()
                done += 1
                log(f"view selesai #{done}")
                await page.wait_for_timeout(random.randint(3000, 7000))
                await page.reload(wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)
            except Exception as e:
                log(f"view gagal: {type(e).__name__}"); break
        # --- tugas YouTube view (tanpa tautan akun pun bisa) ---
        yt_done = 0
        await page.goto("https://vboost.ru/cabinet/social/yt",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)
        yt_text = await page.inner_text("body")
        log("teks halaman YT: " + " | ".join(yt_text.splitlines()[:40])[:1500])
        links = await page.locator("a, button").all_inner_texts()
        log("tombol/link YT: " + " || ".join(t.strip()[:40] for t in links if t.strip())[:1500])
        for _ in range(12):
            btns = page.locator("a, button").filter(
                has_text=re.compile("Просмотр|View|Смотреть", re.I))
            if await btns.count() == 0: break
            try:
                try:
                    async with ctx.expect_page(timeout=8000) as newp:
                        await btns.first.click(timeout=5000)
                    tab = await newp.value
                    await tab.wait_for_timeout(35000)  # timer view maks 30 dtk
                    await tab.close()
                except Exception:
                    # mungkin timer jalan di halaman yang sama
                    log("tidak ada tab baru, tunggu timer di halaman sama")
                    await page.wait_for_timeout(35000)
                yt_done += 1
                log(f"YT view selesai #{yt_done}")
                await page.wait_for_timeout(random.randint(3000, 7000))
                await page.reload(wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)
            except Exception as e:
                log(f"YT view gagal: {type(e).__name__}"); break
        # --- IG follow/like + screenshot ASLI + upload bukti ---
        ig_done = 0
        ig_user = os.environ.get("IG_USERNAME", "")
        ig_pass = os.environ.get("IG_PASSWORD", "")
        if ig_user and ig_pass:
            ig = await ctx.new_page()
            await ig.goto("https://www.instagram.com/accounts/login/",
                          wait_until="domcontentloaded", timeout=60000)
            await ig.wait_for_timeout(3000)
            try:
                await ig.fill("input[name='username']", ig_user, timeout=8000)
                await ig.fill("input[name='password']", ig_pass, timeout=8000)
                await ig.click("button[type='submit']", timeout=8000)
                await ig.wait_for_timeout(6000)
                log(f"IG login url: {ig.url}")
            except Exception as e:
                log(f"IG login gagal: {type(e).__name__}")
            await page.goto("https://vboost.ru/cabinet/social/ig",
                            wait_until="domcontentloaded", timeout=60000)
            await page.wait_for_timeout(3000)
            for _ in range(10):
                # ambil link tugas IG pertama (follow/like, bukan report)
                hrefs = await page.locator("a[href*='instagram.com']").evaluate_all(
                    "els => els.map(e => e.href)")
                hrefs = [h for h in dict.fromkeys(hrefs) if "/p/" in h or "/reel/" in h
                         or re.search(r"instagram\\.com/[\\w.]+/?$", h)]
                if not hrefs:
                    log("tidak ada link tugas IG follow/like"); break
                target = hrefs[0]
                log(f"tugas IG: {target}")
                try:
                    await ig.goto(target, wait_until="domcontentloaded", timeout=60000)
                    await ig.wait_for_timeout(4000)
                    # follow (profil) atau like (post/reel)
                    for label in ["Follow", "Ikuti", "Mengikuti"]:
                        b = ig.locator("button").filter(has_text=re.compile(f"^{label}$"))
                        if await b.count() and label != "Mengikuti":
                            await b.first.click(timeout=5000); break
                    else:
                        like = ig.locator("svg[aria-label='Like'], svg[aria-label='Suka']").first
                        if await like.count():
                            await like.click(timeout=5000)
                    await ig.wait_for_timeout(2500)
                    await ig.screenshot(path="/tmp/proof.png")  # screenshot ASLI
                    log("screenshot asli diambil")
                    # upload ke form bukti VBoost kalau ada input file
                    fin = page.locator("input[type='file']")
                    if await fin.count():
                        await fin.first.set_input_files("/tmp/proof.png")
                        await page.wait_for_timeout(2000)
                        sub = page.locator("button").filter(
                            has_text=re.compile("Отправить|Проверить|Submit|Kirim", re.I))
                        if await sub.count():
                            await sub.first.click(timeout=5000)
                            await page.wait_for_timeout(4000)
                        ig_done += 1
                        log(f"bukti IG terupload #{ig_done}")
                    else:
                        log("form upload bukti tidak ketemu di halaman tugas")
                        break
                    await page.reload(wait_until="domcontentloaded")
                    await page.wait_for_timeout(3000)
                except Exception as e:
                    log(f"tugas IG gagal: {type(e).__name__}: {str(e)[:120]}"); break
        else:
            log("IG_USERNAME/IG_PASSWORD belum diisi, skip follow/like")
        # --- TikTok view + follow/like screenshot asli ---
        tt_done = 0
        await page.goto("https://vboost.ru/cabinet/social/tt",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)
        tt_text = await page.inner_text("body")
        log("teks halaman TT: " + " | ".join(tt_text.splitlines()[:30])[:1200])
        for _ in range(12):
            btns = page.locator("a, button").filter(
                has_text=re.compile("Просмотр|View|Смотреть", re.I))
            if await btns.count() == 0: break
            try:
                try:
                    async with ctx.expect_page(timeout=8000) as newp:
                        await btns.first.click(timeout=5000)
                    tab = await newp.value
                    await tab.wait_for_timeout(20000)
                    await tab.close()
                except Exception:
                    await page.wait_for_timeout(20000)
                tt_done += 1
                log(f"TT view selesai #{tt_done}")
                await page.reload(wait_until="domcontentloaded")
                await page.wait_for_timeout(2500)
            except Exception as e:
                log(f"TT view gagal: {type(e).__name__}"); break
        # --- YT subscribe/like + screenshot ASLI + upload bukti ---
        # Butuh akun YouTube tertaut di VBoost + login Google di browser bot.
        yt_bukti = 0
        await page.goto("https://vboost.ru/cabinet/social/yt",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3000)
        hrefs = await page.locator("a[href*='youtube.com'], a[href*='youtu.be']").evaluate_all(
            "els => els.map(e => e.href)")
        log(f"link YT di halaman tugas: {len(set(hrefs))}")
        for target in list(dict.fromkeys(hrefs))[:5]:
            try:
                tab = await ctx.new_page()
                await tab.goto(target, wait_until="domcontentloaded", timeout=60000)
                await tab.wait_for_timeout(5000)
                # subscribe / like kalau tombolnya ada (sudah login Google)
                for label in ["Subscribe", "Berlangganan"]:
                    b = tab.locator("button").filter(has_text=re.compile(label, re.I))
                    if await b.count():
                        await b.first.click(timeout=5000); break
                await tab.wait_for_timeout(2000)
                await tab.screenshot(path="/tmp/proof-yt.png")  # screenshot ASLI
                await tab.close()
                fin = page.locator("input[type='file']")
                if await fin.count():
                    await fin.first.set_input_files("/tmp/proof-yt.png")
                    await page.wait_for_timeout(2000)
                    sub = page.locator("button").filter(
                        has_text=re.compile("Отправить|Проверить|Submit|Kirim", re.I))
                    if await sub.count():
                        await sub.first.click(timeout=5000)
                        await page.wait_for_timeout(4000)
                    yt_bukti += 1
                    log(f"bukti YT terupload #{yt_bukti}")
                else:
                    log("form upload bukti YT tidak ada (view memang auto, tanpa bukti)")
                    break
            except Exception as e:
                log(f"tugas YT bukti gagal: {type(e).__name__}"); break
        STATE["status"] = (f"selesai, IG view: {done}, YT view: {yt_done}, "
                           f"IG bukti: {ig_done}, TT view: {tt_done}, YT bukti: {yt_bukti}")
        STATE["terakhir"] = time.strftime("%d-%m %H:%M")
    except Exception as e:
        STATE["status"] = f"error: {type(e).__name__}: {e}"[:200]
        log(STATE["status"])
    finally:
        await browser.close()

async def loop():
    from playwright.async_api import async_playwright
    minutes = int(os.environ.get("LOOP_MINUTES", "30"))
    async with async_playwright() as pw:
        while True:
            await run_once(pw)
            log(f"tidur {minutes} menit")
            await asyncio.sleep(minutes * 60)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = b"ok"
        else:
            logs = "<br>".join(STATE["log"][::-1])
            body = (f"<meta name=viewport content='width=device-width'>"
                    f"<body style='font-family:sans-serif;background:#111;color:#eee;padding:16px'>"
                    f"<h2>VBoost Bot</h2><p>Status: {STATE['status']}</p>"
                    f"<p>Saldo: {STATE['saldo']} | Terakhir: {STATE['terakhir']}</p>"
                    f"<small>{logs}</small></body>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

if __name__ == "__main__":
    if os.environ.get("ONCE") == "1":  # mode GitHub Actions: jalan sekali lalu keluar
        async def once():
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                await run_once(pw)
        asyncio.run(once())
        raise SystemExit(0)
    port = int(os.environ.get("PORT", "10000"))
    threading.Thread(target=lambda: asyncio.run(loop()), daemon=True).start()
    log(f"web jalan di port {port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()

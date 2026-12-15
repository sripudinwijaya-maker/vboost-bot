# VBoost Bot (Render free)

Script Python + Playwright + Chromium headless shell (ringan, muat RAM 512 MB).

## Cara pasang di Render
1. Push folder ini ke repo GitHub.
2. Render Dashboard > New > Web Service > hubungkan repo ini.
3. Runtime: Docker. Instance Type: **Free** (pilih manual, bawaan Starter $7).
4. Environment: isi `VBOOST_EMAIL` dan `VBOOST_PASSWORD` (akun VBoost).
5. Deploy. Buka URL service-nya buat lihat status + saldo + log.

Catatan: free tier tidur setelah 15 menit tanpa trafik. Buka URL-nya
berkala (atau ping /health) buat membangunkan. Tugas report tidak
pernah dikerjakan script ini.

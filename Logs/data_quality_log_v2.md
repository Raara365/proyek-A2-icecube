# Data Quality Log v2 — IceCube A2

## Identitas
- Peran: Analis Data
- Tahap: Minggu 2 (fondasi audit) dan Minggu 3 (uji sensitivitas)
- Dataset: All-sky point-source IceCube data, 2008–2018, Version 2.0
- Cakupan: 10 musim, IC40 sampai IC86_VII
- Total event: 1.134.450

## 1. Pemuatan dan penggabungan
Sepuluh berkas event berhasil dibaca dan digabungkan menggunakan `SRC/data_loader.py`.
Jumlah event per musim:
| Musim | Jumlah event |
|---|---:|
| IC40 | 36.900 |
| IC59 | 107.011 |
| IC79 | 93.133 |
| IC86_I | 136.244 |
| IC86_II | 112.858 |
| IC86_III | 122.541 |
| IC86_IV | 127.045 |
| IC86_V | 129.311 |
| IC86_VI | 123.657 |
| IC86_VII | 145.750 |
| **Total** | **1.134.450** |

Jumlah tersebut konsisten dengan hasil audit gabungan Minggu 1.

## 2. Transformasi
- Kolom `Season` ditambahkan untuk mengidentifikasi asal musim setiap event.
- Kolom `sin_dec` dihitung menggunakan `sin(deg2rad(Dec_deg))`.
- Nilai RA=360° dan Azimuth=360° dinormalisasi menjadi 0° karena koordinat sudut tersebut periodik dan kedua nilai ekuivalen secara geometris.
- `AngErr_deg` dipertahankan dalam satuan derajat. Tidak dilakukan konversi menjadi sigma karena definisi statistik yang diperlukan belum terverifikasi.

## 3. Validasi yang dijalankan
Hasil keluaran terminal:
- Nilai kosong pada seluruh kolom yang diperiksa: 0.
- Nilai non-finite pada seluruh kolom numerik: 0.
- Temuan validasi dari pemeriksaan yang diterapkan script: 0 baris-temuan.

Pemeriksaan mencakup kelengkapan/non-finite, AngErr positif, rentang RA, Dec, Azimuth, dan Zenith. Hasil ini tidak menggantikan audit event terhadap interval good-run yang telah dilakukan pada Minggu 1. Catatan satu event IC79 di luar interval good-run secara ketat tetap dipertahankan sebagai temuan audit sebelumnya.

## 4. Ringkasan per musim
Script menghasilkan `ringkasan_per_musim.csv` yang memuat jumlah event, MJD minimum/maksimum, median log10 energi, median AngErr, median Dec, median RA, dan median energi dalam GeV.

## 5. Distribusi sin(Dec)
- Jumlah bin: 40.
- Rentang: -1 sampai +1.
- Lebar setiap bin: 0,05.
- Total hitungan pada seluruh bin: 1.134.450.
- Jumlah event minimum: 17.754 (bin pertama, -1,00 sampai -0,95).
- Jumlah event maksimum: 50.345 (bin ke-22, 0,05 sampai 0,10).

Distribusi ini adalah distribusi event teramati terhadap sin(Dec), bukan model latar belakang final. Distribusi dapat dipakai sebagai bahan awal bagi Analis Statistik untuk membangun dan menguji estimasi latar belakang, termasuk prosedur RA scrambling.

## 6. Berkas keluaran
- `SRC/data_loader.py` — script pemuatan, transformasi, validasi, dan ekspor.
- `results/processed/events_all_seasons.parquet` — dataset gabungan hasil pemrosesan.
- `results/tables/ringkasan_per_musim.csv` — ringkasan statistik per musim.
- `results/tables/distribusi_sin_dec_40_bin.csv` — hitungan event per bin sin(Dec).
- `results/tables/distribusi_sin_dec_40_bin.png` — grafik distribusi sin(Dec).
- `results/logs/anomali_validasi_minggu2.csv` — keluaran tabel anomali validasi (kosong jika tidak ada temuan).
- `results/logs/data_quality_log_v2.md` — catatan kualitas data Minggu 2.

## 7. Batasan dan tindak lanjut
1. Validasi good-run tetap merujuk pada audit Minggu 1; script Minggu 2 tidak mengulang pencocokan setiap event dengan interval uptime.
2. Tumpang tindih rentang MJD antarbeberapa musim IC86 tidak otomatis berarti duplikasi atau kesalahan. Interpretasinya perlu mengikuti dokumentasi musim dan uptime.
3. Distribusi sin(Dec) belum menjadi background PDF final. Pemodelan dan pengujian statistik merupakan pekerjaan Analis Statistik.
4. Tidak ada event yang dihapus oleh pipeline ini.

## Kesimpulan
Pipeline pemuatan dan transformasi Minggu 2 berhasil dijalankan pada 10 berkas event dengan total 1.134.450 event. Tidak ditemukan nilai kosong, non-finite, atau pelanggaran rentang yang diperiksa oleh script. Dataset olahan, ringkasan per musim, tabel distribusi sin(Dec), grafik, dan log validasi berhasil dihasilkan.

## Catatan konsistensi asumsi AngErr

Log Minggu 2 mencatat bahwa `AngErr_deg` dipertahankan dalam satuan derajat dan belum dikonversi menjadi sigma karena definisi statistiknya belum terverifikasi. Sementara itu, metadata hasil pipeline uji sensitivitas mencatat `faktor_sigma_terhadap_AngErr = 1.0` dan keterangan bahwa `AngErr` dipakai langsung sebagai sigma sesuai keputusan Gerbang 0. Kedua catatan ini perlu diselaraskan dengan keputusan metodologi kelompok sebelum laporan final; log ini mempertahankan keduanya agar perubahan asumsi dapat ditelusuri.

## 8. Uji kepekaan model latar belakang — Minggu 3

Konfigurasi tambahan `radius5_bins40_per_musim.json` berhasil direkap dan ditambahkan ke tabel uji kepekaan. Konfigurasi ini mempertahankan radius 5°, 40 bin sin(Dec), M=1.000 pseudo-eksperimen, dan seed dasar 42; perbedaannya dari baseline adalah estimasi `B(δ)` dibangun terpisah untuk setiap musim (`per_musim`), bukan dari gabungan musim.

| Besaran | Baseline gabungan | Model per-musim | Perubahan (per-musim − baseline) |
|---|---:|---:|---:|
| TXS 0506+056: TS_obs | 1,660435 | 1,279237 | −0,381198 |
| TXS 0506+056: ns_hat | 15,150290 | 13,457303 | −1,692987 |
| PKS 1424+240: TS_obs | 8,182396 | 7,492411 | −0,689984 |
| PKS 1424+240: ns_hat | 36,167280 | 34,338402 | −1,828879 |
| TS maksimum dua sumber | 8,182396 | 7,492411 | −0,689984 |
| p pasca-trial | 0,002997 | 0,002997 | ≈0 |
| sigma pasca-trial satu sisi | 2,748109 | 2,748109 | 0 |

PKS 1424+240 tetap menjadi sumber dengan TS maksimum. Pada konfigurasi per-musim, TS_obs dan ns_hat kedua kandidat lebih rendah daripada baseline gabungan. Nilai p pasca-trial dan sigma pasca-trial tetap sama pada presisi yang dilaporkan; karena itu hasil ini menunjukkan perubahan nilai uji lokal, tetapi tidak mengubah signifikansi pasca-trial yang tercatat untuk konfigurasi tersebut.

### Catatan reproduksibilitas dan keluaran
- Metadata berkas mencatat 10 musim dan 1.134.450 event; jumlah event dalam radius kandidat tetap 3.725 (TXS) dan 2.555 (PKS).
- Pemeriksaan dua implementasi likelihood pada ns=5 cocok untuk kedua kandidat (`cocok: true`); selisih rasio log-likelihood sekitar 2,9×10⁻¹¹.
- Hasil konfigurasi per-musim ditambahkan ke `uji_kepekaan_parameter_lengkap.csv`. Tabel resmi mencakup lima konfigurasi gabungan sebelumnya dan satu konfigurasi per-musim.
- Interpretasi sensitivitas ini terbatas pada konfigurasi yang telah dijalankan. Tidak ada klaim bahwa semua kombinasi parameter atau model alternatif telah diuji.


"""Analisis penuh Jalur A2 (Minggu 3, Analis Statistik).

Menambahkan di atas hasil tingkat minimum (pipeline_minimum_A2.py):
  1. Ketidakpastian n_s lewat profil likelihood, 68% (2 dLnL <= 1,0) dan
     90% (2 dLnL <= 2,71), batas bawah tidak pernah negatif (n_s >= 0).
  2. Analisis per musim: TS, n_s dan p-value pra-trial untuk tiap musim
     (IC40 sampai IC86_VII) pada kedua sumber, B(dec) dibangun per musim.
     Dipakai untuk menguji ketidakstabilan akibat pemrosesan ulang
     April 2012 - Mei 2015 (musim IC86_II, IC86_III, IC86_IV).
  3. Gambar final: TS/n_s per musim dan histogram TS pseudo-experiment.

Keluaran (dari akar proyek):
  Results/Tables/hasil_analisis_penuh_A2.json
  Results/Tables/hasil_per_musim.csv
  Results/Figures/05_analisis_per_musim_A2.png
  Results/Figures/06_distribusi_ts_final_A2.png

Contoh:
  python SRC/analisis_penuh_A2.py --M 10000 --M-musim 1000
  python SRC/analisis_penuh_A2.py --demo --M 200 --M-musim 100   # data tiruan

Bila Results/Tables/hasil_minimum_A2.json dan distribusi_ts_bkg_M<M>.npz sudah ada
dengan M dan seed yang sama, hasil itu dipakai ulang (tidak dihitung ulang),
sehingga angka laporan tetap satu sumber.
"""
import argparse
import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize_scalar

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline_minimum_A2 as pm  # noqa: E402
import statistik as st  # noqa: E402

RAIZ = pm.RAIZ
AMBANG_68 = 1.0
AMBANG_90 = 2.71
MUSIM_PROSES_ULANG = ["IC86_II", "IC86_III", "IC86_IV"]  # April 2012 - Mei 2015


# ------------------------------------------------ profil likelihood
def dlogL_data(s):
    """Fungsi dlogL(ns) = ln L(ns) - ln L(0) untuk data ASLI sumber `s`
    (objek SumberTS), beserta ns_hat, TS, dan Nd."""
    c = s._a + s._b * np.cos(np.radians(s.ra_obs - s.ra0))
    dekat = c > s._cos_r
    Nd = int(dekat.sum())
    N = s.N
    if Nd == 0:
        return (lambda ns: 0.0), 0.0, 0.0, 0
    psi = np.arccos(np.clip(c[dekat], -1, 1))
    s2 = s.sig[dekat] ** 2
    rasio = np.exp(-psi ** 2 / (2 * s2)) / (2 * np.pi * s2) / s.B[dekat]

    def dlogL(ns):
        x = ns / N
        return float(np.sum(np.log1p(x * (rasio - 1.0))) + (N - Nd) * np.log1p(-x))

    if (rasio.sum() - N) <= 0:
        return dlogL, 0.0, 0.0, Nd
    h = minimize_scalar(lambda n: -dlogL(n), bounds=(0.0, float(Nd)),
                        method="bounded", options={"xatol": 1e-6})
    ts = 2.0 * dlogL(h.x)
    if ts < 1e-9:
        return dlogL, 0.0, 0.0, Nd
    return dlogL, float(h.x), float(ts), Nd


def interval_profil(dlogL, ns_hat, Nd, ambang):
    """Rentang ns dengan 2*(lnL_max - lnL(ns)) <= ambang. Batas bawah >= 0."""
    if Nd == 0:
        return 0.0, 0.0
    Lmax = dlogL(ns_hat)

    def f(n):
        return 2.0 * (Lmax - dlogL(n)) - ambang

    bawah = 0.0
    if ns_hat > 0 and f(0.0) > 0:
        bawah = float(brentq(f, 0.0, ns_hat))
    hi = float(Nd)
    atas = hi if f(hi) < 0 else float(brentq(f, ns_hat, hi))
    return bawah, atas


# ------------------------------------------------ per musim
def analisis_musim(df, musim, M, seed, radius, nbin, faktor_sigma, sumber):
    baris = []
    for idx, m in enumerate(musim):
        d = df[df["season"] == m].reset_index(drop=True)
        B_event = pm.bangun_B_event(d, "gabungan", nbin)  # histogram musim itu
        for j, (nama, (ra0, dec0)) in enumerate(sumber.items()):
            s = pm.SumberTS(nama, ra0, dec0, d, B_event, len(d), radius, faktor_sigma)
            dl, ns_hat, ts_obs, Nd = dlogL_data(s)
            lo68, hi68 = interval_profil(dl, ns_hat, Nd, AMBANG_68)
            anak = np.random.SeedSequence([seed, 1000 + idx, j]).spawn(M)
            tsb = np.empty(M)
            for k in range(M):
                rng = np.random.default_rng(anak[k])
                tsb[k] = s.ts(rng.uniform(0.0, 360.0, size=s.n_pita))[0]
            p, kk, MM = st.p_value(ts_obs, tsb)
            baris.append({
                "musim": m, "sumber": nama, "N_event_musim": len(d),
                "N_dekat_radius": Nd, "TS_obs": ts_obs, "ns_hat": ns_hat,
                "ns_68_bawah": lo68, "ns_68_atas": hi68,
                "k": kk, "M": MM, "p_pra_trial": p,
                "sigma_satu_sisi": st.sigma_satu_sisi(p),
                "frac_TS_nol_pseudo": float(np.mean(tsb == 0.0)),
                "pemrosesan_ulang_2012_2015": m in MUSIM_PROSES_ULANG,
            })
            print(f"  {m:9s} {nama}: TS = {ts_obs:6.3f}, ns = {ns_hat:6.2f} "
                  f"[{lo68:.1f}, {hi68:.1f}], p = {p:.3g}")
    return pd.DataFrame(baris)


# ------------------------------------------------ gambar
def gambar_per_musim(tab, musim, sumber, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fg, ax = plt.subplots(2, len(sumber), figsize=(6 * len(sumber), 7), squeeze=False,
                          sharex=True)
    x = np.arange(len(musim))
    for j, nama in enumerate(sumber):
        t = tab[tab["sumber"] == nama].set_index("musim").loc[musim]
        a, b = ax[0, j], ax[1, j]
        for k, m in enumerate(musim):
            if m in MUSIM_PROSES_ULANG:
                for q in (a, b):
                    q.axvspan(k - 0.5, k + 0.5, color="#f0d9a8", alpha=0.5, lw=0)
        a.bar(x, t["TS_obs"], color="#7a8ba6")
        a.set_ylabel("TS per musim")
        a.set_title(nama, fontsize=11)
        lo = t["ns_hat"] - t["ns_68_bawah"]
        hi = t["ns_68_atas"] - t["ns_hat"]
        b.errorbar(x, t["ns_hat"], yerr=[lo, hi], fmt="o", color="crimson",
                   capsize=3, label="n_s hat dan interval 68%")
        b.axhline(0, color="#888", lw=0.8)
        b.set_ylabel("n_s hat per musim")
        b.set_xticks(x)
        b.set_xticklabels(musim, rotation=45, ha="right")
        b.legend(fontsize=8, loc="upper left")
    fg.suptitle("Analisis per musim (area kuning: pemrosesan ulang April 2012 - Mei 2015)",
                fontsize=11)
    fg.tight_layout()
    fg.savefig(path, dpi=200)


def gambar_histogram_ts(ts_bkg, nama_sumber, ts_obs, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fg, ax = plt.subplots(1, len(nama_sumber), figsize=(5.5 * len(nama_sumber), 4), squeeze=False)
    for j, n in enumerate(nama_sumber):
        a = ax[0, j]
        v = ts_bkg[:, j]
        a.hist(v[v > 0], bins=30, color="#7a8ba6")
        a.set_yscale("log")
        a.axvline(ts_obs[n], color="crimson", lw=2, label=f"TS data = {ts_obs[n]:.2f}")
        a.set_xlabel("TS (pseudo-experiment, hanya TS > 0)")
        a.set_ylabel("Jumlah pseudo-experiment")
        a.set_title(f"{n}  (TS = 0 pada {100 * np.mean(v == 0):.0f}% dari M = {len(v)})", fontsize=10)
        a.legend()
    fg.tight_layout()
    fg.savefig(path, dpi=200)


# ------------------------------------------------ utama
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(RAIZ / "dataverse_files" / "events"))
    ap.add_argument("--M", type=int, default=10000, help="pseudo-experiment gabungan")
    ap.add_argument("--M-musim", type=int, default=1000, help="pseudo-experiment per musim")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--radius", type=float, default=5.0)
    ap.add_argument("--nbin", type=int, default=40)
    ap.add_argument("--demo", action="store_true", help="data tiruan, BUKAN data nyata")
    ap.add_argument("--tanpa-simpan", action="store_true")
    a = ap.parse_args()

    tmp, folder = None, a.data
    if a.demo:
        tmp = tempfile.TemporaryDirectory()
        folder = tmp.name
        pm.data_demo(folder)
        print("MODE DEMO: data tiruan isotropik, BUKAN data nyata.")
    df, musim, cks = pm.muat_data(folder)
    sumber = pm.SUMBER
    nama = list(sumber)
    print(f"Dimuat {len(df):,} event dari {len(musim)} musim")

    # 1. Hasil gabungan 10 tahun: pakai ulang bila M dan seed sama
    tab_dir = RAIZ / "Results" / "Tables"
    f_json = tab_dir / "hasil_minimum_A2.json"
    f_npz = tab_dir / f"distribusi_ts_bkg_M{a.M}.npz"
    pakai_ulang = False
    if not a.demo and f_json.exists() and f_npz.exists():
        h0 = json.load(open(f_json, encoding="utf-8"))
        m0 = h0["metadata"]
        pakai_ulang = (m0["M"] == a.M and m0["seed_dasar"] == a.seed
                       and m0["radius_deg"] == a.radius and m0["nbin_sin_dec"] == a.nbin
                       and m0["B_delta"] == "gabungan" and m0["N_event_total"] == len(df))
    if pakai_ulang:
        print(f"Memakai ulang {f_json.name} dan {f_npz.name} (M dan seed sama).")
        hasil_gab = h0
        ts_bkg = np.load(f_npz)["ts_bkg"]
    else:
        print(f"Menghitung hasil gabungan (M = {a.M}) ...")
        hasil_gab, ts_bkg, _ = pm.jalankan(df, musim, cks, a.M, a.seed, a.radius,
                                           a.nbin, "gabungan", 1.0)

    # 2. Profil likelihood untuk data gabungan
    B_event = pm.bangun_B_event(df, "gabungan", a.nbin)
    ketidakpastian = {}
    for nm, (ra0, dec0) in sumber.items():
        s = pm.SumberTS(nm, ra0, dec0, df, B_event, len(df), a.radius, 1.0)
        dl, ns_hat, ts_obs, Nd = dlogL_data(s)
        lo68, hi68 = interval_profil(dl, ns_hat, Nd, AMBANG_68)
        lo90, hi90 = interval_profil(dl, ns_hat, Nd, AMBANG_90)
        ketidakpastian[nm] = {"TS_obs": ts_obs, "ns_hat": ns_hat,
                              "ns_68": [lo68, hi68], "ns_90": [lo90, hi90]}
        print(f"{nm}: TS = {ts_obs:.3f}, ns = {ns_hat:.2f}, "
              f"68% [{lo68:.2f}, {hi68:.2f}], 90% [{lo90:.2f}, {hi90:.2f}]")
        # kecocokan dengan hasil minimum (jaga satu sumber angka)
        ref = hasil_gab["sumber"][nm]["TS_obs"]
        if abs(ref - ts_obs) > 1e-6:
            print(f"  PERINGATAN: TS {ts_obs:.6f} berbeda dari hasil minimum {ref:.6f}")

    # 3. Per musim
    print(f"Analisis per musim (M per musim = {a.M_musim}) ...")
    tab_musim = analisis_musim(df, musim, a.M_musim, a.seed, a.radius, a.nbin, 1.0, sumber)

    hasil = {
        "gabungan_10_tahun": {
            "sumber": hasil_gab["sumber"], "dua_sumber": hasil_gab["dua_sumber"],
            "ketidakpastian_profil_likelihood": ketidakpastian,
            "catatan": "p-value dan sigma satu sisi; pasca-trial untuk dua sumber."},
        "per_musim_ringkas": {
            nm: tab_musim[tab_musim["sumber"] == nm][
                ["musim", "TS_obs", "ns_hat", "p_pra_trial"]].to_dict("records")
            for nm in nama},
        "metadata": {
            "waktu_jalan": datetime.now().isoformat(timespec="seconds"),
            "seed_dasar": a.seed, "M_gabungan": a.M, "M_per_musim": a.M_musim,
            "radius_deg": a.radius, "nbin_sin_dec": a.nbin,
            "ambang_profil": {"68%": AMBANG_68, "90%": AMBANG_90},
            "hasil_gabungan_dipakai_ulang": bool(pakai_ulang),
            "musim_pemrosesan_ulang": MUSIM_PROSES_ULANG,
            "versi": hasil_gab["metadata"]["versi"],
            "demo": bool(a.demo)},
    }

    if not a.tanpa_simpan:
        (RAIZ / "Results" / "Tables").mkdir(parents=True, exist_ok=True)
        (RAIZ / "Results" / "Figures").mkdir(parents=True, exist_ok=True)
        with open(tab_dir / "hasil_analisis_penuh_A2.json", "w", encoding="utf-8") as f:
            json.dump(hasil, f, indent=2, ensure_ascii=False, default=float)
        tab_musim.to_csv(tab_dir / "hasil_per_musim.csv", index=False)
        gambar_per_musim(tab_musim, musim, nama,
                         RAIZ / "Results" / "Figures" / "05_analisis_per_musim_A2.png")
        gambar_histogram_ts(ts_bkg, nama,
                            {n: ketidakpastian[n]["TS_obs"] for n in nama},
                            RAIZ / "Results" / "Figures" / "06_distribusi_ts_final_A2.png")
        print("Tersimpan di Results/Tables/ dan Results/Figures/")
    if tmp:
        tmp.cleanup()


if __name__ == "__main__":
    main()

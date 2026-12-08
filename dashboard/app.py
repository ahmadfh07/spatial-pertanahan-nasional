"""Dashboard Interaktif: Peta Prioritas Pertanahan Nasional (ATR/BPN)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Peta Prioritas Pertanahan Nasional",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "modeling" / "outputs"

SEG_ORDER = [
    "S1_PADAT_TRANSISI",
    "S2_DOMINAN_SHM",
    "S3_PRIORITAS_PTSL",
    "S4_PERKEBUNAN_HGU",
    "S5_HAK_PAKAI_AWAL",
    "G6_BELUM_TERPETAKAN",
    "G7_ANOMALI_AUDIT",
]

SEG_LABELS = {
    "S1_PADAT_TRANSISI": "S1: Padat Transisi (Penuntasan Sisa)",
    "S2_DOMINAN_SHM": "S2: Dominan SHM (Cakupan Peta Rendah)",
    "S3_PRIORITAS_PTSL": "S3: Dominan Belum Bersertifikat (Prioritas #1 PTSL)",
    "S4_PERKEBUNAN_HGU": "S4: Kantong Perkebunan Skala Besar (HGU)",
    "S5_HAK_PAKAI_AWAL": "S5: Kantong Aset Pemerintah / Hak Pakai (Pemetaan Awal)",
    "G6_BELUM_TERPETAKAN": "G6: Belum Terpetakan (Nol Persil)",
    "G7_ANOMALI_AUDIT": "G7: Anomali Data (Perlu Audit Spasial)",
}

SEG_SHORT = {
    "S1_PADAT_TRANSISI": "S1: Padat Transisi",
    "S2_DOMINAN_SHM": "S2: Dominan SHM",
    "S3_PRIORITAS_PTSL": "S3: Prioritas PTSL",
    "S4_PERKEBUNAN_HGU": "S4: Perkebunan HGU",
    "S5_HAK_PAKAI_AWAL": "S5: Hak Pakai Awal",
    "G6_BELUM_TERPETAKAN": "G6: Nol Persil",
    "G7_ANOMALI_AUDIT": "G7: Anomali Audit",
}

SEG_ORIGIN = {
    s: ("Di Luar Model" if s.startswith("G") else "Model (5 Klaster)")
    for s in SEG_ORDER
}

# Palet Tableau 10 (bersih, natural, bebas neon/ungu)
SEG_COLORS = {
    "S1_PADAT_TRANSISI": "#4e79a7",
    "S2_DOMINAN_SHM": "#59a14f",
    "S3_PRIORITAS_PTSL": "#f28e2b",
    "S4_PERKEBUNAN_HGU": "#76b7b2",
    "S5_HAK_PAKAI_AWAL": "#9c755f",
    "G6_BELUM_TERPETAKAN": "#bab0ac",
    "G7_ANOMALI_AUDIT": "#e15759",
}

SEG_DARK_COLORS = {
    "S1_PADAT_TRANSISI": "#2c4d75",
    "S2_DOMINAN_SHM": "#366c2f",
    "S3_PRIORITAS_PTSL": "#b85d0a",
    "S4_PERKEBUNAN_HGU": "#3b7b76",
    "S5_HAK_PAKAI_AWAL": "#634839",
    "G6_BELUM_TERPETAKAN": "#6e6560",
    "G7_ANOMALI_AUDIT": "#a62b2d",
}

RIGHT_COLORS = {
    "Hak Milik": "#4e79a7",
    "Kosong": "#f28e2b",
    "HGU": "#59a14f",
    "Hak Pakai": "#9c755f",
    "HGB": "#edc948",
    "Lainnya": "#bab0ac",
}

CLUSTER_TO_SEG = {
    2: "S1_PADAT_TRANSISI",
    4: "S2_DOMINAN_SHM",
    1: "S3_PRIORITAS_PTSL",
    3: "S4_PERKEBUNAN_HGU",
    0: "S5_HAK_PAKAI_AWAL",
}


@st.cache_data(show_spinner="Memuat data 79.842 desa...")
def load_desa_data() -> pd.DataFrame:
    df = pd.read_csv(OUT_DIR / "desa_tipologi_final.csv", dtype={"kode8": str})
    df["kode8"] = df["kode8"].str.zfill(8)
    df["segment_short"] = df["segment_code"].map(SEG_SHORT)
    return df


@st.cache_data
def load_kab_data() -> pd.DataFrame:
    return pd.read_csv(OUT_DIR / "kabupaten_prioritas.csv")


@st.cache_data
def load_summaries() -> dict:
    summaries = {}
    for step in (1, 2, 3, 4, 5):
        with open(OUT_DIR / f"step{step}_summary.json", encoding="utf-8") as f:
            summaries[f"step{step}"] = json.load(f)
    return summaries


@st.cache_data
def load_indonesia_geojson(mtime: float) -> dict:
    _ = mtime
    geo_path = ROOT / "dashboard" / "indonesia_34_prov.geojson"
    with open(geo_path, encoding="utf-8") as f:
        return json.load(f)


def compute_geojson_bounds(geojson: dict, provinces: list[str]) -> tuple[list[float], list[float]]:
    default_lon, default_lat = [94.5, 141.5], [-11.5, 6.5]
    if not provinces:
        return default_lon, default_lat

    target = set(provinces)
    lons: list[float] = []
    lats: list[float] = []
    for feat in geojson.get("features", []):
        if feat.get("properties", {}).get("provinsi") not in target:
            continue
        geom = feat.get("geometry", {})
        polys = [geom["coordinates"]] if geom.get("type") == "Polygon" else geom.get("coordinates", [])
        for poly in polys:
            for ring in poly:
                for lon, lat in ring:
                    lons.append(lon)
                    lats.append(lat)

    if not lons or not lats:
        return default_lon, default_lat

    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    span_lon = max(max_lon - min_lon, 0.1)
    span_lat = max(max_lat - min_lat, 0.1)
    pad_lon = max(span_lon * 0.35, 0.8)
    pad_lat = max(span_lat * 0.35, 0.8)

    half_lon = max((span_lon + 2 * pad_lon) / 2.0, 3.5)
    half_lat = max((span_lat + 2 * pad_lat) / 2.0, 2.0)
    mid_lon = (min_lon + max_lon) / 2.0
    mid_lat = (min_lat + max_lat) / 2.0

    return (
        [max(default_lon[0], mid_lon - half_lon), min(default_lon[1], mid_lon + half_lon)],
        [max(default_lat[0], mid_lat - half_lat), min(default_lat[1], mid_lat + half_lat)],
    )


desa_df = load_desa_data()
kab_df = load_kab_data()
summaries = load_summaries()
indo_geojson = load_indonesia_geojson(
    (ROOT / "dashboard" / "indonesia_34_prov.geojson").stat().st_mtime
)

# --- Sidebar Filters ---
st.sidebar.title("Filter Wilayah")

all_provinces = sorted(desa_df["provinsi"].dropna().unique().tolist())
sel_provs = st.sidebar.multiselect(
    "Provinsi (kosong = seluruh Indonesia)",
    options=all_provinces,
    default=[],
)

kab_scope = kab_df if not sel_provs else kab_df[kab_df["provinsi"].isin(sel_provs)]
kab_options_df = kab_scope[["kab_key", "kabupaten", "provinsi"]].sort_values(["provinsi", "kabupaten"])
kab_display_map = {
    row["kab_key"]: f"{row['kabupaten']} ({row['provinsi']})"
    for _, row in kab_options_df.iterrows()
}
sel_kabs = st.sidebar.multiselect(
    "Kabupaten/Kota (opsional)",
    options=list(kab_display_map.keys()),
    format_func=lambda k: kab_display_map[k],
    default=[],
)

with st.sidebar.expander("Filter Lanjutan (Opsional)", expanded=False):
    sel_segs = st.multiselect(
        "Kategori (5 Klaster + 2 Grup)",
        options=SEG_ORDER,
        format_func=lambda s: SEG_SHORT[s],
        default=SEG_ORDER,
    )
    sel_tipe = st.radio(
        "Tipe Wilayah",
        options=["Semua", "Desa", "Kelurahan"],
        horizontal=True,
    )
    sel_overshoot = st.selectbox(
        "Status Cek Batas Peta",
        options=["Semua", "Perlu Cek Batas (>100% Luas Desa)", "Batas Normal (<=100%)"],
    )

st.sidebar.divider()
st.sidebar.info(
    "**Ringkasan Data**\n"
    "- Sumber: Data Pertanahan Nasional (`desa.xlsx`, Okt 2026)\n"
    "- Cakupan: **79.842** desa/kelurahan di **34** provinsi\n"
    "- Klasifikasi: **5 Klaster Model** (`77.770` desa) + **2 Grup di Luar Model** (`2.072` desa)"
)

# Apply Filters
mask = pd.Series(True, index=desa_df.index)
if sel_provs:
    mask &= desa_df["provinsi"].isin(sel_provs)
if sel_kabs:
    mask &= desa_df["kab_key"].isin(sel_kabs)
if sel_segs:
    mask &= desa_df["segment_code"].isin(sel_segs)
else:
    mask &= False
if sel_tipe != "Semua":
    mask &= desa_df["tipe"] == sel_tipe
if sel_overshoot == "Perlu Cek Batas (>100% Luas Desa)":
    mask &= desa_df["is_overshoot"] == True  # noqa: E712
elif sel_overshoot == "Batas Normal (<=100%)":
    mask &= desa_df["is_overshoot"] == False  # noqa: E712

flt = desa_df.loc[mask]

# --- Header & 4 KPI Metrics ---
st.title("Peta Prioritas Pertanahan Nasional")
st.caption(
    "Dashboard Pemetaan & Prioritas Program ATR/BPN untuk 79.842 Desa/Kelurahan se-Indonesia (Snapshot Okt 2026)"
)

n_total = len(flt)
n_s3 = int((flt["segment_code"] == "S3_PRIORITAS_PTSL").sum())
n_g6 = int((flt["segment_code"] == "G6_BELUM_TERPETAKAN").sum())
n_g7 = int((flt["segment_code"] == "G7_ANOMALI_AUDIT").sum())
n_ov = int(flt["is_overshoot"].sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Desa Terfilter", f"{n_total:,}", f"{n_total / len(desa_df) * 100:.1f}% dari nasional")
c2.metric(
    "Prioritas #1 PTSL (S3)",
    f"{n_s3:,}",
    f"{(n_s3 / n_total * 100) if n_total else 0:.1f}% terfilter",
)
c3.metric(
    "Belum Terpetakan — 0 Bidang (G6)",
    f"{n_g6:,}",
    f"{(n_g6 / n_total * 100) if n_total else 0:.1f}% (di luar model)",
)
c4.metric(
    "Perlu Audit Peta (G7 + Cek Batas)",
    f"{n_g7 + n_ov:,}",
    f"{n_g7:,} anomali + {n_ov:,} cek batas",
)

if n_total == 0:
    st.warning("Tidak ada desa yang cocok dengan kombinasi filter saat ini. Ubah filter di sidebar.")
    st.stop()

# --- 3 Main Tabs ---
tab1, tab2, tab3 = st.tabs([
    "Peta & Ringkasan Nasional",
    "Prioritas Kabupaten (Kantah)",
    "Cek Status Desa",
])

# ==============================================================================
# TAB 1: PETA & RINGKASAN NASIONAL
# ==============================================================================
with tab1:
    st.subheader("Peta Sebaran 5 Klaster & 2 Grup di Luar Model")

    map_view_labels = {
        "DOMINANT": "Dominasi per Provinsi (5 Klaster + 2 Grup)",
        "S1_PADAT_TRANSISI": "Klaster S1 — Padat Transisi",
        "S2_DOMINAN_SHM": "Klaster S2 — Dominan SHM",
        "S3_PRIORITAS_PTSL": "Klaster S3 — Prioritas #1 PTSL",
        "S4_PERKEBUNAN_HGU": "Klaster S4 — Perkebunan HGU",
        "S5_HAK_PAKAI_AWAL": "Klaster S5 — Hak Pakai Awal",
        "G6_BELUM_TERPETAKAN": "Grup G6 (Non-Model) — Nol Persil",
        "G7_ANOMALI_AUDIT": "Grup G7 (Non-Model) — Anomali Audit",
    }
    col_map1, col_map2 = st.columns([2.2, 1.3])
    map_view = col_map1.selectbox(
        "Tampilan Peta:",
        options=["DOMINANT"] + SEG_ORDER,
        format_func=lambda k: map_view_labels[k],
    )
    map_metric = col_map2.radio(
        "Satuan Warna:",
        options=["Persentase (%)", "Jumlah Desa"],
        horizontal=True,
        disabled=(map_view == "DOMINANT"),
    )

    prov_ct_map = pd.crosstab(flt["provinsi"], flt["segment_code"]).reindex(
        index=all_provinces, columns=SEG_ORDER, fill_value=0
    )
    prov_tot_map = prov_ct_map.sum(axis=1)
    prov_pct_map = prov_ct_map.div(prov_tot_map.replace(0, np.nan), axis=0).fillna(0.0) * 100.0
    dom_seg_series = prov_ct_map.idxmax(axis=1)

    model_segs = [s for s in SEG_ORDER if not s.startswith("G")]
    non_model_segs = [s for s in SEG_ORDER if s.startswith("G")]

    hover_texts = []
    for p in all_provinces:
        tot_p = int(prov_tot_map.loc[p])
        if tot_p == 0:
            hover_texts.append(f"<b>{p}</b><br>Tidak ada desa terfilter")
            continue
        dom_s = dom_seg_series.loc[p]
        lines = [
            f"<b>{p}</b> ({tot_p:,} desa)",
            f"Dominan: <b>{SEG_SHORT[dom_s]}</b> ({prov_pct_map.loc[p, dom_s]:.1f}%)",
            "",
            "<b>5 Klaster (Model):</b>",
        ]
        for s in model_segs:
            cnt_s = int(prov_ct_map.loc[p, s])
            pct_s = float(prov_pct_map.loc[p, s])
            lines.append(f"• {SEG_SHORT[s]}: {cnt_s:,} ({pct_s:.1f}%)")
        lines.append("<b>2 Grup di Luar Model:</b>")
        for s in non_model_segs:
            cnt_s = int(prov_ct_map.loc[p, s])
            pct_s = float(prov_pct_map.loc[p, s])
            lines.append(f"• {SEG_SHORT[s]}: {cnt_s:,} ({pct_s:.1f}%)")
        hover_texts.append("<br>".join(lines))

    map_df = pd.DataFrame({
        "provinsi": all_provinces,
        "total": prov_tot_map.to_numpy(),
        "dom_seg": dom_seg_series.to_numpy(),
        "hover": hover_texts,
    })

    fig_map = go.Figure()
    empty_df = map_df[map_df["total"] == 0]
    if not empty_df.empty:
        fig_map.add_trace(
            go.Choropleth(
                geojson=indo_geojson,
                locations=empty_df["provinsi"],
                featureidkey="properties.provinsi",
                z=[1] * len(empty_df),
                colorscale=[[0, "#e2e8f0"], [1, "#e2e8f0"]],
                showscale=False,
                showlegend=False,
                marker_line_color="#ffffff",
                marker_line_width=0.8,
                text=empty_df["hover"],
                hovertemplate="%{text}<extra></extra>",
            )
        )

    active_df = map_df[map_df["total"] > 0]
    if map_view == "DOMINANT":
        for seg_code in SEG_ORDER:
            sub = active_df[active_df["dom_seg"] == seg_code]
            if sub.empty:
                continue
            hex_c = SEG_COLORS[seg_code]
            fig_map.add_trace(
                go.Choropleth(
                    geojson=indo_geojson,
                    locations=sub["provinsi"],
                    featureidkey="properties.provinsi",
                    z=[1] * len(sub),
                    colorscale=[[0, hex_c], [1, hex_c]],
                    showscale=False,
                    showlegend=True,
                    name=f"{SEG_SHORT[seg_code]} ({len(sub)} prov)",
                    marker_line_color="#ffffff",
                    marker_line_width=0.8,
                    text=sub["hover"],
                    hovertemplate="%{text}<extra></extra>",
                )
            )
    else:
        if map_metric == "Persentase (%)":
            z_vals = prov_pct_map.loc[active_df["provinsi"], map_view].to_numpy()
            cb_title = f"{SEG_SHORT[map_view]} (%)"
        else:
            z_vals = prov_ct_map.loc[active_df["provinsi"], map_view].to_numpy()
            cb_title = f"Jumlah Desa {SEG_SHORT[map_view]}"

        fig_map.add_trace(
            go.Choropleth(
                geojson=indo_geojson,
                locations=active_df["provinsi"],
                featureidkey="properties.provinsi",
                z=z_vals,
                colorscale=[
                    [0.0, "#f8fafc"],
                    [0.5, SEG_COLORS[map_view]],
                    [1.0, SEG_DARK_COLORS[map_view]],
                ],
                colorbar=dict(title=cb_title, thickness=14, len=0.75),
                marker_line_color="#ffffff",
                marker_line_width=0.8,
                text=active_df["hover"],
                hovertemplate="%{text}<extra></extra>",
            )
        )

    zoom_provs = sel_provs if sel_provs else (sorted(flt["provinsi"].dropna().unique().tolist()) if sel_kabs else [])
    lon_range, lat_range = compute_geojson_bounds(indo_geojson, zoom_provs)
    fig_map.update_geos(
        projection_type="mercator",
        lonaxis_range=lon_range,
        lataxis_range=lat_range,
        visible=False,
        bgcolor="#f8fafc",
        showframe=True,
        framecolor="#e2e8f0",
    )
    fig_map.update_layout(
        height=450,
        margin=dict(l=0, r=0, t=30, b=0),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="center",
            x=0.5,
            font=dict(size=11),
        ),
    )
    st.plotly_chart(fig_map, width="stretch")
    st.caption(
        "Arahkan kursor ke provinsi untuk melihat rincian **5 Klaster Model (S1–S5)** dan **2 Grup di Luar Model (G6–G7)**. "
        "Gunakan dropdown *Tampilan Peta* untuk mewarnai provinsi per klaster atau per grup G6/G7."
    )
    st.divider()

    seg_counts = flt["segment_code"].value_counts().reindex(SEG_ORDER, fill_value=0)
    policy_map = (
        desa_df.drop_duplicates("segment_code")
        .set_index("segment_code")["arahan_kebijakan"]
    )
    seg_summary_df = pd.DataFrame({
        "segment_code": SEG_ORDER,
        "Kategori": [SEG_SHORT[s] for s in SEG_ORDER],
        "Asal": [SEG_ORIGIN[s] for s in SEG_ORDER],
        "Jumlah Desa": [int(seg_counts[s]) for s in SEG_ORDER],
        "Persen (%)": [round(seg_counts[s] / n_total * 100.0, 2) for s in SEG_ORDER],
        "Rekomendasi Aksi BPN": [str(policy_map.loc[s]) for s in SEG_ORDER],
    })

    col_left, col_right = st.columns([1.0, 1.35])
    with col_left:
        st.subheader("Jumlah Desa per Kategori")
        plot_seg = seg_summary_df.iloc[::-1]
        fig_nat = go.Figure(
            go.Bar(
                x=plot_seg["Jumlah Desa"],
                y=plot_seg["Kategori"],
                orientation="h",
                marker_color=[SEG_COLORS[s] for s in plot_seg["segment_code"]],
                text=[f"{n:,} ({p:.1f}%)" for n, p in zip(plot_seg["Jumlah Desa"], plot_seg["Persen (%)"])],
                textposition="outside",
                customdata=np.stack([plot_seg["Asal"], plot_seg["Rekomendasi Aksi BPN"]], axis=-1),
                hovertemplate=(
                    "<b>%{y}</b> (%{customdata[0]})<br>"
                    "Jumlah: %{x:,} desa<br>"
                    "Aksi BPN: %{customdata[1]}<extra></extra>"
                ),
            )
        )
        fig_nat.update_layout(
            height=360,
            margin=dict(l=10, r=70, t=10, b=20),
            xaxis_title="Jumlah Desa / Kelurahan",
            yaxis_title="",
            xaxis=dict(range=[0, max(plot_seg["Jumlah Desa"].max() * 1.28, 10)]),
        )
        st.plotly_chart(fig_nat, width="stretch")

    with col_right:
        st.subheader("Panduan Aksi BPN per Kategori")
        st.dataframe(
            seg_summary_df[["Kategori", "Asal", "Jumlah Desa", "Persen (%)", "Rekomendasi Aksi BPN"]],
            width="stretch",
            hide_index=True,
        )

# ==============================================================================
# TAB 2: PRIORITAS KABUPATEN (KANTAH)
# ==============================================================================
with tab2:
    st.subheader("Daftar Prioritas Kantor Pertanahan (Kabupaten/Kota)")

    k_flt = kab_df.copy()
    if sel_provs:
        k_flt = k_flt[k_flt["provinsi"].isin(sel_provs)]
    if sel_kabs:
        k_flt = k_flt[k_flt["kab_key"].isin(sel_kabs)]

    if k_flt.empty:
        st.info("Tidak ada kabupaten/kota yang cocok dengan filter wilayah saat ini.")
    else:
        col_m1, col_m2 = st.columns([2.2, 1.0])
        mission = col_m1.radio(
            "Pilih Misi Prioritas:",
            options=[
                "Percepatan Sertifikasi PTSL (S3)",
                "Pemetaan dari Nol — 0 Bidang (G6)",
                "Audit Kualitas Peta (G7 + Cek Batas)",
            ],
            horizontal=True,
        )
        top_n = col_m2.slider("Tampilkan Top Kabupaten/Kota:", min_value=5, max_value=30, value=10, step=5)

        if "PTSL" in mission:
            rank_col, pct_col, bar_col, label_txt = (
                "S3_PRIORITAS_PTSL",
                "S3_PRIORITAS_PTSL_pct",
                SEG_COLORS["S3_PRIORITAS_PTSL"],
                "Jumlah Desa Prioritas PTSL (S3)",
            )
            k_sorted = k_flt.sort_values([rank_col, pct_col], ascending=[False, False])
        elif "Pemetaan dari Nol" in mission:
            rank_col, pct_col, bar_col, label_txt = (
                "G6_BELUM_TERPETAKAN",
                "G6_BELUM_TERPETAKAN_pct",
                SEG_COLORS["G6_BELUM_TERPETAKAN"],
                "Jumlah Desa Belum Terpetakan — 0 Bidang (G6)",
            )
            k_sorted = k_flt.sort_values([rank_col, pct_col], ascending=[False, False])
        else:
            rank_col, pct_col, bar_col, label_txt = (
                "n_audit_total",
                None,
                SEG_COLORS["G7_ANOMALI_AUDIT"],
                "Total Desa Perlu Audit Peta (G7 + Cek Batas)",
            )
            k_sorted = k_flt.sort_values(["G7_ANOMALI_AUDIT", "n_audit_total"], ascending=[False, False])

        top_k = k_sorted.head(top_n).iloc[::-1]
        y_k = [f"{r['kabupaten']} ({r['provinsi']})" for _, r in top_k.iterrows()]
        if pct_col:
            txt_k = [f"{int(r[rank_col])} desa ({r[pct_col]:.1f}%)" for _, r in top_k.iterrows()]
        else:
            txt_k = [f"{int(r['G7_ANOMALI_AUDIT'])} anomali + {int(r['n_overshoot'])} cek batas" for _, r in top_k.iterrows()]

        fig_kab = go.Figure(
            go.Bar(
                x=top_k[rank_col],
                y=y_k,
                orientation="h",
                marker_color=bar_col,
                text=txt_k,
                textposition="outside",
                hovertemplate="<b>%{y}</b><br>" + label_txt + ": %{x:,}<extra></extra>",
            )
        )
        fig_kab.update_layout(
            height=max(340, 32 * len(top_k) + 80),
            margin=dict(l=10, r=130, t=20, b=30),
            xaxis_title=label_txt,
            xaxis=dict(range=[0, max(top_k[rank_col].max() * 1.35, 10)]),
        )
        st.plotly_chart(fig_kab, width="stretch")

        st.subheader(f"Tabel Prioritas Kabupaten/Kota ({len(k_sorted):,} wilayah)")
        kab_display = pd.DataFrame({
            "Kabupaten/Kota": k_sorted["kabupaten"],
            "Provinsi": k_sorted["provinsi"],
            "Total Desa": k_sorted["total_desa"],
            "S3 Prioritas PTSL": k_sorted["S3_PRIORITAS_PTSL"],
            "% PTSL": k_sorted["S3_PRIORITAS_PTSL_pct"],
            "S1 Padat Transisi": k_sorted["S1_PADAT_TRANSISI"],
            "S2 Dominan SHM": k_sorted["S2_DOMINAN_SHM"],
            "G6 Nol Persil": k_sorted["G6_BELUM_TERPETAKAN"],
            "Perlu Audit": k_sorted["n_audit_total"],
            "Kategori Dominan": k_sorted["dominant_segment"].map(SEG_SHORT),
        })
        st.dataframe(kab_display, width="stretch", hide_index=True)

        st.download_button(
            label="Unduh Data Prioritas Kabupaten/Kota (CSV)",
            data=k_sorted.to_csv(index=False).encode("utf-8"),
            file_name="kabupaten_prioritas_filtered.csv",
            mime="text/csv",
        )

# ==============================================================================
# TAB 3: CEK STATUS DESA
# ==============================================================================
with tab3:
    st.subheader("Cek Profil & Rekomendasi per Desa / Kelurahan")

    q = st.text_input(
        "Cari nama desa/kelurahan, kecamatan, kabupaten, provinsi, atau kode 8 digit (contoh: Arjowilangun, Mulupan, 06010903):",
        value="",
    ).strip()

    if q:
        q_low = q.lower()
        search_mask = (
            flt["kode8"].str.lower().str.contains(q_low, regex=False, na=False)
            | flt["nama"].str.lower().str.contains(q_low, regex=False, na=False)
            | flt["kecamatan"].str.lower().str.contains(q_low, regex=False, na=False)
            | flt["kabupaten"].str.lower().str.contains(q_low, regex=False, na=False)
            | flt["provinsi"].str.lower().str.contains(q_low, regex=False, na=False)
        )
        res_df = flt.loc[search_mask]
    else:
        res_df = flt

    if len(res_df) == 0:
        st.info("Tidak ada desa yang cocok dengan kata kunci pencarian tersebut.")
    else:
        pick_candidates = res_df.head(100)
        option_labels = {
            row["kode8"]: f"{row['kode8']} — {row['nama']} ({row['tipe']}, {row['kabupaten']}, {row['provinsi']})"
            for _, row in pick_candidates.iterrows()
        }
        chosen_k8 = st.selectbox(
            "Pilih desa/kelurahan untuk melihat Kartu Profil:",
            options=list(option_labels.keys()),
            format_func=lambda k: option_labels[k],
        )
        v = res_df[res_df["kode8"] == chosen_k8].iloc[0]

        st.markdown(f"#### {v['nama']} ({v['tipe']}) — Kode `{v['kode8']}`")
        st.caption(f"Kec. {v['kecamatan']}, {v['kabupaten']}, {v['provinsi']}")

        seg_code_v = str(v["segment_code"])
        callout_msg = (
            f"**Kategori:** {SEG_SHORT[seg_code_v]} (*{SEG_ORIGIN[seg_code_v]}*)  \n"
            f"**Rekomendasi Aksi BPN:** {v['arahan_kebijakan']}"
        )
        if seg_code_v in ("S3_PRIORITAS_PTSL", "G6_BELUM_TERPETAKAN", "G7_ANOMALI_AUDIT"):
            st.warning(callout_msg)
        elif seg_code_v == "S2_DOMINAN_SHM":
            st.success(callout_msg)
        else:
            st.info(callout_msg)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Luas Desa", f"{v['luas_desa'] / 10000.0:,.1f} ha")
        m2.metric("Bidang Terpetakan", f"{int(v['jumlah_persil']):,} bidang")
        m3.metric("Cakupan Peta", f"{v['coverage'] * 100:.1f}%" if pd.notna(v["coverage"]) else "N/A")
        m4.metric("Cakupan RDTR", f"{v['rdtr_share'] * 100:.1f}%" if pd.notna(v["rdtr_share"]) else "Belum ada")

        if v["jumlah_persil"] > 0 and pd.notna(v["hak_milik_share_luas"]):
            other_sh = max(
                0.0,
                1.0
                - (
                    float(v["hak_milik_share_luas"])
                    + float(v["kosong_share_luas"])
                    + float(v["hgu_share_luas"])
                    + float(v["hak_pakai_share_luas"])
                    + float(v["hgb_share_luas"])
                ),
            )
            shares_v = pd.DataFrame({
                "Hak": ["Hak Milik", "Kosong", "HGU", "Hak Pakai", "HGB", "Lainnya"],
                "Hak Tanah": [
                    "Hak Milik (SHM)",
                    "Belum Bersertifikat (Kosong)",
                    "HGU",
                    "Hak Pakai",
                    "HGB",
                    "Lainnya (<1%)",
                ],
                "Proporsi (%)": [
                    float(v["hak_milik_share_luas"]) * 100.0,
                    float(v["kosong_share_luas"]) * 100.0,
                    float(v["hgu_share_luas"]) * 100.0,
                    float(v["hak_pakai_share_luas"]) * 100.0,
                    float(v["hgb_share_luas"]) * 100.0,
                    other_sh * 100.0,
                ],
            }).iloc[::-1]
            fig_v = go.Figure(
                go.Bar(
                    x=shares_v["Proporsi (%)"],
                    y=shares_v["Hak Tanah"],
                    orientation="h",
                    marker_color=[RIGHT_COLORS[k] for k in shares_v["Hak"]],
                    text=[f"{x:.1f}%" for x in shares_v["Proporsi (%)"]],
                    textposition="outside",
                )
            )
            fig_v.update_layout(
                height=240,
                margin=dict(l=10, r=55, t=30, b=10),
                title="Komposisi Luas Hak Tanah di Desa Ini (%)",
                xaxis=dict(range=[0, 114]),
            )
            st.plotly_chart(fig_v, width="stretch")
        else:
            st.info("Desa ini memiliki **0 bidang terpetakan** atau masuk daftar **audit anomali**, sehingga komposisi hak tanah tidak dihitung.")

        yr_txt = f"{int(v['tahun_median'])}" if pd.notna(v["tahun_median"]) else "Belum ada data tahun sertifikat"
        batas_txt = "Perlu cek batas (>100% luas desa)" if bool(v["is_overshoot"]) else "Normal (<=100% luas desa)"
        st.caption(f"Tahun Median Sertifikat: **{yr_txt}** | Status Batas Peta: **{batas_txt}**")

        st.divider()
        st.caption(f"Menampilkan 100 baris pertama dari **{len(res_df):,}** desa/kelurahan hasil pencarian.")
        res_top = res_df.head(100)
        desa_table = pd.DataFrame({
            "Kode": res_top["kode8"],
            "Nama Desa/Kel": res_top["nama"],
            "Tipe": res_top["tipe"],
            "Kecamatan": res_top["kecamatan"],
            "Kabupaten/Kota": res_top["kabupaten"],
            "Provinsi": res_top["provinsi"],
            "Kategori": res_top["segment_short"],
            "Jumlah Bidang": res_top["jumlah_persil"],
            "% SHM": (res_top["hak_milik_share_luas"] * 100.0).round(1),
            "% Belum Bersertifikat": (res_top["kosong_share_luas"] * 100.0).round(1),
        })
        st.dataframe(desa_table, width="stretch", hide_index=True)

        export_limit = min(len(res_df), 50000)
        st.download_button(
            label=f"Unduh Hasil Pencarian ({export_limit:,} baris pertama, CSV)",
            data=res_df.head(export_limit).to_csv(index=False).encode("utf-8"),
            file_name="desa_tipologi_filtered.csv",
            mime="text/csv",
        )

# ==============================================================================
# CATATAN METODOLOGI & VALIDASI TEKNIS (TERLIPAT DI BAGIAN BAWAH)
# ==============================================================================
st.divider()
with st.expander("Catatan Metodologi & Validasi Teknis (Untuk Tim Teknis / Akademik)", expanded=False):
    s2 = summaries["step2"]
    s3 = summaries["step3"]
    s4 = summaries["step4"]
    sil_k5 = next(r["silhouette_10k"] for r in s2["kmeans_metrics"] if r["k"] == 5)
    prov_assoc = next(a for a in s4["associations"] if a["variabel"] == "provinsi")

    v1, v2, v3, v4, v5 = st.columns(5)
    v1.metric("Silhouette K-Means (k=5)", f"{sil_k5:.3f}", "Dipilih di rentang k=3..6")
    v2.metric("Multi-Seed ARI (10x)", f"{s3['multi_seed']['k5']['ari_mean']:.3f}", "Min 0.972")
    v3.metric("Bootstrap ARI (20x)", f"{s3['bootstrap']['k5']['boot_ari_mean']:.3f}", f"{s3['village_stability_k5']['pct_exact_100']:.1f}% tepat 20/20")
    v4.metric("Cramér's V Provinsi", f"{prov_assoc['cramers_v_corr']:.3f}", f"NMI {prov_assoc['nmi']:.3f} (bukan fotokopi)")
    v5.metric("Variant A vs B (ARI)", f"{s3['variant_a_vs_b']['k5']['ari_A_vs_B']:.3f}", "HGU/Kosong/Pakai >93% stabil")

    mp_df = pd.DataFrame(s4["master_profile"])
    mp_df["segment_code"] = mp_df["cluster_id"].map(CLUSTER_TO_SEG)
    mp_df["Kategori"] = mp_df["segment_code"].map(SEG_SHORT)
    mp_df = mp_df.sort_values("segment_code")

    profile_display = pd.DataFrame({
        "Kategori": mp_df["Kategori"],
        "Jumlah Desa": mp_df["n_desa"],
        "% dari Model": mp_df["pct_fit"],
        "% Kelurahan": mp_df["Kelurahan%"],
        "Median Luas (ha)": mp_df["med_luas_ha"],
        "Median Bidang": mp_df["med_persil"],
        "Median Cakupan": mp_df["med_coverage"],
        "% Cek Batas": mp_df["overshoot%"],
        "Median SHM (%)": mp_df["med_SHM%"],
        "Median Belum Sertifikat (%)": mp_df["med_Kosong%"],
        "Median HGU (%)": mp_df["med_HGU%"],
        "Median Hak Pakai (%)": mp_df["med_Pakai%"],
        "% Punya RDTR": mp_df["rdtr_has%"],
        "Tahun Median": mp_df["med_tahun_median"],
    })
    st.markdown("#### Profil Median 5 Klaster Model (S1–S5)")
    st.dataframe(profile_display, width="stretch", hide_index=True)

    st.markdown(
        """
#### Ringkasan Alur Analisis (CRISP-DM)
1. **Business & Data Understanding:** Audit `data/desa.xlsx` (`79.842` baris × `33` kolom) & verifikasi identitas struktural hak tanah (`pre_processing/master.ipynb`).
2. **Data Preparation (`data/clustering_ready/`):** Pembuatan fitur komposisi *size-neutral*, transformasi akar kuadrat (*Hellinger*), dan penskalaan 5 DoF (`77.770` desa layak model).
3. **Modeling:** Pemetaan 2D (**PCA**), pengecekan klaster otomatis (**HDBSCAN** yang menemukan kontinum utama + kantong HGU & Hak Pakai), lalu segmentasi kebijakan **`K-Means (k = 5)`** (**Silhouette 0,294**).
4. **Evaluation:** Uji ketahanan (*multi-seed*, *bootstrap*, Variant A vs B), uji bias geografis, profiling 5 segmen, serta uji hipotesis banjir & RDTR (**Spearman `rho = -0,021`** membantah dugaan bahwa tanah kosong disebabkan oleh risiko banjir).
5. **Deployment:** Rekonsiliasi penuh **79.842 desa** (`5` klaster model + `1.950` `G6` nol persil + `122` `G7` anomali audit) serta agregasi ke **506 kabupaten/kota**.

#### 4 Batasan Jujur (*Honest Limitations*)
1. **Spektrum Kontinu, bukan Pulau Terpisah:** `S1`–`S2`–`S3` adalah batas kebijakan di atas gradasi SHM ↔ Kosong (terlihat di PCA & HDBSCAN), sedangkan `S4 (HGU)` dan `S5 (Hak Pakai)` membentuk kantong kepadatan nyata.
2. **Sensitivitas Pilihan Desain:** Batas zona transisi `S1` bergeser jika ukuran desa & usia registrasi dimasukkan (**Variant B**, `ARI = 0,645`), dan hasil akan berbeda jika memakai rasio *jumlah persil* alih-alih *luas persil* (`rho = 0,621`).
3. **Ambiguitas Banjir Nol (`21,8%` desa):** Nilai nol banjir bersifat regional sehingga tidak dipakai dalam pemodelan dan **tidak boleh** diklaim sebagai bukti bebas banjir.
4. **Kunci Kabupaten & Asumsi Kolom:** `kab_key` masih membagi Kab. Bogor ke dua kode lama, dan arti pasti beberapa kolom sumber (`kosong`, satuan $m^2$, `rdtr_luas`, `banjir_*`, `tahun_*`) menunggu konfirmasi final pemilik data.
"""
    )

import streamlit as st
import pandas as pd
import plotly.express as px

# ======================================
# 1. Inisialisasi Session State (PENTING!)
# ======================================
if 'dashboard_processed' not in st.session_state:
    st.session_state.dashboard_processed = False
# Tidak perlu mengelola search_term di session_state lagi, biarkan widget yang mengembalikan nilainya

# ======================================
# Layout Wide
# ======================================
st.set_page_config(layout="wide")

# ======================================
# Judul Aplikasi
# ======================================
st.markdown("<h2 style='text-align:center;'>📊 Dashboard Absensi - Pilih Sheet & Tanggal</h2>", unsafe_allow_html=True)
st.write("")

# ======================================
# CARD TENGAH UNTUK UPLOAD & FORM
# ======================================
st.markdown(
    """
    <div style='
        background: #f7f7f7;
        padding: 25px;
        border-radius: 12px;
        width: 60%;
        margin: auto;
        box-shadow: 0px 3px 10px rgba(0,0,0,0.08);
    '>
    """,
    unsafe_allow_html=True
)

# ======================================
# Upload File Excel
# ======================================
uploaded_file = st.file_uploader("📂 Upload file Excel", type=["xlsx"])

if uploaded_file:
    xls = pd.ExcelFile(uploaded_file)
    sheet_list = xls.sheet_names

    col_ui1, col_ui2 = st.columns(2)

    with col_ui1:
        selected_sheet = st.selectbox("📄 Pilih Sheet:", sheet_list)

    with col_ui2:
        selected_date = st.selectbox("📅 Pilih Tanggal:", list(range(1, 32)))

    st.write("")

    # tombol di tengah
    center_btn = st.columns(3)
    with center_btn[1]:
        # Hubungkan Tombol dengan Session State
        if st.button("🚀 Proses Dashboard", use_container_width=True):
             st.session_state.dashboard_processed = True
             
             # Hapus search term di session state saat proses dashboard dimulai agar input kosong
             # Kita tidak lagi menggunakan session_state untuk nilai input, cukup lakukan sekali.
             if 'search_input' in st.session_state:
                 st.session_state.search_input = "" 
else:
    # Jika file di-upload dihapus, reset status proses
    st.session_state.dashboard_processed = False

st.markdown("</div>", unsafe_allow_html=True)
st.write("")

# ======================================
# MULAI PROSES DASHBOARD (Menggunakan Session State)
# ======================================
if st.session_state.dashboard_processed and uploaded_file:

    # Load Data
    df = pd.read_excel(uploaded_file, sheet_name=selected_sheet)
    kolom_divisi = "DIVISI"
    kolom_nama = "NAMA"
    kolom_tanggal = "Tanggal"
    kolom_status = "Status"
    df[kolom_status] = df[kolom_status].astype(str).str.strip().str.upper()
    df["Status_Final"] = df[kolom_status].str.extract(r"([A-Z0-9]+)$")
    df[kolom_tanggal] = pd.to_numeric(df[kolom_tanggal], errors='coerce')
    df_tanggal = df[df[kolom_tanggal] == selected_date]
    
    df_dashboard = df_tanggal.copy() 

    st.subheader(f"📅 Total Data Absensi Tanggal {selected_date}")
    st.metric("Total Pegawai", f"{len(df_dashboard)} orang")
    st.markdown("---")
    
    if df_dashboard.empty:
        st.warning("Tidak ada data absensi yang ditemukan untuk tanggal yang dipilih.")
    else:
        # Sorting Divisi
        prioritas = ["SPV","KASIR","VM","DIV 1","DIV 2","DIV 3","DIV 4"]
        def get_priority(x):
            x = str(x).upper()
            for i, p in enumerate(prioritas):
                if x.startswith(p):
                    return i
            return len(prioritas)
        df_dashboard["__SORTKEY__"] = df_dashboard[kolom_divisi].apply(get_priority)
        df_dashboard = df_dashboard.sort_values("__SORTKEY__").drop(columns="__SORTKEY__")
        
        # ======================================
        # Hitung jumlah per status + sort (Untuk Grafik)
        # ======================================
        status_list = ["P","S","M","M1","M2","PK","B2","BZ","C","O","HB"]
        status_with_counts = []
        status_empty = []

        for status in status_list:
            jumlah = len(df_dashboard[df_dashboard["Status_Final"] == status])
            if jumlah > 0:
                status_with_counts.append({"Status": status, "Jumlah": jumlah})
            else:
                status_empty.append(status)

        df_status_counts = pd.DataFrame(status_with_counts)
        
        if not df_status_counts.empty:
            df_status_counts = df_status_counts.sort_values(by="Jumlah", ascending=False)
            status_final_order = df_status_counts["Status"].tolist() + status_empty
        else:
            status_final_order = []

        # ======================================
        # Tampilkan Grafik (Tidak Terpengaruh Search)
        # ======================================
        if not df_status_counts.empty:
            st.subheader("📊 Distribusi Status Absensi")
            
            fig = px.bar(
                df_status_counts, 
                x="Status", 
                y="Jumlah", 
                title=f"Perbandingan Jumlah Pegawai per Status (Total Data: {len(df_dashboard)})", 
                color="Status", 
                text="Jumlah"
            )
            
            fig.update_layout(
                xaxis_title="Status Absensi",
                yaxis_title="Jumlah Pegawai",
                xaxis={'categoryorder':'array', 'categoryarray':df_status_counts['Status'].tolist()}, 
                legend_title="Status",
            )
            
            st.plotly_chart(fig, use_container_width=True)
            st.markdown("---") 
            
        # ======================================
        # Fitur Pencarian (Instant Filtering)
        # ======================================
        # Menggunakan KEY yang sama (search_input) dan HILANGKAN argumen value
        # HATI-HATI: Jika Anda menggunakan Streamlit versi 1.25.0 atau lebih tinggi, 
        # tambahkan 'debounce=0' untuk menjamin per-keystroke update.
        # Karena saya tidak tahu versi Anda, saya menggunakan cara paling bersih.
        search_term = st.text_input(
            "🔍 Cari Nama Pegawai atau Divisi (Filter Seketika):", 
            key="search_input"
        ).strip()
        
        # Buat DataFrame yang akan digunakan untuk tabel (df_tabel)
        df_tabel = df_dashboard.copy() 
        
        # Cek apakah input pencarian tidak kosong
        if search_term:
            search_term_upper = search_term.upper()
            # Terapkan filter hanya pada df_tabel
            df_tabel = df_tabel[
                df_tabel[kolom_nama].astype(str).str.upper().str.contains(search_term_upper, na=False) |
                df_tabel[kolom_divisi].astype(str).str.upper().str.contains(search_term_upper, na=False)
            ]
            st.info(f"Menampilkan **{len(df_tabel)}** hasil yang cocok dengan '{search_term}' di tabel.")
        
        # ======================================
        # Tampilkan Tabel 3 Kolom (MENGGUNAKAN df_tabel)
        # ======================================
        if df_tabel.empty and search_term:
             st.warning("Tidak ditemukan data yang cocok dengan kriteria pencarian di tabel.")
        else:
             cols = st.columns(3)
             col_index = 0
             
             for status in status_final_order:
                 df_status = df_tabel[df_tabel["Status_Final"] == status][
                     [kolom_nama, kolom_divisi, kolom_status]
                 ].reset_index(drop=True)
 
                 if len(df_status) > 0:
                     df_status["No"] = range(1, len(df_status) + 1)
                     df_status = df_status[["No", kolom_nama, kolom_divisi, kolom_status]]
 
                 # Ambil hanya status yang ada datanya untuk ditampilkan dalam 3 kolom
                 if len(df_status) > 0:
                     current_col = cols[col_index]
 
                     with current_col:
                         current_col.subheader(f"📌 STATUS: {status} ({len(df_status)})")
                         current_col.dataframe(df_status, use_container_width=True, hide_index=True)
                     
                     col_index = (col_index + 1) % 3
                 else:
                     pass 
             
             if status_empty:
                 st.caption(f"Status yang tidak memiliki data dalam hasil pencarian: {', '.join(status_empty)}")
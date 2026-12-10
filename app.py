import io
import os
import pandas as pd
from pydantic import BaseModel, Field
from typing import List, Literal
import streamlit as st
from google import genai
from google.genai import types

# --- KONFIGURASI HALAMAN ---
st.set_page_config(page_title="Dashboard Evaluasi Kualifikasi AI", layout="wide")
st.title("📋 Dashboard Evaluasi Kualifikasi Penyedia (AI-Powered)")
st.markdown("Unggah dokumen kualifikasi penyedia (PDF) untuk mengekstrak detail otomatis dan menghasilkan kertas kerja evaluasi **Administrasi, Teknis, dan Keuangan**.")

# --- SKEMA OUTPUT TERSTRUKTUR (MEMAKSA AI MENULIS DETAIL) ---
class ItemEvaluasi(BaseModel):
    kategori: Literal["Administrasi", "Teknis", "Keuangan"]
    no: str = Field(description="Nomor urut kriteria, misal 1, 2, 3")
    uraian_persyaratan: str = Field(description="Kriteria persyaratan evaluasi")
    hasil_ekstraksi_detail: str = Field(
        description=(
            "Ringkasan bukti konkret yang ditemukan di dokumen penyedia. WAJIB mencantumkan: "
            "nomor akta, tanggal, nama notaris, nama pejabat/pengurus, nomor NIB & KBLI, "
            "judul & pemberi kerja kontrak pengalaman, daftar nama lengkap personil beserta "
            "pendidikan, tahun mulai pengalaman, nomor sertifikat, nomor rekening bank, "
            "dan nama KAP laporan keuangan. Jika tidak ditemukan, tulis 'Dokumen tidak ditemukan'."
        )
    )
    status: Literal["M", "TM", "NIHIL"] = Field(
        description="M jika memenuhi syarat, TM jika tidak memenuhi/tidak ada bukti, NIHIL jika tidak dipersyaratkan"
    )

class HasilEvaluasiPenyedia(BaseModel):
    nama_penyedia: str = Field(description="Nama lengkap badan usaha / institusi calon penyedia")
    items: List[ItemEvaluasi]
    kesimpulan_administrasi: Literal["MEMENUHI", "TIDAK MEMENUHI"]
    kesimpulan_teknis: Literal["MEMENUHI", "TIDAK MEMENUHI"]
    kesimpulan_keuangan: Literal["MEMENUHI", "TIDAK MEMENUHI"]

# --- SIDEBAR: KONFIGURASI API & KRITERIA ---
with st.sidebar:
    st.header("⚙️ Pengaturan")
    # Mengambil API Key dari Streamlit Secrets atau input manual
    api_key = st.secrets.get("GEMINI_API_KEY", "") or st.text_input("Masukkan Gemini API Key", type="password")
    
    st.subheader("Daftar Kriteria RKS")
    kriteria_default = """[ADMINISTRASI]
1. Akta Pendirian & Perubahan terakhir beserta daftar Susunan Pemilik Modal dan Susunan Pengurus.
2. Surat Izin Usaha (NIB dengan KBLI relevan) atau SK Rektor/Dekan sesuai kompetensi penyusun Dokumen UKL-UPL.
3. Tempat kedudukan / alamat domisili yang jelas.
4. Kewajiban Pajak Terakhir (SPT Tahunan).

[TEKNIS]
1. Pengalaman Pekerjaan Sejenis (berdiri > 4 tahun dan memiliki kontrak relevan sesuai bidang pekerjaan).
2. Ketersediaan Ketua Tim (Ahli Teknik Lingkungan): Sertifikat penyusun AMDAL, minimal S2, pengalaman minimal 8 tahun.
3. Ketersediaan Anggota Tim / Tenaga Ahli sesuai kualifikasi bidangnya.
4. Ketersediaan Tenaga Pendukung (Administrasi, Operator Komputer, Petugas Sampling) pengalaman minimal 1 tahun.

[KEUANGAN]
1. Surat keterangan keuangan / referensi bank aktif atas nama perusahaan.
2. Laporan keuangan terakhir yang telah diaudit KAP atau hasil pemeringkatan kredit."""
    
    kriteria_input = st.text_area("Sesuaikan Persyaratan Kualifikasi:", value=kriteria_default, height=320)

# --- AREA UTAMA: UPLOAD DOKUMEN ---
uploaded_files = st.file_uploader(
    "Unggah Dokumen Kualifikasi Penyedia (Bisa pilih banyak file PDF sekaligus)",
    type=["pdf"],
    accept_multiple_files=True
)

if st.button("🚀 Jalankan Evaluasi AI", type="primary", disabled=not (uploaded_files and api_key)):
    client = genai.Client(api_key=api_key)
    uploaded_gemini_files = []

    with st.spinner("Mengunggah dokumen ke Gemini File API dan mengekstrak data..."):
        try:
            # 1. Upload semua PDF ke Gemini File API
            for f in uploaded_files:
                file_bytes = io.BytesIO(f.read())
                g_file = client.files.upload(
                    file=file_bytes,
                    config=types.UploadFileConfig(mime_type="application/pdf", display_name=f.name)
                )
                uploaded_gemini_files.append(g_file)

            # 2. Prompt Evaluasi Mendalam
            prompt = f"""
            Anda adalah Pokja Pemilihan / Pejabat Pengadaan yang sangat teliti dalam mengevaluasi dokumen kualifikasi penyedia.
            Evaluasi seluruh dokumen PDF terlampir berdasarkan kriteria berikut:
            
            {kriteria_input}
            
            ATURAN WAJIB PENGISIAN KOLOM 'hasil_ekstraksi_detail':
            1. Jangan menulis jawaban umum seperti "Terlampir" atau "Sudah sesuai".
            2. Tuliskan fakta spesifik dari dokumen:
               - Jika Akta: sebutkan Nomor Akta, Tanggal, Nama Notaris, dan Nama Pejabat/Direksi/Pengurus.
               - Jika Izin Usaha: sebutkan Nomor NIB, daftar kode KBLI dan judulnya, atau Nomor SK.
               - Jika Domisili & Pajak: sebutkan alamat lengkap dan tahun/nomor bukti SPT.
               - Jika Pengalaman Kerja: sebutkan tahun berdiri perusahaan, daftar judul pekerjaan, lokasi/pemberi kerja, dan tahun kontrak.
               - Jika Personil (Ketua Tim, Tenaga Ahli, Tenaga Pendukung): sebutkan NAMA LENGKAP setiap personil, jabatan yang diusulkan, jenjang pendidikan & kampus, tahun mulai pengalaman kerja (hitung durasi pengalamannya), dan nomor sertifikat keahlian (jika ada).
               - Jika Keuangan: sebutkan nama Bank & nomor rekening, serta tahun buku & nama KAP yang mengaudit laporan keuangan.
            3. Tentukan status M (Memenuhi) jika semua sub-syarat terpenuhi, atau TM (Tidak Memenuhi) jika ada syarat/dokumen yang kurang atau tidak sesuai.
            """

            contents = uploaded_gemini_files + [prompt]

            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=HasilEvaluasiPenyedia,
                    temperature=0.1,  # Rendah agar faktual dan tidak berhalusinasi
                ),
            )

            hasil = HasilEvaluasiPenyedia.model_validate_json(response.text)
            st.session_state["hasil_evaluasi"] = hasil

        except Exception as e:
            st.error(f"Terjadi kesalahan saat memproses dokumen: {e}")
        finally:
            # Hapus file dari server sementara Google setelah selesai
            for gf in uploaded_gemini_files:
                client.files.delete(name=gf.name)

# --- TAMPILAN DASHBOARD & KOREKSI MANUAL ---
if "hasil_evaluasi" in st.session_state:
    hasil: HasilEvaluasiPenyedia = st.session_state["hasil_evaluasi"]
    st.divider()
    st.subheader(f"🏢 Hasil Evaluasi: {hasil.nama_penyedia}")

    # Ringkasan Status 3 Kriteria
    col1, col2, col3 = st.columns(3)
    col1.metric("Administrasi", hasil.kesimpulan_administrasi)
    col2.metric("Teknis", hasil.kesimpulan_teknis)
    col3.metric("Keuangan", hasil.kesimpulan_keuangan)

    # Konversi ke DataFrame agar bisa diedit langsung oleh Evaluator di layar
    df = pd.DataFrame([item.model_dump() for item in hasil.items])
    df.columns = ["Kategori", "No", "Uraian Persyaratan", f"Hasil Evaluasi ({hasil.nama_penyedia})", "Keterangan (M/TM/NIHIL)"]

    st.info("💡 Anda dapat mengklik sel pada tabel di bawah ini untuk mengedit teks ekstraksi atau mengubah status M/TM sebelum mengunduh Excel.")
    edited_df = st.data_editor(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Keterangan (M/TM/NIHIL)": st.column_config.SelectboxColumn(
                options=["M", "TM", "NIHIL"], required=True
            )
        }
    )

    # Ekspor ke Excel (.xlsx)
    output_excel = io.BytesIO()
    with pd.ExcelWriter(output_excel, engine="openpyxl") as writer:
        edited_df.to_excel(writer, index=False, sheet_name="Evaluasi Kualifikasi")
    
    st.download_button(
        label="📥 Download Kertas Kerja Evaluasi (.xlsx)",
        data=output_excel.getvalue(),
        file_name=f"Evaluasi_Kualifikasi_{hasil.nama_penyedia.replace(' ', '_')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

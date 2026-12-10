import io
import json
import os
import pandas as pd
from pydantic import BaseModel, Field
import streamlit as st
from google import genai
from google.genai import types

# Konfigurasi Halaman
st.set_page_config(
    page_title="Dashboard Evaluasi Kualifikasi Penyedia",
    page_icon="📋",
    layout="wide",
)


# Struktur Output JSON untuk Gemini
class ItemEvaluasi(BaseModel):
  kategori: str = Field(
      description="Kategori evaluasi: Administrasi, Teknis, atau Keuangan"
  )
  no: int = Field(description="Nomor urut kriteria dalam kategori tersebut")
  uraian_persyaratan: str = Field(
      description="Teks kriteria/persyaratan sesuai RKS"
  )
  hasil_evaluasi: str = Field(
      description=(
          "Ringkasan fakta/bukti yang ditemukan dalam PDF (nomor dokumen,"
          " tanggal, nilai, nama personel, dll.)"
      )
  )
  status: str = Field(
      description=(
          "Status pemenuhan: 'MEMENUHI' atau 'TIDAK MEMENUHI' atau 'PERLU"
          " KLARIFIKASI'"
      )
  )
  keterangan: str = Field(
      description="Catatan tambahan atau halaman referensi di PDF"
  )


class HasilEvaluasiPenyedia(BaseModel):
  nama_penyedia: str = Field(
      description="Nama perusahaan/penyedia yang dievaluasi"
  )
  kesimpulan_administrasi: str = Field(
      description="MEMENUHI atau TIDAK MEMENUHI"
  )
  kesimpulan_teknis: str = Field(description="MEMENUHI atau TIDAK MEMENUHI")
  kesimpulan_keuangan: str = Field(description="MEMENUHI atau TIDAK MEMENUHI")
  detail_evaluasi: list[ItemEvaluasi]


# Header Utama
st.title("📋 Dashboard Evaluasi Kualifikasi Penyedia (AI-Powered)")
st.markdown(
    "Sesuaikan syarat **Administrasi, Teknis, dan Keuangan** sesuai dokumen"
    " RKS/Tender pada 3 kolom di bawah, lalu unggah dokumen kualifikasi"
    " penyedia (PDF)."
)

# --- BAGIAN BARU: 3 KOLOM INPUT KRITERIA RKS FLEKSIBEL ---
st.subheader("1. Pengaturan Kriteria Persyaratan (Sesuai Dokumen Tender / RKS)")
col_adm, col_tek, col_keu = st.columns(3)

with col_adm:
  st.markdown("#### 🏛️ Administrasi")
  kriteria_adm = st.text_area(
      label="Syarat Administrasi (1 baris = 1 poin)",
      value=(
          "1. Akta Pendirian & Perubahan terakhir beserta daftar Susunan"
          " Pemilik Modal dan Susunan Pengurus.\n2. Surat Izin Usaha (NIB"
          " dengan KBLI relevan) atau SK Rektor/Dekan sesuai kompetensi"
          " penyusun Dokumen UKL-UPL.\n3. Tempat kedudukan / alamat domisili"
          " yang jelas.\n4. Kewajiban Pajak Terakhir (SPT Tahunan)."
      ),
      height=240,
      key="input_adm",
  )

with col_tek:
  st.markdown("#### ⚙️ Teknis")
  kriteria_tek = st.text_area(
      label="Syarat Teknis (1 baris = 1 poin)",
      value=(
          "1. Pengalaman Pekerjaan Sejenis (berdiri lebih dari 4 tahun dan"
          " memiliki kontrak relevan sesuai bidang).\n2. Ketersediaan Ketua"
          " Tim (Ahli Teknik Lingkungan): Sertifikat penyusun AMDAL, minimal"
          " S1, pengalaman sesuai RKS.\n3. Ketersediaan Anggota Tim / Tenaga"
          " Ahli sesuai kualifikasi bidangnya.\n4. Ketersediaan Tenaga"
          " Pendukung (Administrasi, Operator Komputer, Petugas Sampling)."
      ),
      height=240,
      key="input_tek",
  )

with col_keu:
  st.markdown("#### 💰 Keuangan")
  kriteria_keu = st.text_area(
      label="Syarat Keuangan (1 baris = 1 poin)",
      value=(
          "1. Surat keterangan keuangan / referensi bank aktif atas nama"
          " perusahaan.\n2. Laporan keuangan terakhir yang telah diaudit KAP"
          " atau hasil pemeringkatan kredit.\n3. Perhitungan Kemampuan Dasar"
          " (KD) / Sisa Kemampuan Paket (SKP) jika dipersyaratkan."
      ),
      height=240,
      key="input_keu",
  )

st.divider()

# --- BAGIAN UNGGAH PDF ---
st.subheader("2. Unggah Dokumen Kualifikasi Penyedia")
uploaded_files = st.file_uploader(
    "Pilih file PDF dokumen kualifikasi penyedia (bisa pilih beberapa file"
    " sekaligus)",
    type=["pdf"],
    accept_multiple_files=True,
)

# Ambil API Key dari Streamlit Secrets
api_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))

if st.button("🚀 Jalankan Evaluasi AI", type="primary"):
  if not api_key:
    st.error("GEMINI_API_KEY belum diatur di Streamlit Secrets.")
  elif not uploaded_files:
    st.warning("Silakan unggah minimal satu dokumen PDF terlebih dahulu.")
  else:
    client = genai.Client(api_key=api_key)

    # Gabungkan isi dari 3 kolom input ke dalam prompt
    daftar_kriteria_gabungan = f"""
[ADMINISTRASI]
{kriteria_adm}

[TEKNIS]
{kriteria_tek}

[KEUANGAN]
{kriteria_keu}
"""

    for uploaded_file in uploaded_files:
      with st.spinner(
          f"Mengevaluasi dokumen **{uploaded_file.name}** dengan Gemini AI..."
      ):
        try:
          pdf_bytes = uploaded_file.read()
          prompt = f"""
Anda adalah Tim Evaluasi Pengadaan Barang/Jasa profesional (Procurement Officer).
Evaluasi dokumen kualifikasi penyedia terlampir secara teliti dan objektif berdasarkan daftar kriteria RKS berikut:

{daftar_kriteria_gabungan}

Instruksi:
1. Periksa setiap poin pada kategori Administrasi, Teknis, dan Keuangan satu per satu.
2. Ekstrak bukti konkret dari dokumen (nomor akta, tanggal, nomor NIB & KBLI, nama tenaga ahli, pendidikan, sertifikat, nomor kontrak pengalaman, nama bank, angka laporan keuangan, dll.).
3. Tentukan status setiap item secara tegas: 'MEMENUHI', 'TIDAK MEMENUHI', atau 'PERLU KLARIFIKASI' jika dokumen kurang jelas/tidak dilampirkan.
4. Cantumkan nomor halaman PDF tempat bukti ditemukan pada kolom keterangan.
"""

          response = client.models.generate_content(
              model="gemini-3.5-flash-lite",
              contents=[
                  types.Part.from_bytes(
                      data=pdf_bytes, mime_type="application/pdf"
                  ),
                  prompt,
              ],
              config=types.GenerateContentConfig(
                  response_mime_type="application/json",
                  response_schema=HasilEvaluasiPenyedia,
                  temperature=0.1,
              ),
          )

          hasil = json.loads(response.text)

          st.success(f"Selesai mengevaluasi: **{hasil['nama_penyedia']}**")

          # Ringkasan Status 3 Kategori
          c1, c2, c3 = st.columns(3)
          c1.metric("Status Administrasi", hasil["kesimpulan_administrasi"])
          c2.metric("Status Teknis", hasil["kesimpulan_teknis"])
          c3.metric("Status Keuangan", hasil["kesimpulan_keuangan"])

          st.info(
              "💡 Anda dapat mengklik dua kali sel pada tabel di bawah untuk"
              " mengedit teks ekstraksi atau mengubah status sebelum mengunduh"
              " Excel."
          )

          df = pd.DataFrame(hasil["detail_evaluasi"])
          df.columns = [
              "Kategori",
              "No",
              "Uraian Persyaratan",
              "Hasil Evaluasi (Direktori Bukti)",
              "Status",
              "Keterangan / Halaman",
          ]

          edited_df = st.data_editor(
              df,
              use_container_width=True,
              hide_index=True,
              key=f"editor_{uploaded_file.name}",
          )

          # Tombol Unduh Excel (.xlsx)
          buffer = io.BytesIO()
          with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            edited_df.to_excel(
                writer, index=False, sheet_name="Evaluasi Kualifikasi"
            )

          st.download_button(
              label=f"📥 Unduh Kertas Kerja Excel ({hasil['nama_penyedia']}.xlsx)",
              data=buffer.getvalue(),
              file_name=(
                  f"Kertas_Kerja_Evaluasi_{hasil['nama_penyedia'].replace(' ', '_')}.xlsx"
              ),
              mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
              key=f"dl_{uploaded_file.name}",
          )

        except Exception as e:
          st.error(
              f"Terjadi kesalahan saat memproses {uploaded_file.name}: {e}"
          )

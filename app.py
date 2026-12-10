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
    "Salin dan tempel (**Ctrl+C** lalu **Ctrl+V**) daftar syarat dari **Excel"
    " atau Word** langsung ke dalam 3 tabel kriteria di bawah ini, lalu unggah"
    " PDF penyedia."
)

# --- 3 KOLOM TABEL INTERAKTIF (BISA COPY-PASTE LANGSUNG DARI EXCEL/WORD) ---
st.subheader("1. Pengaturan Kriteria Persyaratan (Copy-Paste dari Excel / Word)")
st.caption(
    "💡 Cara cepat: Blok kolom persyaratan di Excel/Word (Ctrl+C) → klik sel"
    " baris pertama pada kolom 'Uraian Persyaratan' di bawah → tekan Ctrl+V."
)

col_adm, col_tek, col_keu = st.columns(3)

with col_adm:
  st.markdown("#### 🏛️ Administrasi")
  df_adm_default = pd.DataFrame({
      "Uraian Persyaratan": [
          (
              "Akta Pendirian & Perubahan terakhir beserta daftar Susunan"
              " Pemilik Modal dan Susunan Pengurus."
          ),
          (
              "Surat Izin Usaha (NIB dengan KBLI relevan) atau SK Rektor/Dekan"
              " sesuai kompetensi penyusun Dokumen UKL-UPL."
          ),
          "Tempat kedudukan / alamat domisili yang jelas.",
          "Kewajiban Pajak Terakhir (SPT Tahunan).",
      ]
  })
  edited_adm = st.data_editor(
      df_adm_default,
      num_rows="dynamic",
      use_container_width=True,
      height=260,
      key="tabel_adm",
  )

with col_tek:
  st.markdown("#### ⚙️ Teknis")
  df_tek_default = pd.DataFrame({
      "Uraian Persyaratan": [
          (
              "Pengalaman Pekerjaan Sejenis (berdiri lebih dari 4 tahun dan"
              " memiliki kontrak relevan sesuai bidang)."
          ),
          (
              "Ketersediaan Ketua Tim (Ahli Teknik Lingkungan): Sertifikat"
              " penyusun AMDAL, minimal S1, pengalaman sesuai RKS."
          ),
          "Ketersediaan Anggota Tim / Tenaga Ahli sesuai kualifikasi bidangnya.",
          (
              "Ketersediaan Tenaga Pendukung (Administrasi, Operator Komputer,"
              " Petugas Sampling)."
          ),
      ]
  })
  edited_tek = st.data_editor(
      df_tek_default,
      num_rows="dynamic",
      use_container_width=True,
      height=260,
      key="tabel_tek",
  )

with col_keu:
  st.markdown("#### 💰 Keuangan")
  df_keu_default = pd.DataFrame({
      "Uraian Persyaratan": [
          (
              "Surat keterangan keuangan / referensi bank aktif atas nama"
              " perusahaan."
          ),
          (
              "Laporan keuangan terakhir yang telah diaudit KAP atau hasil"
              " pemeringkatan kredit."
          ),
          (
              "Perhitungan Kemampuan Dasar (KD) / Sisa Kemampuan Paket (SKP)"
              " jika dipersyaratkan."
          ),
      ]
  })
  edited_keu = st.data_editor(
      df_keu_default,
      num_rows="dynamic",
      use_container_width=True,
      height=260,
      key="tabel_keu",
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

api_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))


def format_kriteria_dari_tabel(df_input):
  baris_valid = [
      str(x).strip()
      for x in df_input["Uraian Persyaratan"].dropna()
      if str(x).strip() != ""
  ]
  return "\n".join([f"{i+1}. {teks}" for i, teks in enumerate(baris_valid)])


if st.button("🚀 Jalankan Evaluasi AI", type="primary"):
  if not api_key:
    st.error("GEMINI_API_KEY belum diatur di Streamlit Secrets.")
  elif not uploaded_files:
    st.warning("Silakan unggah minimal satu dokumen PDF terlebih dahulu.")
  else:
    client = genai.Client(api_key=api_key)

    teks_adm = format_kriteria_dari_tabel(edited_adm)
    teks_tek = format_kriteria_dari_tabel(edited_tek)
    teks_keu = format_kriteria_dari_tabel(edited_keu)

    daftar_kriteria_gabungan = f"""
[ADMINISTRASI]
{teks_adm}

[TEKNIS]
{teks_tek}

[KEUANGAN]
{teks_keu}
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

# Sistem Pakar Diagnosis Gangguan Jaringan

Sistem pakar berbasis aturan untuk mendiagnosis penyebab gangguan koneksi internet/jaringan (rumah dan kampus)
dari gejala yang dilaporkan pengguna. Penalaran memakai **forward chaining** dua tahap dan **certainty factor (CF)**
untuk menangani ketidakpastian, lalu menampilkan kesimpulan beserta alasan, aturan aktif, dan solusi.

| | |
|---|---|
| **Nama** | Muhammad Daffa Ihsan Muyassar |
| **NIM** | 241011403125 |
| **Kelas** | 05TPLP012 |
| **Program Studi** | Teknik Informatika, Universitas Pamulang |
| **Mata kuliah** | Sistem Pakar |
| **Format** | Individu |

> **Catatan:** hasil diagnosis adalah dugaan awal untuk keperluan edukasi dan **bukan pengganti teknisi jaringan**.
> Bobot pakar adalah estimasi penyusun (lihat [Basis Pengetahuan](#3-basis-pengetahuan)).

## Daftar Isi

1. [Teknologi dan Cara Menjalankan](#1-teknologi-dan-cara-menjalankan)
2. [Struktur Proyek](#2-struktur-proyek)
3. [Basis Pengetahuan](#3-basis-pengetahuan)
4. [Metode Inferensi dan Contoh Perhitungan](#4-metode-inferensi-dan-contoh-perhitungan)
5. [Fitur Penjelasan (Explanation Facility)](#5-fitur-penjelasan-explanation-facility)
6. [Skenario Pengujian](#6-skenario-pengujian)
7. [Penanganan Input dan Error](#7-penanganan-input-dan-error)
8. [Keterbatasan dan Pengembangan Lanjutan](#8-keterbatasan-dan-pengembangan-lanjutan)
9. [Pengungkapan Penggunaan AI Generatif](#9-pengungkapan-penggunaan-ai-generatif)

---

## 1. Teknologi dan Cara Menjalankan

**Prasyarat:** Python 3.10 atau lebih baru. **Tidak ada dependensi tambahan** (hanya pustaka standar Python).

```bash
# 1. Salin proyek
git clone https://github.com/<daffaihsan414>/sistem-pakar-diagnosis-jaringan.git
cd sistem-pakar-diagnosis-jaringan

# 2. Jalankan mode interaktif
python -m app.main
```

Mode lain:

| Perintah | Fungsi |
|---|---|
| `python -m app.main` | Mode interaktif: pilih gejala (nomor atau id) lalu tingkat keyakinan |
| `python -m app.main --list` | Menampilkan daftar gejala |
| `python -m app.main -s G01=1.0,G03=0.8` | Mode non-interaktif; format `id=keyakinan` (tanpa nilai = 0.8) |
| `python -m app.main -s G01,G03 --trace` | Menambah jejak perhitungan langkah demi langkah |
| `python -m app.main -s G12,G06 --json` | Keluaran JSON |
| `python -m app.main --test` | Menjalankan skenario uji dan membandingkan dengan hitungan manual |
| `python -m unittest discover -s tests -v` | Menjalankan unit test (25 pengujian) |

Skala keyakinan pengguna pada mode interaktif: 1 = Tidak yakin (0.2), 2 = Sedikit yakin (0.4), 3 = Cukup yakin (0.6),
4 = Yakin (0.8, default), 5 = Sangat yakin (1.0).

## 2. Struktur Proyek

Basis pengetahuan, mesin inferensi, dan antarmuka dipisah agar masing-masing dapat diubah tanpa menyentuh yang lain.

```
sistem-pakar-diagnosis-jaringan/
├── README.md                      # dokumentasi utama (berkas ini)
├── knowledge_base/                # BASIS PENGETAHUAN
│   ├── rules.json                 # gejala, fakta antara, kesimpulan, aturan, bobot, referensi
│   └── loader.py                  # membaca dan memvalidasi rules.json
├── engine/                        # MESIN INFERENSI
│   ├── inference_engine.py        # forward chaining + certainty factor
│   └── explanation.py             # fasilitas penjelasan (alasan, aturan aktif, jejak hitung)
├── app/                           # ANTARMUKA
│   ├── main.py                    # CLI (interaktif dan non-interaktif)
│   └── self_test.py               # pelari skenario uji (dipakai CLI dan unit test)
└── tests/
    ├── test_cases.json            # skenario uji + hitungan manual
    └── test_inference.py          # unit test
```

Aliran data: `rules.json` → `loader.py` (validasi) → `inference_engine.py` (penalaran) → `explanation.py` (teks penjelasan) → `main.py` (tampilan).
Menambah gejala atau aturan cukup dengan mengedit `rules.json`; loader menolak data yang tidak konsisten.

## 3. Basis Pengetahuan

Domain: **Diagnosis gangguan koneksi jaringan/internet (rumah dan kampus)**. Basis pengetahuan berisi **15 gejala**, **4 fakta antara**,
**8 kesimpulan**, dan **27 aturan IF-THEN**.

### 3.1 Gejala (fakta masukan)

| ID | Gejala |
|---|---|
| G01 | Semua perangkat tidak dapat mengakses internet |
| G02 | Hanya satu perangkat yang tidak dapat mengakses internet |
| G03 | Lampu indikator internet/WAN pada modem mati atau berwarna merah |
| G04 | Lampu power modem/router mati total |
| G05 | WiFi tersambung tetapi muncul tulisan "Connected, no internet" |
| G06 | Sinyal WiFi lemah atau sering terputus |
| G07 | Ping ke alamat IP publik (mis. 8.8.8.8) berhasil, tetapi nama domain tidak bisa dibuka |
| G08 | Ping ke gateway/router gagal |
| G09 | Internet lambat, terutama pada jam sibuk |
| G10 | Perangkat mendapat IP 169.254.x.x atau muncul pesan "IP address conflict" |
| G11 | Ikon jaringan menampilkan "Network cable unplugged" padahal kabel LAN terpasang |
| G12 | Masalah hanya terjadi lewat WiFi, sedangkan lewat kabel LAN normal |
| G13 | Banyak perangkat terhubung atau ada unduhan besar yang sedang berjalan |
| G14 | Ada pemberitahuan gangguan dari ISP atau layanan sedang terisolir |
| G15 | Browser menampilkan galat DNS (DNS_PROBE_FINISHED_NXDOMAIN / DNS server not responding) |

### 3.2 Fakta antara

Hasil penalaran tahap pertama yang dipakai aturan tahap berikutnya.

| ID | Fakta antara |
|---|---|
| F01 | Gangguan memengaruhi seluruh jaringan (bukan satu perangkat) |
| F02 | Gangguan terbatas pada satu perangkat pengguna |
| F03 | Gangguan terbatas pada media nirkabel (WiFi) |
| F04 | Indikasi gangguan pada tautan fisik/kabel LAN |

### 3.3 Kesimpulan (jenis gangguan)

| ID | Kesimpulan | Keterangan |
|---|---|---|
| K01 | Catu daya modem/router bermasalah | Adaptor, kabel daya, atau stop kontak tidak memberi daya sehingga perangkat jaringan mati. |
| K02 | Gangguan dari penyedia layanan internet (ISP) | Jalur WAN putus, ada gangguan di sisi ISP, atau layanan terisolir. |
| K03 | Masalah DNS | Server DNS tidak merespons sehingga nama domain gagal diterjemahkan ke alamat IP. |
| K04 | Sinyal WiFi lemah atau terganggu | Jarak, penghalang, atau interferensi kanal menurunkan kualitas sambungan nirkabel. |
| K05 | Bandwidth penuh (kongesti) | Penggunaan bersamaan melebihi kapasitas pita lebar sehingga koneksi melambat. |
| K06 | Konflik IP atau DHCP bermasalah | Perangkat tidak mendapat alamat IP dari DHCP (169.254.x.x) atau alamatnya bentrok dengan perangkat lain. |
| K07 | Kabel LAN atau port rusak | Kabel putus, konektor longgar, atau port LAN rusak sehingga tautan fisik tidak terbentuk. |
| K08 | Masalah pada perangkat pengguna (adapter/driver/pengaturan) | Adapter jaringan, driver, atau pengaturan IP/proxy pada satu perangkat bermasalah. |

Setiap kesimpulan memiliki tiga langkah solusi pada `rules.json`.

### 3.4 Aturan IF-THEN dan bobot pakar

Operator antar kondisi adalah **DAN**. Kolom *Tahap* menunjukkan urutan eksekusi forward chaining
(tahap 1 hanya memakai gejala, tahap 2 memakai fakta antara hasil tahap 1).

| Aturan | Tahap | JIKA | MAKA | Bobot pakar (CF) |
|---|---|---|---|---|
| R01 | 1 | G01 | F01 (Gangguan memengaruhi seluruh jaringan (bukan satu perangkat)) | 0.90 |
| R02 | 1 | G05 | F01 (Gangguan memengaruhi seluruh jaringan (bukan satu perangkat)) | 0.50 |
| R03 | 1 | G02 | F02 (Gangguan terbatas pada satu perangkat pengguna) | 0.90 |
| R04 | 1 | G12 | F03 (Gangguan terbatas pada media nirkabel (WiFi)) | 0.80 |
| R05 | 1 | G06 | F03 (Gangguan terbatas pada media nirkabel (WiFi)) | 0.60 |
| R06 | 1 | G11 | F04 (Indikasi gangguan pada tautan fisik/kabel LAN) | 0.80 |
| R07 | 1 | G08 | F04 (Indikasi gangguan pada tautan fisik/kabel LAN) | 0.40 |
| R08 | 1 | G04 | K01 (Catu daya modem/router bermasalah) | 0.85 |
| R09 | 1 | G03 | K02 (Gangguan dari penyedia layanan internet (ISP)) | 0.60 |
| R10 | 1 | G14 | K02 (Gangguan dari penyedia layanan internet (ISP)) | 0.60 |
| R11 | 1 | G10 | K06 (Konflik IP atau DHCP bermasalah) | 0.80 |
| R12 | 1 | G15 | K03 (Masalah DNS) | 0.60 |
| R13 | 1 | G07 | K03 (Masalah DNS) | 0.80 |
| R14 | 1 | G07 DAN G15 | K03 (Masalah DNS) | 0.90 |
| R15 | 1 | G09 | K05 (Bandwidth penuh (kongesti)) | 0.50 |
| R16 | 1 | G13 | K05 (Bandwidth penuh (kongesti)) | 0.40 |
| R17 | 1 | G09 DAN G13 | K05 (Bandwidth penuh (kongesti)) | 0.85 |
| R18 | 2 | F01 DAN G04 | K01 (Catu daya modem/router bermasalah) | 0.95 |
| R19 | 2 | F01 DAN G03 | K02 (Gangguan dari penyedia layanan internet (ISP)) | 0.90 |
| R20 | 2 | F01 DAN G14 | K02 (Gangguan dari penyedia layanan internet (ISP)) | 0.85 |
| R21 | 2 | F03 DAN G12 | K04 (Sinyal WiFi lemah atau terganggu) | 0.85 |
| R22 | 2 | F03 | K04 (Sinyal WiFi lemah atau terganggu) | 0.70 |
| R23 | 2 | F03 DAN G06 | K04 (Sinyal WiFi lemah atau terganggu) | 0.80 |
| R24 | 2 | F04 DAN G11 | K07 (Kabel LAN atau port rusak) | 0.90 |
| R25 | 2 | F04 | K07 (Kabel LAN atau port rusak) | 0.75 |
| R26 | 2 | F02 DAN G05 | K08 (Masalah pada perangkat pengguna (adapter/driver/pengaturan)) | 0.75 |
| R27 | 2 | F02 | K08 (Masalah pada perangkat pengguna (adapter/driver/pengaturan)) | 0.65 |

Contoh pembacaan R19: *JIKA gangguan memengaruhi seluruh jaringan (F01) DAN lampu WAN mati/merah (G03) MAKA gangguan dari ISP (K02), bobot 0.90.*

### 3.5 Konsistensi basis pengetahuan

Saat dimuat, `knowledge_base/loader.py` memeriksa: id unik; semua kondisi mengacu ke gejala/fakta yang ada;
konsekuensi hanya fakta antara atau kesimpulan; bobot 0 &lt; CF ≤ 1; tidak ada aturan duplikat; setiap kesimpulan
dihasilkan minimal satu aturan; dan tidak ada siklus antar aturan. Pelanggaran menghentikan aplikasi dengan pesan jelas.

### 3.6 Sumber rujukan dan asal bobot

1. Kurose, J. F., & Ross, K. W. (2021). Computer Networking: A Top-Down Approach (8th ed.). Pearson.
2. CompTIA (2021). Network+ N10-008 Exam Objectives, Domain 5: Network Troubleshooting (metodologi troubleshooting).
3. Droms, R. (1997). RFC 2131: Dynamic Host Configuration Protocol. IETF.
4. Cheshire, S., Aboba, B., & Guttman, E. (2005). RFC 3927: Dynamic Configuration of IPv4 Link-Local Addresses. IETF.
5. Mockapetris, P. (1987). RFC 1035: Domain Names - Implementation and Specification. IETF.
6. Shortliffe, E. H., & Buchanan, B. G. (1975). A model of inexact reasoning in medicine. Mathematical Biosciences, 23(3-4), 351-379.

Daftar gejala, jenis gangguan, dan langkah solusi disusun dari metodologi troubleshooting jaringan yang lazim
(isolasi lingkup masalah: satu perangkat atau seluruh jaringan; periksa lapisan fisik, alamat IP/DHCP, lalu DNS).
**Bobot pakar (CF) adalah estimasi penyusun**, bukan hasil wawancara atau pengukuran statistik: gejala yang khas diberi
bobot tinggi, gejala yang bisa disebabkan banyak hal diberi bobot rendah. Bobot perlu divalidasi teknisi jaringan
bila sistem dipakai di luar keperluan akademik.

## 4. Metode Inferensi dan Contoh Perhitungan

### 4.1 Forward chaining

Penalaran maju dari fakta ke kesimpulan (*data-driven*), dijalankan per tahap:

```mermaid
flowchart TD
    A[Gejala + keyakinan pengguna] --> B[Validasi input]
    B --> C[Working memory = gejala dengan CF > 0]
    C --> D[Tahap 1: aturan yang hanya memakai gejala]
    D --> E[Tahap 2: aturan yang memakai fakta antara]
    E --> F[Urutkan kesimpulan menurut CF]
    F --> G[Tampilkan kesimpulan, alasan, aturan aktif, solusi]
```

Sebuah aturan **aktif** hanya bila semua kondisinya ada di working memory. Nomor tahap dihitung otomatis dari
kedalaman ketergantungan aturan, sehingga nilai sebuah fakta antara sudah final sebelum dipakai aturan lain dan
hasil tidak bergantung pada urutan penulisan aturan.

### 4.2 Certainty factor (Shortliffe &amp; Buchanan, 1975)

| Operasi | Rumus |
|---|---|
| CF premis (kondisi DAN) | `min(CF kondisi 1, CF kondisi 2, ...)` |
| CF aturan | `CF premis × CF pakar` |
| Gabungan beberapa aturan untuk kesimpulan yang sama | `CF_lama + CF_baru × (1 − CF_lama)` |

Penggabungan bersifat komutatif dan tidak pernah melebihi 1. Tingkat keyakinan verbal: ≥ 0.8 sangat tinggi;
0.6–0.79 tinggi; 0.4–0.59 sedang; 0.2–0.39 rendah; di bawah 0.2 sangat rendah (bukti belum cukup).

### 4.3 Contoh penelusuran langkah demi langkah (skenario T02)

Masukan: G01 = 1.0 (sangat yakin), G03 = 0.8 (yakin), G14 = 0.6 (cukup yakin).

**Tahap 1**
1. R01: G01 → F01. CF = 1.0 × 0.90 = **0.90**
2. R09: G03 → K02. CF = 0.8 × 0.60 = **0.48**
3. R10: G14 → K02. CF = 0.6 × 0.60 = 0.36. Digabung dengan 0.48: 0.48 + 0.36 × (1 − 0.48) = **0.6672**

**Tahap 2**

4. R19: F01 DAN G03 → K02. min(0.90; 0.8) = 0.8; CF = 0.8 × 0.90 = 0.72. Digabung: 0.6672 + 0.72 × (1 − 0.6672) = **0.9068**
5. R20: F01 DAN G14 → K02. min(0.90; 0.6) = 0.6; CF = 0.6 × 0.85 = 0.51. Digabung: 0.9068 + 0.51 × (1 − 0.9068) = **0.9543**

Hasil: *Gangguan dari penyedia layanan internet (ISP)* dengan CF **0.9543** (sangat tinggi). Aplikasi mencetak
penelusuran yang sama persis dengan perintah `python -m app.main -s G01=1.0,G03=0.8,G14=0.6 --trace`:

```text
Jejak inferensi (forward chaining + CF):
  Tahap 1
    R01: JIKA G01(1.0000) MAKA F01
        CF aturan = min(1.0000) x 0.90 = 1.0000 x 0.90 = 0.9000
        -> F01 = 0.9000
    R09: JIKA G03(0.8000) MAKA K02
        CF aturan = min(0.8000) x 0.60 = 0.8000 x 0.60 = 0.4800
        -> K02 = 0.4800
    R10: JIKA G14(0.6000) MAKA K02
        CF aturan = min(0.6000) x 0.60 = 0.6000 x 0.60 = 0.3600
        Gabung: 0.4800 + 0.3600 x (1 - 0.4800) = 0.6672  -> K02
  Tahap 2
    R19: JIKA F01(0.9000) DAN G03(0.8000) MAKA K02
        CF aturan = min(0.9000, 0.8000) x 0.90 = 0.8000 x 0.90 = 0.7200
        Gabung: 0.6672 + 0.7200 x (1 - 0.6672) = 0.9068  -> K02
    R20: JIKA F01(0.9000) DAN G14(0.6000) MAKA K02
        CF aturan = min(0.9000, 0.6000) x 0.85 = 0.6000 x 0.85 = 0.5100
        Gabung: 0.9068 + 0.5100 x (1 - 0.9068) = 0.9543  -> K02
```

## 5. Fitur Penjelasan (Explanation Facility)

Setiap diagnosis menjawab tiga pertanyaan (modul `engine/explanation.py`):

| Pertanyaan | Isi yang ditampilkan |
|---|---|
| **Apa** kesimpulannya? | Peringkat semua kemungkinan dengan CF, persentase, dan tingkat keyakinan; deskripsi dan langkah solusi |
| **Mengapa** kesimpulan itu? | *Fakta terpenuhi* (gejala yang dilaporkan beserta keyakinannya), *fakta antara* yang disimpulkan, dan *aturan aktif* yang mendukung kesimpulan teratas, ditelusuri mundur sampai gejala |
| **Bagaimana** angkanya dihitung? | Opsi `--trace`: rumus min, perkalian bobot, dan penggabungan untuk setiap aturan aktif, per tahap |

Contoh keluaran `python -m app.main -s G12=1.0,G06=0.8`:

```text

Hasil diagnosis (urut dari paling mungkin):
  1. Sinyal WiFi lemah atau terganggu  |  CF = 0.9680 (96.8%)  |  Sangat tinggi

Penjelasan: Jarak, penghalang, atau interferensi kanal menurunkan kualitas sambungan nirkabel.
Solusi yang disarankan:
  - Dekatkan perangkat ke router atau pindahkan router ke posisi yang lebih terbuka dan tinggi.
  - Ganti kanal WiFi atau gunakan pita 5 GHz untuk mengurangi interferensi.
  - Tambahkan access point atau repeater bila area cakupan luas.

Mengapa "Sinyal WiFi lemah atau terganggu"?
  Fakta terpenuhi (gejala yang Anda laporkan):
    - G06 Sinyal WiFi lemah atau sering terputus (keyakinan 0.8)
    - G12 Masalah hanya terjadi lewat WiFi, sedangkan lewat kabel LAN normal (keyakinan 1.0)
  Fakta antara yang disimpulkan sistem:
    - F03 Gangguan terbatas pada media nirkabel (WiFi) (CF 0.8960)
  Aturan aktif:
    - R04 (tahap 1): JIKA G12 MAKA F03  [bobot pakar 0.80]
    - R05 (tahap 1): JIKA G06 MAKA F03  [bobot pakar 0.60]
    - R21 (tahap 2): JIKA F03 DAN G12 MAKA K04  [bobot pakar 0.85]
    - R22 (tahap 2): JIKA F03 MAKA K04  [bobot pakar 0.70]
    - R23 (tahap 2): JIKA F03 DAN G06 MAKA K04  [bobot pakar 0.80]
```

## 6. Skenario Pengujian

Kolom *Hasil yang diharapkan* dihitung **manual** dari aturan (rincian di bawah tabel), bukan disalin dari keluaran
program. Kolom *Hasil aplikasi* adalah keluaran nyata dari `python -m app.main --test`. Toleransi pembandingan 0.0005.
**Hasil: 13 dari 13 skenario sesuai** (11 skenario normal dan 2 skenario penanganan error).

| ID | Skenario | Input (CF pengguna) | Hasil yang diharapkan | Hasil aplikasi | Status |
|---|---|---|---|---|---|
| T01 | Modem/router mati total | `G04=1, G01=1` | Catu daya modem/router bermasalah, CF 0.9782 | Catu daya modem/router bermasalah, CF 0.9782 | ✅ Sesuai |
| T02 | Gangguan ISP | `G01=1, G03=0.8, G14=0.6` | Gangguan dari penyedia layanan internet (ISP), CF 0.9543 | Gangguan dari penyedia layanan internet (ISP), CF 0.9543 | ✅ Sesuai |
| T03 | Masalah DNS | `G07=1, G15=0.8` | Masalah DNS, CF 0.9709 | Masalah DNS, CF 0.9709 | ✅ Sesuai |
| T04 | Sinyal WiFi lemah | `G12=1, G06=0.8` | Sinyal WiFi lemah atau terganggu, CF 0.9680 | Sinyal WiFi lemah atau terganggu, CF 0.9680 | ✅ Sesuai |
| T05 | Bandwidth penuh | `G09=1, G13=0.8` | Bandwidth penuh (kongesti), CF 0.8912 | Bandwidth penuh (kongesti), CF 0.8912 | ✅ Sesuai |
| T06 | Kabel LAN rusak | `G11=1, G08=0.6` | Kabel LAN atau port rusak, CF 0.9138 | Kabel LAN atau port rusak, CF 0.9138 | ✅ Sesuai |
| T07 | Konflik IP/DHCP | `G10=1` | Konflik IP atau DHCP bermasalah, CF 0.8000 | Konflik IP atau DHCP bermasalah, CF 0.8000 | ✅ Sesuai |
| T08 | Hanya satu perangkat bermasalah | `G02=1, G05=0.8` | Masalah pada perangkat pengguna (adapter/driver/pengaturan), CF 0.8340 | Masalah pada perangkat pengguna (adapter/driver/pengaturan), CF 0.8340 | ✅ Sesuai |
| T09 | Gejala tunggal berkeyakinan rendah | `G03=0.6` | Gangguan dari penyedia layanan internet (ISP), CF 0.3600 | Gangguan dari penyedia layanan internet (ISP), CF 0.3600 | ✅ Sesuai |
| T10 | Dua diagnosis bersaing | `G01=1, G04=1, G03=0.4` | Catu daya modem/router bermasalah, CF 0.9782; K02 0.5136 | Catu daya modem/router bermasalah, CF 0.9782; K02 0.5136 | ✅ Sesuai |
| T11 | Tidak ada aturan yang cocok | `G05=1` | Tidak ada kesimpulan | Tidak ada kesimpulan | ✅ Sesuai |
| E01 | Input kosong | `(kosong)` | Pesan error (tidak crash) | Error: Belum ada gejala yang dipilih. | ✅ Sesuai |
| E02 | Id gejala tidak dikenal | `G99=1` | Pesan error (tidak crash) | Error: Gejala tidak dikenal: 'G99' | ✅ Sesuai |

### Rincian hitungan manual

- **T01**: F01 = 1.0x0.90 = 0.90. R08: 1.0x0.85 = 0.85. R18: min(0.90;1.0)x0.95 = 0.855. K01 = 0.85 + 0.855x(1-0.85) = 0.97825 (ditampilkan 0.9782)
- **T02**: F01 = 0.90. R09 = 0.8x0.60 = 0.48; R10 = 0.6x0.60 = 0.36; gabung = 0.48+0.36x0.52 = 0.6672. R19 = min(0.90;0.8)x0.90 = 0.72 -> 0.6672+0.72x0.3328 = 0.906816. R20 = min(0.90;0.6)x0.85 = 0.51 -> 0.906816+0.51x0.093184 = 0.95434
- **T03**: R12 = 0.8x0.60 = 0.48; R13 = 1.0x0.80 = 0.80 -> 0.48+0.80x0.52 = 0.896. R14 = min(1.0;0.8)x0.90 = 0.72 -> 0.896+0.72x0.104 = 0.97088
- **T04**: R04 = 0.80; R05 = 0.8x0.60 = 0.48; F03 = 0.80+0.48x0.20 = 0.896. R21 = 0.896x0.85 = 0.7616; R22 = 0.896x0.70 = 0.6272; R23 = min(0.896;0.8)x0.80 = 0.64. K04 = 0.7616 -> 0.91112 -> 0.96800
- **T05**: R15 = 1.0x0.50 = 0.50; R16 = 0.8x0.40 = 0.32 -> 0.50+0.32x0.50 = 0.66. R17 = min(1.0;0.8)x0.85 = 0.68 -> 0.66+0.68x0.34 = 0.8912
- **T06**: R06 = 0.80; R07 = 0.6x0.40 = 0.24; F04 = 0.80+0.24x0.20 = 0.848. R24 = 0.848x0.90 = 0.7632; R25 = 0.848x0.75 = 0.636. K07 = 0.7632+0.636x0.2368 = 0.91380
- **T07**: R11 = 1.0x0.80 = 0.80
- **T08**: F02 = 1.0x0.90 = 0.90 (F01 = 0.8x0.50 = 0.40 aktif tetapi tidak ada aturan lanjutan). R26 = min(0.90;0.8)x0.75 = 0.60; R27 = 0.90x0.65 = 0.585. K08 = 0.60+0.585x0.40 = 0.834
- **T09**: R09 = 0.6x0.60 = 0.36 (kategori Rendah)
- **T10**: K01 = 0.97825 (sama dengan T01, ditampilkan 0.9782). K02: R09 = 0.4x0.60 = 0.24; R19 = min(0.90;0.4)x0.90 = 0.36 -> 0.24+0.36x0.76 = 0.5136
- **T11**: Hanya F01 = 0.50 yang terbentuk; R18, R19, R20 membutuhkan gejala tambahan sehingga tidak ada kesimpulan
- **E01**: Tidak ada gejala -> InputError
- **E02**: G99 tidak ada di basis pengetahuan -> InputError

Skenario yang sama juga diverifikasi otomatis oleh `tests/test_inference.py`, bersama pengujian validator basis
pengetahuan, rumus CF, urutan tahap, dan validasi input.

## 7. Penanganan Input dan Error

| Situasi | Perilaku |
|---|---|
| Tidak ada gejala dipilih / input kosong | Pesan "Belum ada gejala yang dipilih" dan diminta ulang (mode interaktif); kode keluar 2 (mode non-interaktif) |
| Nomor/id gejala tidak valid | Pesan yang menyebut pilihan salah, lalu diminta ulang |
| Keyakinan bukan angka atau di luar 0–1 | Ditolak dengan pesan jelas |
| Tidak ada aturan yang cocok | Pesan "bukti belum cukup" dengan saran menambah gejala; aplikasi tidak crash |
| Ctrl+C / Ctrl+D saat input | Keluar dengan rapi |
| `rules.json` rusak atau tidak konsisten | Pesan galat basis pengetahuan; kode keluar 3 |

## 8. Keterbatasan dan Pengembangan Lanjutan

- Bobot pakar adalah estimasi, belum divalidasi teknisi. Keberhasilan 13/13 skenario hanya membuktikan mesin menghitung sesuai aturan, bukan akurasi di lapangan.
- Hanya bukti positif; belum ada CF negatif untuk gejala yang sengaja dinyatakan *tidak* dialami.
- Penggabungan CF mengasumsikan gejala saling bebas, sehingga gejala yang berkorelasi dapat membuat keyakinan sedikit terlalu tinggi.
- Cakupan 8 jenis gangguan; masalah lain (mis. firewall, VPN, kerusakan chip WiFi) belum dikenali.
- Pengembangan: antarmuka web, pertanyaan lanjutan dinamis (backward chaining) saat keyakinan rendah, dan validasi bobot dengan data kasus nyata.

## 9. Pengungkapan Penggunaan AI Generatif

Claude (Anthropic) digunakan sebagai alat bantu menyusun kerangka kode, draf basis pengetahuan, skenario uji, dan draf
dokumentasi ini. Seluruh kode, aturan, bobot, dan hitungan manual telah ditinjau oleh penulis, yang bertanggung jawab
atas pemahaman dan kebenarannya.

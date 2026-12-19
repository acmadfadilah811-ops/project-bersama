import apiClient from '../../../api/apiClient';
import { fetchAllPages } from '../../../utils/paginatedApi';

// Permintaan Bahan (Material Requisition). Semua aturan ada di backend
// (services/material_requisition.py); frontend hanya memanggil dan menampilkan
// `aksi` yang diizinkan server.

const daftar = (res) => (Array.isArray(res.data) ? res.data : res.data?.results || []);

export const listPermintaan = async () => daftar(await apiClient.get('/material-requisitions/'));

export const buatPermintaan = async (payload) =>
  (await apiClient.post('/material-requisitions/', payload)).data;

export const jalankanAksi = async (id, aksi, body = {}) =>
  (await apiClient.post(`/material-requisitions/${id}/${aksi}/`, body)).data;

export const ambilRingkasan = async () => (await apiClient.get('/material-requisitions/ringkasan/')).data;

// Master bahan baku untuk dropdown (InventoryItem). /inventory/ dipaginasi
// (PAGE_SIZE 50) -- pakai fetchAllPages supaya bahan di halaman berikutnya
// tidak hilang diam-diam dari dropdown (bug ditemukan user 2026-12-19).
export const listBahan = async () => fetchAllPages('/inventory/');

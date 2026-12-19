import { Check, X } from 'lucide-react';

const BTN_DRAFT = {
  display: 'flex', alignItems: 'center', gap: '6px',
  background: 'linear-gradient(135deg, #f97316, #ea580c)', border: 0,
  padding: '8px 16px', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold',
  color: '#ffffff', cursor: 'pointer', height: '36px',
  boxShadow: '0 4px 6px -1px rgba(234, 88, 12, 0.2)',
};

const BTN_BATAL = {
  display: 'flex', alignItems: 'center', gap: '6px',
  background: '#ffffff', border: '1px solid #fecdd3', padding: '8px 16px',
  borderRadius: '6px', fontSize: '13px', fontWeight: 'bold', color: '#e11d48',
  cursor: 'pointer', height: '36px', transition: 'background 0.2s',
};

const BTN_POSTING = {
  display: 'flex', alignItems: 'center', gap: '6px',
  background: 'linear-gradient(135deg, #0ea5e9, #0284c7)', border: 0,
  padding: '8px 20px', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold',
  color: '#ffffff', cursor: 'pointer', height: '36px',
  boxShadow: '0 4px 6px -1px rgba(14, 165, 233, 0.3)',
};

/**
 * Tombol aksi status dokumen Stok Masuk (header layar Detail) -- diekstrak
 * dari StockInPage.jsx (2026-12-19) saat menambah aksi "Batalkan Posting"
 * untuk dokumen status 'selesai', supaya tidak menambah panjang file yang
 * sudah jauh di atas batas AGENTS.md (lihat komentar di StockInPage.jsx).
 */
export function StockInDetailActions({ status, onDraft, onBatalDraft, onPosting, onBatalkanPosting }) {
  if (status === 'draft') {
    return (
      <>
        <button type="button" onClick={onDraft} style={BTN_DRAFT}>
          <Check size={14} />
          <span>Draft</span>
        </button>
        <button
          type="button" onClick={onBatalDraft} style={BTN_BATAL}
          onMouseOver={(e) => e.currentTarget.style.background = '#fff1f2'}
          onMouseOut={(e) => e.currentTarget.style.background = '#ffffff'}
        >
          <X size={14} />
          <span>Batalkan</span>
        </button>
        <button type="button" onClick={onPosting} style={BTN_POSTING}>
          <Check size={14} />
          <span>Posting Sekarang</span>
        </button>
      </>
    );
  }

  if (status === 'selesai') {
    return (
      <button
        type="button" onClick={onBatalkanPosting} style={BTN_BATAL}
        onMouseOver={(e) => e.currentTarget.style.background = '#fff1f2'}
        onMouseOut={(e) => e.currentTarget.style.background = '#ffffff'}
      >
        <X size={14} />
        <span>Batalkan Posting</span>
      </button>
    );
  }

  return null;
}

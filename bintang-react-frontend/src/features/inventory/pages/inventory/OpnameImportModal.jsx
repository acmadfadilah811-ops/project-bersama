import { ChevronDown } from 'lucide-react';

export default function OpnameImportModal(props) {
  const { handleDownloadTemplateRange, handleImportCsv, importFile, importResult, importing, setImportFile, setShowImportModal, setShowTemplateDropdown, showTemplateDropdown, templateDownloading, templateRanges } = props;
  return (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(15, 23, 42, 0.4)', backdropFilter: 'blur(2px)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000 }}>
          <div style={{ background: '#ffffff', borderRadius: '8px', width: '90%', maxWidth: '520px', boxShadow: '0 20px 25px -5px rgba(0,0,0,0.1)', overflow: 'hidden' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '16px 20px', borderBottom: '1px solid #e2e8f0' }}>
              <h3 style={{ fontSize: '15px', fontWeight: 'bold', color: '#1e293b', margin: 0 }}>Import Opname Stok (CSV)</h3>
              <button onClick={() => setShowImportModal(false)} style={{ background: '#f1f5f9', border: 0, padding: '6px 16px', borderRadius: '4px', cursor: 'pointer', fontSize: '13px', fontWeight: '600', color: '#475569' }}>Tutup</button>
            </div>
            <div style={{ padding: '20px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
              <div style={{ position: 'relative', width: 'fit-content' }}>
                <button
                  type="button"
                  onClick={() => setShowTemplateDropdown((prev) => !prev)}
                  disabled={templateDownloading}
                  style={{ display: 'flex', alignItems: 'center', gap: '6px', border: '1px solid #bae6fd', background: '#f0f9ff', color: '#0085ca', padding: '8px 14px', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold', cursor: templateDownloading ? 'not-allowed' : 'pointer' }}
                >
                  <span>{templateDownloading ? 'Mengunduh...' : 'Download Template'}</span>
                  <ChevronDown size={14} />
                </button>
                {showTemplateDropdown && (
                  <>
                    <div onClick={() => setShowTemplateDropdown(false)} style={{ position: 'fixed', inset: 0, zIndex: 40 }} />
                    <div style={{ position: 'absolute', top: 'calc(100% + 4px)', left: 0, background: '#ffffff', border: '1px solid #cbd5e1', borderRadius: '6px', boxShadow: '0 10px 15px -3px rgba(0,0,0,0.1)', width: '200px', maxHeight: '220px', overflowY: 'auto', zIndex: 50 }}>
                      {templateRanges.map((r) => (
                        <button
                          key={r.start}
                          type="button"
                          onClick={() => handleDownloadTemplateRange(r.start, r.end)}
                          style={{ width: '100%', textAlign: 'left', border: 0, background: 'transparent', padding: '10px 14px', fontSize: '13px', color: '#334155', cursor: 'pointer', borderBottom: '1px solid #f1f5f9' }}
                        >
                          Baris {r.start} - {r.end}
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
              <p style={{ fontSize: '12px', color: '#64748b', margin: 0 }}>
                <strong style={{ color: '#334155' }}>Import dari CSV (maks. 500 baris)</strong><br />
                Import dikelompokkan berdasarkan rak, 1 produk dapat ditulis dalam beberapa baris jika berbeda rak.
                Produk dicocokkan berdasarkan SKU, lalu nama produk bila SKU kosong.
              </p>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <input type="file" accept=".csv,text/csv" onChange={(e) => setImportFile(e.target.files[0] || null)} style={{ fontSize: '13px' }} />
                {importFile && (
                  <button type="button" onClick={() => setImportFile(null)} style={{ border: '1px solid #cbd5e1', background: '#ffffff', color: '#475569', padding: '6px 12px', borderRadius: '4px', fontSize: '12px', fontWeight: '600', cursor: 'pointer' }}>
                    Hapus semua file
                  </button>
                )}
              </div>
              {importResult && (
                <div style={{ fontSize: '12px', background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: '6px', padding: '10px 12px' }}>
                  <div style={{ color: '#16a34a', fontWeight: 'bold', marginBottom: importResult.errors.length ? 6 : 0 }}>{importResult.createdCount} produk berhasil ditambahkan.</div>
                  {importResult.errors.length > 0 && (
                    <ul style={{ margin: 0, paddingLeft: 18, color: '#dc2626' }}>
                      {importResult.errors.map((e, i) => <li key={i}>{e}</li>)}
                    </ul>
                  )}
                </div>
              )}
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '12px', padding: '16px 20px', borderTop: '1px solid #e2e8f0', background: '#f8fafc' }}>
              <button onClick={() => setShowImportModal(false)} style={{ background: '#ffffff', border: '1px solid #cbd5e1', borderRadius: '4px', padding: '8px 20px', fontSize: '13px', fontWeight: 'bold', color: '#475569', cursor: 'pointer' }}>Batal</button>
              <button
                onClick={handleImportCsv}
                disabled={!importFile || importing}
                style={{ background: (!importFile || importing) ? '#93c5fd' : '#0085ca', border: 0, borderRadius: '4px', padding: '8px 24px', fontSize: '13px', fontWeight: 'bold', color: '#ffffff', cursor: (!importFile || importing) ? 'not-allowed' : 'pointer' }}
              >
                {importing ? 'Memproses...' : 'Post Sekarang'}
              </button>
            </div>
          </div>
        </div>
  );
}

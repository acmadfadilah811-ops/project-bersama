import { Search, Plus, CloudUpload, Settings, ChevronsUpDown } from 'lucide-react';

import { Select } from '../components/PageShell';
import { todayISO } from '../../../../utils/date';

export default function OpnameListView(props) {
  const { currentPage, fetchDocumentDetail, handleSort, handleStateChange, listLoading, openSettingsPanel, pageSize, paginatedList, searchQuery, setCatatan, setCurrentPage, setImportFile, setImportResult, setPageSize, setSearchQuery, setShowImportModal, setTanggal, sortKey, totalCount } = props;
  return (
        <div style={{ padding: '8px 0' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
            <div>
              <h2 style={{ fontSize: '16px', fontWeight: 'bold', color: '#1e293b', margin: 0 }}>Opname Stok</h2>
              <span style={{ fontSize: '12px', color: '#64748b', marginTop: '2px', display: 'block' }}>{totalCount} Opname Stok</span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <button
                type="button"
                onClick={openSettingsPanel}
                style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#ffffff', border: '1px solid #e2e8f0', color: '#64748b', width: '34px', height: '34px', borderRadius: '50%', cursor: 'pointer', boxShadow: '0 1px 2px rgba(0, 0, 0, 0.05)' }}
                title="Pengaturan Opname"
              >
                <Settings size={16} />
              </button>

              <button
                type="button"
                onClick={() => { setImportResult(null); setImportFile(null); setShowImportModal(true); }}
                style={{ display: 'flex', alignItems: 'center', gap: '6px', background: '#0085ca', color: '#ffffff', border: 0, padding: '0 16px', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold', cursor: 'pointer', height: '34px', boxShadow: '0 2px 4px rgba(0, 133, 202, 0.15)' }}
              >
                <CloudUpload size={14} />
                <span>Import</span>
              </button>

              <button
                type="button"
                onClick={() => {
                  setTanggal(todayISO());
                  setCatatan('');
                  handleStateChange('create');
                }}
                style={{ display: 'flex', alignItems: 'center', gap: '6px', background: '#0085ca', color: '#ffffff', border: 0, padding: '0 16px', borderRadius: '6px', fontSize: '13px', fontWeight: 'bold', cursor: 'pointer', height: '34px', boxShadow: '0 2px 4px rgba(0, 133, 202, 0.15)' }}
              >
                <Plus size={14} />
                <span>Tambah</span>
              </button>
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', marginBottom: '16px' }}>
            <div style={{ position: 'relative', width: '240px' }}>
              <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: '#94a3b8' }} />
              <input
                type="text"
                placeholder="Cari No. Opname Stok"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                style={{ width: '100%', border: '1px solid #cbd5e1', borderRadius: '6px', padding: '8px 10px 8px 32px', fontSize: '13px', outline: 'none', boxSizing: 'border-box', height: '34px' }}
              />
            </div>
          </div>

          <div style={{ overflowX: 'scroll', marginTop: '8px' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left', minWidth: '860px' }}>
              <thead>
                <tr style={{ background: '#f8fafc' }}>
                  <th onClick={() => handleSort('no')} style={{ padding: '14px 20px', fontSize: '13px', fontWeight: 'bold', color: '#475569', cursor: 'pointer', userSelect: 'none', borderBottom: '1px solid #e2e8f0', borderTop: '1px solid #e2e8f0' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><span>No.</span><ChevronsUpDown size={14} style={{ color: sortKey === 'no' ? '#0085ca' : '#94a3b8' }} /></div>
                  </th>
                  <th onClick={() => handleSort('date')} style={{ padding: '14px 20px', fontSize: '13px', fontWeight: 'bold', color: '#475569', cursor: 'pointer', userSelect: 'none', borderBottom: '1px solid #e2e8f0', borderTop: '1px solid #e2e8f0' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><span>Tanggal</span><ChevronsUpDown size={14} style={{ color: sortKey === 'date' ? '#0085ca' : '#94a3b8' }} /></div>
                  </th>
                  <th onClick={() => handleSort('note')} style={{ padding: '14px 20px', fontSize: '13px', fontWeight: 'bold', color: '#475569', cursor: 'pointer', userSelect: 'none', borderBottom: '1px solid #e2e8f0', borderTop: '1px solid #e2e8f0' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><span>Catatan</span><ChevronsUpDown size={14} style={{ color: sortKey === 'note' ? '#0085ca' : '#94a3b8' }} /></div>
                  </th>
                  <th onClick={() => handleSort('status')} style={{ padding: '14px 20px', fontSize: '13px', fontWeight: 'bold', color: '#475569', cursor: 'pointer', userSelect: 'none', borderBottom: '1px solid #e2e8f0', borderTop: '1px solid #e2e8f0' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><span>Status</span><ChevronsUpDown size={14} style={{ color: sortKey === 'status' ? '#0085ca' : '#94a3b8' }} /></div>
                  </th>
                  <th onClick={() => handleSort('receivedBy')} style={{ padding: '14px 20px', fontSize: '13px', fontWeight: 'bold', color: '#475569', cursor: 'pointer', userSelect: 'none', borderBottom: '1px solid #e2e8f0', borderTop: '1px solid #e2e8f0' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><span>Diterima Oleh</span><ChevronsUpDown size={14} style={{ color: sortKey === 'receivedBy' ? '#0085ca' : '#94a3b8' }} /></div>
                  </th>
                </tr>
              </thead>
              <tbody>
                {paginatedList.length === 0 ? (
                  <tr>
                    <td colSpan={5} style={{ padding: '40px 20px', textAlign: 'center', borderBottom: '1px solid #e2e8f0' }}>
                      <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                        <span style={{ fontSize: '14px', color: '#64748b', marginTop: '16px', fontWeight: 'bold' }}>{listLoading ? 'Memuat...' : 'No Data'}</span>
                      </div>
                    </td>
                  </tr>
                ) : (
                  paginatedList.map((row) => (
                    <tr key={row.id} className="pi-table-row-hover">
                      <td
                        onClick={async () => {
                          await fetchDocumentDetail(row.id);
                          handleStateChange('detail');
                        }}
                        style={{ padding: '14px 20px', fontSize: '13px', fontWeight: 'semibold', color: '#3b82f6', borderBottom: '1px solid #e2e8f0', cursor: 'pointer' }}
                      >
                        {row.no}
                      </td>
                      <td style={{ padding: '14px 20px', fontSize: '13px', color: '#334155', borderBottom: '1px solid #e2e8f0' }}>{row.date}</td>
                      <td style={{ padding: '14px 20px', fontSize: '13px', color: '#334155', borderBottom: '1px solid #e2e8f0' }}>{row.note}</td>
                      <td style={{ padding: '14px 20px', borderBottom: '1px solid #e2e8f0' }}>
                        <span style={{ background: row.status === 'Draft' ? '#ffedd5' : row.status === 'Selesai' ? '#dcfce7' : '#fee2e2', color: row.status === 'Draft' ? '#ea580c' : row.status === 'Selesai' ? '#16a34a' : '#dc2626', padding: '4px 8px', borderRadius: '4px', fontSize: '11px', fontWeight: 'bold' }}>{row.status}</span>
                      </td>
                      <td style={{ padding: '14px 20px', fontSize: '13px', color: '#475569', borderBottom: '1px solid #e2e8f0' }}>{row.receivedBy}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination Footer — format sama seperti Halaman Produk (instruksi user 2026-09-05) */}
          <div className="pi-pagination-container">
            <div className="pi-pagination-left" />
            <div className="pi-pagination-right">
              <Select
                value={String(pageSize)}
                onChange={(e) => { setPageSize(Number(e.target.value)); setCurrentPage(1); }}
              >
                <option value="10">10/page</option>
                <option value="20">20/page</option>
                <option value="50">50/page</option>
              </Select>
              <span>Total {totalCount}</span>
              <div className="pi-pagination-pages">
                <button
                  className="pi-pagination-btn"
                  disabled={currentPage <= 1}
                  onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                >
                  &lt;
                </button>
                <span className="pi-pagination-active-page">
                  {currentPage} / {Math.max(1, Math.ceil(totalCount / pageSize))}
                </span>
                <button
                  className="pi-pagination-btn"
                  disabled={currentPage >= Math.ceil(totalCount / pageSize)}
                  onClick={() => setCurrentPage((p) => Math.min(Math.ceil(totalCount / pageSize) || 1, p + 1))}
                >
                  &gt;
                </button>
              </div>
              <div className="pi-pagination-goto">
                <span>Go to</span>
                <input
                  type="text"
                  value={currentPage}
                  onChange={(e) => {
                    const raw = e.target.value.replace(/[^0-9]/g, '');
                    if (!raw) return;
                    const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));
                    setCurrentPage(Math.min(totalPages, Math.max(1, Number(raw))));
                  }}
                  style={{ width: '40px', textAlign: 'center', height: '28px', border: '1px solid #e2e8f0', borderRadius: '6px' }}
                />
              </div>
            </div>
          </div>
        </div>
  );
}

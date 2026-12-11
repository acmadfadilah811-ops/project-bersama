import { useState } from 'react';
import { ChevronDown, ChevronUp, Check, MoreHorizontal } from 'lucide-react';

export const OPNAME_ROLE_OPTIONS = [
  'Perpajakan', 'Logistik + Gudang', 'Purchase + Stok', 'Penjualan + Stok', 'Admin Penjualan',
  'Laporan', 'POS Staff Senior', 'POS Staff', 'Staff', 'Asisten Supervisor', 'Supervisor',
];

/** Section "Terapkan di" mandiri milik satu checkbox (Qty Sistem atau Qty Selisih). */
export default function TerapkanDiSection({ roles, onToggleRole, onPilihSemua, onKosongkan }) {
  const [open, setOpen] = useState(true);
  const [showMenu, setShowMenu] = useState(false);

  return (
    <div style={{ paddingLeft: '26px', paddingBottom: '8px' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 0 6px', borderBottom: '1px solid #f1f5f9' }}>
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          style={{ display: 'flex', alignItems: 'center', gap: '8px', border: 0, background: 'transparent', color: '#1e293b', fontSize: '13px', fontWeight: '600', cursor: 'pointer', padding: 0 }}
        >
          {open ? <ChevronUp size={16} style={{ color: '#0085ca' }} /> : <ChevronDown size={16} style={{ color: '#0085ca' }} />}
          <span>Terapkan di</span>
        </button>
        <div style={{ position: 'relative' }}>
          <button
            type="button"
            onClick={() => setShowMenu((prev) => !prev)}
            style={{ border: 0, background: 'transparent', color: '#64748b', cursor: 'pointer', padding: '4px', display: 'flex', alignItems: 'center' }}
          >
            <MoreHorizontal size={18} />
          </button>
          {showMenu && (
            <>
              <div onClick={() => setShowMenu(false)} style={{ position: 'fixed', inset: 0, zIndex: 40 }} />
              <div style={{ position: 'absolute', right: 0, top: 'calc(100% + 4px)', background: '#ffffff', border: '1px solid #cbd5e1', borderRadius: '6px', boxShadow: '0 10px 15px -3px rgba(0,0,0,0.1)', width: '170px', zIndex: 50, overflow: 'hidden' }}>
                <button
                  type="button"
                  onClick={() => { onPilihSemua(); setShowMenu(false); }}
                  style={{ width: '100%', textAlign: 'left', border: 0, background: 'transparent', padding: '10px 14px', fontSize: '13px', fontWeight: 'bold', color: '#334155', cursor: 'pointer' }}
                >
                  Pilih Semua
                </button>
                <button
                  type="button"
                  onClick={() => { onKosongkan(); setShowMenu(false); }}
                  style={{ width: '100%', textAlign: 'left', border: 0, background: 'transparent', padding: '10px 14px', fontSize: '13px', color: '#334155', cursor: 'pointer' }}
                >
                  Kosongkan pilihan
                </button>
              </div>
            </>
          )}
        </div>
      </div>

      {open && (
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          {OPNAME_ROLE_OPTIONS.map((role) => {
            const isChecked = roles.includes(role);
            return (
              <label key={role} style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '12px 0', fontSize: '13px', color: '#334155', cursor: 'pointer', borderBottom: '1px solid #f1f5f9' }}>
                <input type="checkbox" checked={isChecked} onChange={() => onToggleRole(role)} style={{ display: 'none' }} />
                <div style={{
                  width: '16px',
                  height: '16px',
                  border: isChecked ? '1.5px solid #0085ca' : '1.5px solid #cbd5e1',
                  borderRadius: '4px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: isChecked ? '#0085ca' : 'transparent',
                  transition: 'all 0.15s'
                }}>
                  {isChecked && <Check size={10} style={{ color: '#ffffff', strokeWidth: 3 }} />}
                </div>
                <span>{role}</span>
              </label>
            );
          })}
        </div>
      )}
    </div>
  );
}

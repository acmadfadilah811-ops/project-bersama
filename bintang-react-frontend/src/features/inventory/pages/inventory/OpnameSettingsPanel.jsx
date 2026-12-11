import { X, Check } from 'lucide-react';

import TerapkanDiSection, { OPNAME_ROLE_OPTIONS } from './OpnameTerapkanDiSection';

export default function OpnameSettingsPanel(props) {
  const { applyToRolesSelisih, applyToRolesSistem, handleSaveSettings, hideQtySelisih, hideQtySistem, setApplyToRolesSelisih, setApplyToRolesSistem, setHideQtySelisih, setHideQtySistem, setShowSettingsPanel, settingsSaving, toggleRoleIn } = props;
  return (
        <div style={{ position: 'fixed', inset: 0, zIndex: 9998, display: 'flex', justifyContent: 'flex-end' }}>
          <div onClick={() => setShowSettingsPanel(false)} style={{ position: 'absolute', inset: 0, background: 'rgba(15, 23, 42, 0.3)' }}></div>
          <div style={{ position: 'relative', width: '100%', maxWidth: '380px', background: '#ffffff', boxShadow: '-8px 0 24px rgba(0,0,0,0.12)', display: 'flex', flexDirection: 'column', height: '100%' }}>
            <div style={{ padding: '16px 20px', borderBottom: '1px solid #e2e8f0', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: '15px', fontWeight: 'bold', color: '#1e293b', margin: 0 }}>Atur Stok Opname</h3>
              <button onClick={() => setShowSettingsPanel(false)} style={{ background: 'transparent', border: 0, color: '#64748b', cursor: 'pointer' }}><X size={18} /></button>
            </div>

            <div style={{ flex: 1, overflowY: 'auto', padding: '16px 20px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '12px', padding: '12px 0', fontSize: '13px', color: hideQtySistem ? '#0085ca' : '#334155', fontWeight: hideQtySistem ? '600' : 'normal', cursor: 'pointer' }}>
                <input type="checkbox" checked={hideQtySistem} onChange={(e) => setHideQtySistem(e.target.checked)} style={{ display: 'none' }} />
                <div style={{
                  width: '18px',
                  height: '18px',
                  border: hideQtySistem ? '2px solid #0085ca' : '2px solid #cbd5e1',
                  borderRadius: '4px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: hideQtySistem ? '#0085ca' : '#ffffff',
                  transition: 'all 0.15s'
                }}>
                  {hideQtySistem && <Check size={12} style={{ color: '#ffffff', strokeWidth: 3 }} />}
                </div>
                <span>Sembunyikan Qty Sistem</span>
              </label>
              {hideQtySistem && (
                <TerapkanDiSection
                  roles={applyToRolesSistem}
                  onToggleRole={toggleRoleIn(setApplyToRolesSistem)}
                  onPilihSemua={() => setApplyToRolesSistem([...OPNAME_ROLE_OPTIONS])}
                  onKosongkan={() => setApplyToRolesSistem([])}
                />
              )}

              <label style={{ display: 'flex', alignItems: 'center', gap: '12px', padding: '12px 0', fontSize: '13px', color: hideQtySelisih ? '#0085ca' : '#334155', fontWeight: hideQtySelisih ? '600' : 'normal', cursor: 'pointer', borderTop: '1px solid #f1f5f9' }}>
                <input type="checkbox" checked={hideQtySelisih} onChange={(e) => setHideQtySelisih(e.target.checked)} style={{ display: 'none' }} />
                <div style={{
                  width: '18px',
                  height: '18px',
                  border: hideQtySelisih ? '2px solid #0085ca' : '2px solid #cbd5e1',
                  borderRadius: '4px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: hideQtySelisih ? '#0085ca' : '#ffffff',
                  transition: 'all 0.15s'
                }}>
                  {hideQtySelisih && <Check size={12} style={{ color: '#ffffff', strokeWidth: 3 }} />}
                </div>
                <span>Sembunyikan Qty Selisih</span>
              </label>
              {hideQtySelisih && (
                <TerapkanDiSection
                  roles={applyToRolesSelisih}
                  onToggleRole={toggleRoleIn(setApplyToRolesSelisih)}
                  onPilihSemua={() => setApplyToRolesSelisih([...OPNAME_ROLE_OPTIONS])}
                  onKosongkan={() => setApplyToRolesSelisih([])}
                />
              )}
            </div>

            <div style={{ padding: '16px 20px', borderTop: '1px solid #e2e8f0' }}>
              <button
                type="button"
                onClick={handleSaveSettings}
                disabled={settingsSaving}
                style={{ width: '100%', background: settingsSaving ? '#93c5fd' : '#0085ca', color: '#ffffff', border: 0, borderRadius: '6px', padding: '10px', fontSize: '13px', fontWeight: 'bold', cursor: settingsSaving ? 'not-allowed' : 'pointer' }}
              >
                {settingsSaving ? 'Menyimpan...' : 'Terapkan'}
              </button>
            </div>
          </div>
        </div>
  );
}

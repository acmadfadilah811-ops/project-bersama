import { anggotaDivisi } from '../../../utils/divisi';
import { useState, useEffect, useMemo } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../../../context/AuthContext';
import useProductionData from './hooks/useProductionData';
import { todayISO } from '../../../utils/date';
import {
  Globe,
  Package,
  Users,
  Tag,
  FolderTree,
  Bell,
  Inbox,
  ClipboardList,
  ChevronLeft,
  ChevronRight,
  ArrowLeft,
  Kanban,
  Wrench,
  History,
  Undo2,
} from 'lucide-react';

// Staff Modals & Views
import ClaimPool from './components/ClaimPool';
import KanbanPersonal from './components/KanbanPersonal';
import WorkspaceSPK from './components/WorkspaceSPK';
import ForwardJobModal from '../components/modals/ForwardJobModal';
import SplitOperatorModal from '../components/modals/SplitOperatorModal';

// Admin / Manager Panels
import GlobalListPanel from './panels/GlobalListPanel';
import InventoryPanel from './panels/InventoryPanel';
import CustomerPanel from './panels/CustomerPanel';
import PricelistPanel from './panels/PricelistPanel';
import DivisionPanel from './panels/DivisionPanel';
import ActivityLogsPanel from './panels/ActivityLogsPanel';
import KanbanGlobalPanel from './panels/KanbanGlobalPanel';
import PengembalianKanbanPanel from './panels/PengembalianKanbanPanel';
import KembalikanJobModal from '../components/modals/KembalikanJobModal';
import PapanKerjaSpkPanel from './panels/PapanKerjaSpkPanel';
import MesinPanel from './panels/MesinPanel';
import LogPenggunaanMesinPanel from './panels/LogPenggunaanMesinPanel';
import DeadlineBadge, { getDeadlineTier } from '../components/DeadlineBadge';
import JobMacetBadge, { getMacetInfo } from '../components/JobMacetBadge';

// SPV/Kordiv: mengawasi & menugaskan job tim, tidak pernah "mengerjakan"
// job sendiri (lihat JobBoardViewSet.get_queryset() backend) -- dipakai
// juga di StaffDashboard, reuse langsung bukan diimplementasikan ulang.
import KordivSpvTeamBoard from '../../dashboard/components/KordivSpvTeamBoard';
import { useMenuStarfoto } from '../../starfoto/hooks/useMenuSesiFoto';

// --- DYNAMIC MINI CALENDAR COMPONENT ---
function MiniCalendar() {
  const [currentDate, setCurrentDate] = useState(new Date());

  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();

  const monthNames = [
    'Januari',
    'Februari',
    'Maret',
    'April',
    'Mei',
    'Juni',
    'Juli',
    'Agustus',
    'September',
    'Oktober',
    'November',
    'Desember',
  ];

  const handlePrevMonth = () => {
    setCurrentDate(new Date(year, month - 1, 1));
  };

  const handleNextMonth = () => {
    setCurrentDate(new Date(year, month + 1, 1));
  };

  const firstDayIndex = new Date(year, month, 1).getDay();
  const totalDays = new Date(year, month + 1, 0).getDate();

  const days = [];
  for (let i = 0; i < firstDayIndex; i++) {
    days.push(
      <div key={`empty-${i}`} className="p-0.5 text-[9px] text-transparent">
        .
      </div>
    );
  }

  const today = new Date();
  for (let d = 1; d <= totalDays; d++) {
    const isToday =
      today.getDate() === d && today.getMonth() === month && today.getFullYear() === year;
    days.push(
      <div
        key={`day-${d}`}
        className={`p-0.5 text-[9px] text-center rounded font-bold ${
          isToday
            ? 'bg-indigo-650 bg-indigo-600 text-white shadow-sm'
            : 'text-slate-600 hover:bg-slate-100'
        }`}
      >
        {d}
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center w-full select-none">
      <div className="flex justify-between items-center w-full mb-1">
        <button
          onClick={handlePrevMonth}
          className="px-1 text-slate-400 hover:text-indigo-600 font-extrabold text-xs cursor-pointer"
        >
          &lsaquo;
        </button>
        <span className="text-[8.5px] font-extrabold uppercase tracking-wide text-slate-700">
          {monthNames[month]} {year}
        </span>
        <button
          onClick={handleNextMonth}
          className="px-1 text-slate-400 hover:text-indigo-600 font-extrabold text-xs cursor-pointer"
        >
          &rsaquo;
        </button>
      </div>
      <div className="grid grid-cols-7 w-full text-center text-[8.5px] text-slate-400 font-extrabold mb-1">
        <div>M</div>
        <div>S</div>
        <div>S</div>
        <div>R</div>
        <div>K</div>
        <div>J</div>
        <div>S</div>
      </div>
      <div className="grid grid-cols-7 gap-0.5 w-full font-bold">{days}</div>
    </div>
  );
}

export default function ProductionApp() {
  const { user, businessSettings } = useAuth();
  const menuStarfoto = useMenuStarfoto();

  // Sidebar Collapsed States
  const [leftCollapsed, setLeftCollapsed] = useState(false);
  const [rightCollapsed, setRightCollapsed] = useState(false);

  // Real-time Clock State
  const [timeString, setTimeString] = useState('');

  const [isAdminMode, setIsAdminMode] = useState(false);
  const [modeInitialized, setModeInitialized] = useState(false);

  // Active Tab: default based on active mode
  const [activeTab, setActiveTab] = useState('');

  const {
    jobs,
    claimPool,
    claimPoolCount,
    produkPilihan,
    fetchProdukPilihan,
    doneJobs,
    doneJobsCount,
    loading,
    tahapList,
    staffList,
    inventory,
    customers,
    divisions,
    globalJobs,
    logs,
    error,
    fetchClaimPool,
    fetchMyActiveJobs,
    fetchMyDoneJobs,
    fetchMetadata,
    fetchAdminData,
    fetchCustomers,
    fetchDivisions,
    claimJobs,
    assignJobsToStaff,
    startJob,
    forwardJob,
    bagiOperatorJob,
  } = useProductionData();

  // Antrean Global Divisi -- filter/paginasi (fitur redesign kanban 2026-09-07).
  const [claimPoolPage, setClaimPoolPage] = useState(1);
  const [claimPoolPageSize, setClaimPoolPageSize] = useState(30);
  const [claimPoolTahap, setClaimPoolTahap] = useState('');
  // Urutan Antrean Global (SPK-02 UAT, 2026-09-29): '' = bawaan (terbaru
  // dulu), 'waktu_masuk' = FIFO, 'deadline' = tersegera dulu.
  const [claimPoolUrutan, setClaimPoolUrutan] = useState('');
  // Cari order + filter produk Antrean Global (fitur 2026-12-02). `claimPoolSearchInput`
  // = nilai kotak ketik (langsung), `claimPoolSearch` = nilai yang DIKIRIM ke server
  // setelah jeda 400ms -- sama pola debounce dengan GlobalListPanel.jsx, supaya tidak
  // fetch ke server di setiap ketikan huruf.
  const [claimPoolSearchInput, setClaimPoolSearchInput] = useState('');
  const [claimPoolSearch, setClaimPoolSearch] = useState('');
  const [claimPoolProduk, setClaimPoolProduk] = useState('');
  useEffect(() => {
    const id = setTimeout(() => setClaimPoolSearch(claimPoolSearchInput.trim()), 400);
    return () => clearTimeout(id);
  }, [claimPoolSearchInput]);

  // Kanban Personal -- kategori aktif yang ditampilkan penuh di tengah
  // (redesign navigasi 2026-09-07: sebelumnya 4 kolom sekaligus berdampingan,
  // sekarang kategori jadi sub-menu di kiri, tengah cuma render 1 kategori
  // penuh lebar biar tetap rapi/scalable kalau isinya banyak).
  const [kanbanCategory, setKanbanCategory] = useState('todo');

  // Pekerjaan Saya -- kolom Selesai, rentang tanggal default hari ini.
  // Pakai todayISO() (utils/date.js, tanggal lokal) -- BUKAN
  // toISOString().slice(0,10) yang sebelumnya dipakai di sini: itu tanggal
  // UTC, jadi dini hari WIB (00:00-07:00) selalu jatuh ke "kemarin" dan
  // pekerjaan yang baru diselesaikan hari itu tidak ketemu di kolom Selesai
  // (bug ditemukan user 2026-09-07).
  const [donePage, setDonePage] = useState(1);
  const [donePageSize] = useState(20);
  const [doneDateFrom, setDoneDateFrom] = useState(todayISO());
  const [doneDateTo, setDoneDateTo] = useState(todayISO());

  const getDashboardUrl = () => {
    if (['owner', 'manager', 'admin'].includes(user?.role?.toLowerCase())) return '/dashboard';
    return '/staff-dashboard';
  };

  // Selected states for modals
  const [selectedWorkspaceJob, setSelectedWorkspaceJob] = useState(null);

  // Pindah menu navigasi harus menutup workspace SPK yang sedang terbuka --
  // sebelumnya klik menu lain saat workspace terbuka cuma ganti activeTab di
  // belakang layar, tampilan tengah tetap "nyangkut" di WorkspaceSPK karena
  // render utama cuma cek `selectedWorkspaceJob` (bug ditemukan user 2026-09-07).
  const handleTabChange = (tabId) => {
    setSelectedWorkspaceJob(null);
    setActiveTab(tabId);
  };
  const [selectedForwardJob, setSelectedForwardJob] = useState(null);
  // Operator membagi sisa qty job ke operator lain (2026-11-24).
  const [selectedSplitJob, setSelectedSplitJob] = useState(null);
  // Pengembalian SPK ke tahap sebelumnya (PRD-05 UAT).
  const [kembalikanJob, setKembalikanJob] = useState(null);
  const [savingAction, setSavingAction] = useState(false);

  useEffect(() => {
    const updateTime = () => {
      const now = new Date();
      const h = String(now.getHours()).padStart(2, '0');
      const m = String(now.getMinutes()).padStart(2, '0');
      const s = String(now.getSeconds()).padStart(2, '0');
      setTimeString(`${h}:${m}:${s}`);
    };
    updateTime();
    const interval = setInterval(updateTime, 1000);
    return () => clearInterval(interval);
  }, []);

  // Set isAdminMode ONCE when user data is available (after AuthContext resolves)
  useEffect(() => {
    if (user && !modeInitialized) {
      const roleLower = user.role?.toLowerCase();
      const privileged = ['owner', 'manager', 'admin'].includes(roleLower);
      setIsAdminMode(privileged);
      
      let defaultTab = 'claim_pool';
      if (['owner', 'manager'].includes(roleLower)) {
        defaultTab = 'papan_kerja_spk';
      } else if (roleLower === 'admin') {
        defaultTab = 'global_list';
      } else if (['spv', 'kordiv'].includes(roleLower)) {
        defaultTab = 'tim_saya';
      }
      
      setActiveTab(defaultTab);
      setModeInitialized(true);
    }
  }, [user, modeInitialized]);

  // Fetch data hanya setelah mode diinisialisasi
  useEffect(() => {
    if (!modeInitialized) return;
    fetchMetadata();
    if (isAdminMode) {
      // Admin: fetchAdminData sudah include /jobs/ — tidak perlu fetch lain lagi
      fetchAdminData();
    }
    // Staff: claim pool/kerja aktif/selesai di-lazy-load per tab (lihat efek
    // di bawah) -- tidak perlu ditarik semua sekaligus di sini.
  }, [isAdminMode, modeInitialized, fetchMetadata, fetchAdminData]);

  // Staff: muat/segarkan data tab yang sedang aktif saja -- sebelumnya satu
  // fetch tunggal menarik SELURUH riwayat job (semua status, semua waktu)
  // begitu Papan Kerja SPK dibuka, tanpa peduli tab mana yang sedang
  // dilihat staff. Sekarang cuma tab aktif yang ditarik & dipoll (fitur
  // redesign kanban 2026-09-07).
  useEffect(() => {
    if (!modeInitialized || isAdminMode) return;
    if (activeTab === 'claim_pool') {
      fetchClaimPool({ page: claimPoolPage, pageSize: claimPoolPageSize, tahap: claimPoolTahap, urutan: claimPoolUrutan, search: claimPoolSearch, produk: claimPoolProduk });
      fetchProdukPilihan();
    } else if (activeTab === 'kanban_personal') {
      fetchMyActiveJobs();
      fetchMyDoneJobs({ page: donePage, pageSize: donePageSize, dateFrom: doneDateFrom, dateTo: doneDateTo });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [modeInitialized, isAdminMode, activeTab]);

  // Filter/halaman Antrean Global Divisi berubah -> refetch (reset ke
  // halaman 1 saat tahap/cari/produk berubah, bukan saat page itu sendiri berubah).
  useEffect(() => {
    if (!modeInitialized || isAdminMode || activeTab !== 'claim_pool') return;
    fetchClaimPool({ page: claimPoolPage, pageSize: claimPoolPageSize, tahap: claimPoolTahap, urutan: claimPoolUrutan, search: claimPoolSearch, produk: claimPoolProduk }, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [claimPoolPage, claimPoolPageSize, claimPoolTahap, claimPoolUrutan, claimPoolSearch, claimPoolProduk]);

  useEffect(() => {
    setClaimPoolPage(1);
  }, [claimPoolTahap, claimPoolUrutan, claimPoolSearch, claimPoolProduk]);

  // Filter/halaman kolom Selesai berubah -> refetch.
  useEffect(() => {
    if (!modeInitialized || isAdminMode || activeTab !== 'kanban_personal') return;
    fetchMyDoneJobs({ page: donePage, pageSize: donePageSize, dateFrom: doneDateFrom, dateTo: doneDateTo }, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [donePage, doneDateFrom, doneDateTo]);

  useEffect(() => {
    setDonePage(1);
  }, [doneDateFrom, doneDateTo]);

  // Real-time background polling every 5 seconds -- staff cuma poll tab yang
  // sedang aktif (bukan ketiganya sekaligus), dan kolom Selesai TIDAK
  // dipoll supaya tidak mengganggu staff yang sedang menelusuri tanggal lama.
  useEffect(() => {
    if (!modeInitialized) return;
    const intervalId = setInterval(() => {
      if (isAdminMode) {
        fetchAdminData();
      } else if (activeTab === 'claim_pool') {
        fetchClaimPool({}, true);
      } else if (activeTab === 'kanban_personal') {
        fetchMyActiveJobs({}, true);
      }
    }, 5000);
    return () => clearInterval(intervalId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [modeInitialized, isAdminMode, activeTab]);

  // Sync selectedWorkspaceJob with background updates
  useEffect(() => {
    if (selectedWorkspaceJob) {
      const listToSearch = isAdminMode ? globalJobs : [...jobs, ...doneJobs];
      const freshJob = listToSearch.find((j) => j.id === selectedWorkspaceJob.id);
      if (freshJob) {
        if (JSON.stringify(freshJob) !== JSON.stringify(selectedWorkspaceJob)) {
          setSelectedWorkspaceJob(freshJob);
        }
      }
    }
  }, [jobs, doneJobs, globalJobs, selectedWorkspaceJob, isAdminMode]);

  // Lazy load tab data dynamically on activeTab change
  useEffect(() => {
    if (!modeInitialized) return;
    if (activeTab === 'customers') {
      fetchCustomers();
    } else if (activeTab === 'divisions' || activeTab === 'mesin') {
      // 'mesin' juga butuh `divisions` untuk dropdown Divisi di form Tambah/Edit
      // Mesin -- sebelumnya cuma tab 'divisions' yang memicu fetch, jadi dropdown
      // itu selalu kosong dan tidak bisa diisi (bug dilaporkan user 2026-09-09).
      fetchDivisions();
    }
  }, [activeTab, modeInitialized, fetchCustomers, fetchDivisions]);

  // Handle action triggers
  // Klaim satu order/transaksi sekaligus — jobIds bisa lebih dari satu kalau
  // order itu punya beberapa item/baris (qty >1 dengan detail beda-beda).
  const handleClaimMany = async (jobIds) => {
    const res = await claimJobs(jobIds);
    if (res.ok) {
      alert(jobIds.length > 1 ? `${jobIds.length} pekerjaan berhasil diklaim!` : 'Pekerjaan berhasil diklaim!');
    } else {
      alert(res.error);
    }
  };

  const handleStart = async (jobId) => {
    const res = await startJob(jobId);
    if (res.ok) {
      if (selectedWorkspaceJob && selectedWorkspaceJob.id === jobId) {
        setSelectedWorkspaceJob((prev) => ({ ...prev, status_pekerjaan: 'dikerjakan' }));
      }
    } else {
      alert(res.error);
    }
  };

  const handleComplete = (job) => {
    setSelectedForwardJob(job);
  };

  const handleSplit = (job) => {
    setSelectedSplitJob(job);
  };

  const handleSplitSubmit = async (jobId, payload) => {
    setSavingAction(true);
    const res = await bagiOperatorJob(jobId, payload);
    setSavingAction(false);
    if (res.ok) setSelectedSplitJob(null);
    return res;
  };

  const handleForwardSubmit = async (jobId, data) => {
    setSavingAction(true);
    const res = await forwardJob(jobId, data);
    setSavingAction(false);
    if (res.ok) {
      setSelectedForwardJob(null);
      setSelectedWorkspaceJob(null);
      alert('Tugas berhasil diperbarui!');
    } else {
      alert(res.error);
    }
  };

  // ClaimPool/KanbanPersonal -- dipakai staff DAN (sejak 2026-09-23) SPV/
  // Kordiv, yang sekarang boleh klaim & kerjakan job sendiri juga (instruksi
  // user), bukan cuma assign ke staff bawahan. Diekstrak jadi fungsi supaya
  // tidak duplikat JSX di dua cabang renderPanel().
  const isSupervisorRole = ['spv', 'kordiv'].includes(user?.role?.toLowerCase());

  const renderClaimPool = () => (
    <ClaimPool
      claimPool={claimPool}
      claimPoolCount={claimPoolCount}
      tahapOptions={tahapList.filter((t) => anggotaDivisi(user, t.divisi))}
      tahapFilter={claimPoolTahap}
      onTahapFilterChange={setClaimPoolTahap}
      searchInput={claimPoolSearchInput}
      onSearchInputChange={setClaimPoolSearchInput}
      produkOptions={produkPilihan}
      produkFilter={claimPoolProduk}
      onProdukFilterChange={setClaimPoolProduk}
      urutan={claimPoolUrutan}
      onUrutanChange={setClaimPoolUrutan}
      page={claimPoolPage}
      pageSize={claimPoolPageSize}
      onPageChange={setClaimPoolPage}
      onPageSizeChange={(size) => { setClaimPoolPageSize(size); setClaimPoolPage(1); }}
      onClaimMany={handleClaimMany}
      loading={loading}
      // SPV/Kordiv saja: bisa langsung tugaskan ke staff bawahan dari
      // Antrean Global, bukan cuma klaim sendiri (instruksi user 2026-09-24).
      staffOptions={isSupervisorRole ? staffList : []}
      onAssignStaff={isSupervisorRole ? assignJobsToStaff : undefined}
      ambangAntreanJam={businessSettings?.job_macet_jam_antrean}
      ambangDikerjakanJam={businessSettings?.job_macet_jam_dikerjakan}
    />
  );

  const renderKanbanPersonal = () => (
    <KanbanPersonal
      category={kanbanCategory}
      activeJobs={jobs}
      doneJobs={doneJobs}
      doneJobsCount={doneJobsCount}
      donePage={donePage}
      donePageSize={donePageSize}
      doneDateFrom={doneDateFrom}
      doneDateTo={doneDateTo}
      onDonePageChange={setDonePage}
      onDoneDateFromChange={setDoneDateFrom}
      onDoneDateToChange={setDoneDateTo}
      onSelectJob={(job) => setSelectedWorkspaceJob(job)}
      onStart={handleStart}
      onComplete={handleComplete}
      onSplit={handleSplit}
    />
  );

  // Render current panel based on active tab
  const renderPanel = () => {
    if (isAdminMode) {
      switch (activeTab) {
        case 'papan_kerja_spk':
          return <PapanKerjaSpkPanel />;
        case 'kanban_global':
          return <KanbanGlobalPanel />;
        case 'pengembalian':
          return <PengembalianKanbanPanel />;
        case 'global_list':
          return <GlobalListPanel />;
        case 'inventory':
          return <InventoryPanel items={inventory} refresh={fetchAdminData} />;
        case 'customers':
          return <CustomerPanel customers={customers} refresh={fetchAdminData} />;
        case 'pricelist':
          return <PricelistPanel />;
        case 'divisions':
          return (
            <DivisionPanel
              divisions={divisions}
              staffList={staffList}
              globalJobs={globalJobs}
              tahapList={tahapList}
              refresh={fetchAdminData}
            />
          );
        case 'mesin':
          return <MesinPanel divisions={divisions} />;
        case 'log-penggunaan-mesin':
          return <LogPenggunaanMesinPanel mode="owner" staffList={staffList} />;
        case 'logs':
          return <ActivityLogsPanel logs={logs} />;
        default:
          if (['owner', 'manager'].includes(user?.role?.toLowerCase())) {
            return <PapanKerjaSpkPanel />;
          }
          return <GlobalListPanel />;
      }
    } else if (['spv', 'kordiv'].includes(user?.role?.toLowerCase())) {
      // SPV/Kordiv: bisa assign job ke staff bawahan (Papan Kerja Tim) DAN
      // klaim & kerjakan job sendiri (Antrean Global/Pekerjaan Saya, reuse
      // komponen staff) -- instruksi user 2026-09-23, sebelumnya cuma
      // assign yang tersedia.
      switch (activeTab) {
        case 'claim_pool':
          return renderClaimPool();
        case 'kanban_personal':
          return renderKanbanPersonal();
        case 'pengembalian':
          return <PengembalianKanbanPanel />;
        case 'logs':
          return <ActivityLogsPanel logs={logs} />;
        case 'tim_saya':
        default:
          return <KordivSpvTeamBoard role={user.role} />;
      }
    } else {
      // Staff Mode Panels
      switch (activeTab) {
        case 'claim_pool':
          return renderClaimPool();
        case 'kanban_personal':
          return renderKanbanPersonal();
        case 'log_mesin_saya':
          return <LogPenggunaanMesinPanel mode="staff" currentUser={user} />;
        case 'pengembalian':
          return <PengembalianKanbanPanel />;
        case 'logs':
          return <ActivityLogsPanel logs={logs} />;
        default:
          return renderClaimPool();
      }
    }
  };

  const roleLower = user?.role?.toLowerCase();
  let menuItems;
  if (['owner', 'manager'].includes(roleLower)) {
    menuItems = [
      { id: 'papan_kerja_spk', label: 'Papan Kerja SPK', icon: ClipboardList },
      { id: 'pengembalian', label: 'Pengembalian SPK', icon: Undo2 },
      { id: 'global_list', label: 'Monitor Pesanan', icon: Globe },
      { id: 'inventory', label: 'Master Inventory', icon: Package },
      { id: 'customers', label: 'Database Konsumen', icon: Users },
      { id: 'pricelist', label: 'Daftar Harga', icon: Tag },
      { id: 'divisions', label: 'Monitoring Divisi', icon: FolderTree },
      { id: 'mesin', label: 'Penggunaan Mesin', icon: Wrench },
      { id: 'log-penggunaan-mesin', label: 'Log Penggunaan Mesin', icon: History },
      { id: 'logs', label: 'Log Aktivitas', icon: Bell },
    ];
  } else if (roleLower === 'admin') {
    menuItems = [
      { id: 'pengembalian', label: 'Pengembalian SPK', icon: Undo2 },
      { id: 'global_list', label: 'Monitor Pesanan', icon: Globe },
      { id: 'inventory', label: 'Master Inventory', icon: Package },
      { id: 'customers', label: 'Database Konsumen', icon: Users },
      { id: 'pricelist', label: 'Daftar Harga', icon: Tag },
      { id: 'divisions', label: 'Monitoring Divisi', icon: FolderTree },
      { id: 'mesin', label: 'Penggunaan Mesin', icon: Wrench },
      { id: 'log-penggunaan-mesin', label: 'Log Penggunaan Mesin', icon: History },
      { id: 'logs', label: 'Log Aktivitas', icon: Bell },
    ];
  } else if (['spv', 'kordiv'].includes(roleLower)) {
    menuItems = [
      { id: 'tim_saya', label: 'Papan Kerja Tim', icon: Users },
      { id: 'claim_pool', label: 'Antrean Global', icon: Inbox },
      { id: 'kanban_personal', label: 'Pekerjaan Saya', icon: ClipboardList },
      { id: 'pengembalian', label: 'Pengembalian SPK', icon: Undo2 },
      { id: 'logs', label: 'Log Aktivitas', icon: Bell },
    ];
  } else {
    menuItems = [
      { id: 'claim_pool', label: 'Antrean Global', icon: Inbox },
      { id: 'kanban_personal', label: 'Pekerjaan Saya', icon: ClipboardList },
      { id: 'pengembalian', label: 'Pengembalian SPK', icon: Undo2 },
      { id: 'log_mesin_saya', label: 'Riwayat Mesin Saya', icon: History },
      { id: 'logs', label: 'Log Aktivitas', icon: Bell },
    ];
    // Fotografer/asisten StarFoto tidak memakai mesin produksi (2026-10-12).
    if (menuStarfoto.sesi) menuItems = menuItems.filter((m) => m.id !== 'log_mesin_saya');
  }

  // Alert Deadline Pekerjaan (ganti Monitor Stok Kritis, fitur 2026-09-07):
  // job mana yang harus dikerjakan duluan berdasarkan urgensi deadline,
  // bertingkat (Terlambat > Hari Ini > Besok > Minggu Ini) lewat
  // getDeadlineTier() -- lihat DeadlineBadge.jsx. Hanya job yang masih
  // butuh dikerjakan (belum selesai/batal) dan punya deadline dalam 7 hari
  // ke depan (atau sudah lewat) yang ditampilkan; job jauh dari deadline
  // tidak perlu bikin panik di widget ini.
  const deadlineAlertJobs = useMemo(() => {
    const sumber = isAdminMode
      ? globalJobs.filter((j) => !['selesai', 'batal'].includes(j.status_pekerjaan))
      : jobs.filter((j) => ['antrean', 'dikerjakan', 'kendala'].includes(j.status_pekerjaan));
    return sumber
      .map((job) => ({ job, tier: getDeadlineTier(job.deadline, job.deadline_jam) }))
      .filter((row) => row.tier && row.tier.priority <= 3)
      .sort((a, b) => a.tier.priority - b.tier.priority || a.tier.daysRemaining - b.tier.daysRemaining);
  }, [isAdminMode, jobs, globalJobs]);

  // Alert Pekerjaan Macet (PRD-10 UAT, 2026-09-29): job yang diam terlalu
  // lama di 'antrean'/'dikerjakan'/'kendala' -- lihat JobMacetBadge.jsx.
  // Beda dari Alert Deadline di atas: itu soal tenggat ke pelanggan, ini
  // soal job yang berhenti bergerak sama sekali tanpa memandang deadline.
  const ambangAntreanJam = businessSettings?.job_macet_jam_antrean;
  const ambangDikerjakanJam = businessSettings?.job_macet_jam_dikerjakan;
  const macetAlertJobs = useMemo(() => {
    const sumber = isAdminMode
      ? globalJobs.filter((j) => !['selesai', 'batal'].includes(j.status_pekerjaan))
      : jobs.filter((j) => ['antrean', 'dikerjakan', 'kendala'].includes(j.status_pekerjaan));
    return sumber
      .map((job) => ({ job, info: getMacetInfo(job, ambangAntreanJam, ambangDikerjakanJam) }))
      .filter((row) => row.info)
      .sort((a, b) => b.info.jamBerlalu - a.info.jamBerlalu);
  }, [isAdminMode, jobs, globalJobs, ambangAntreanJam, ambangDikerjakanJam]);

  // Staff fotografer/asisten StarFoto bekerja lewat menu Sesi Foto saja (2026-10-14):
  // papan kerja tidak menangani usulan tambahan & penutupan sesi.
  // Kecuali yang merangkap divisi lain (2026-12-28): job cetak dsb. tetap lewat papan kerja.
  if (user?.role?.toLowerCase() === 'staff' && menuStarfoto.sesi && !user?.divisi_tambahan?.length) {
    return <Navigate to="/sesi-foto" replace />;
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-screen w-screen bg-[#f1f5f9] text-[#0f172a] p-4 select-none font-sans">
        <div className="max-w-md w-full bg-white border border-[#e2e8f0] rounded-xl p-8 flex flex-col items-center text-center shadow-md gap-6">
          <div className="relative">
            <div className="w-20 h-20 rounded-full bg-rose-50 flex items-center justify-center border-4 border-rose-100">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="36"
                height="36"
                fill="none"
                stroke="#ef4444"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                viewBox="0 0 24 24"
              >
                <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                <path d="M7 11V7a5 5 0 0 1 10 0v4" />
              </svg>
            </div>
            <div className="absolute -bottom-1 -right-1 w-6 h-6 rounded-full bg-rose-600 flex items-center justify-center border border-white text-white text-[11px] font-black">
              !
            </div>
          </div>

          <div className="space-y-2">
            <h2 className="text-lg font-black text-slate-900 uppercase tracking-wide">
              Papan Kerja Ditutup
            </h2>
            <p className="text-[10px] font-extrabold text-slate-500 uppercase tracking-wider">
              PERHATIAN SYSTEM
            </p>
            <p className="text-[12px] text-slate-600 leading-relaxed font-semibold">
              Akses ke Papan Produksi dinonaktifkan secara otomatis. Anda dideteksi belum menekan{' '}
              <strong>Mulai Kerja</strong> atau sudah menekan{' '}
              <strong>Selesai Kerja</strong> untuk hari ini.
            </p>
          </div>

          <div className="w-full bg-slate-50 border border-slate-200 rounded-lg p-4 text-left space-y-2.5">
            <p className="text-[9.5px] font-black text-slate-700 uppercase tracking-wider border-b border-slate-200 pb-1.5 flex items-center gap-1.5">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="12"
                height="12"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                viewBox="0 0 24 24"
              >
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="16" x2="12" y2="12" />
                <line x1="12" y1="8" x2="12.01" y2="8" />
              </svg>
              ATURAN KEAMANAN OPERASIONAL
            </p>
            <div className="flex items-start gap-2.5 text-[11px] text-slate-650">
              <span className="mt-0.5 w-3.5 h-3.5 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center text-[8px] font-black shrink-0">
                ✓
              </span>
              <span>
                <strong>Sesi Kerja Aktif:</strong> Papan produksi dan pengerjaan tugas otomatis
                terbuka.
              </span>
            </div>
            <div className="flex items-start gap-2.5 text-[11px] text-slate-655 text-slate-650">
              <span className="mt-0.5 w-3.5 h-3.5 rounded-full bg-rose-100 text-rose-700 flex items-center justify-center text-[8px] font-black shrink-0">
                ✕
              </span>
              <span>
                <strong>Selesai Kerja:</strong> Papan produksi terkunci kembali demi keamanan
                data dan integritas waktu kerja.
              </span>
            </div>
          </div>

          <button
            onClick={() => (window.location.href = getDashboardUrl())}
            className="w-full py-2.5 bg-indigo-650 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-lg transition-all cursor-pointer text-center text-[12px]"
          >
            Kembali ke Dashboard
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2 p-2 min-h-screen w-full md:h-screen md:w-screen bg-[#f1f5f9] text-[#0f172a] md:overflow-hidden font-sans text-[11px] select-none">
      {/* TOP BAR (HEADER STATUS) */}
      <div className="md:h-12 bg-white border border-[#e2e8f0] rounded-lg px-3 py-2 md:px-4 md:py-0 flex items-center justify-between gap-2 shadow-sm shrink-0">
        <div className="flex items-center gap-2 md:gap-3 min-w-0">
          <button
            onClick={() => (window.location.href = getDashboardUrl())}
            className="flex items-center gap-1 px-2.5 py-1 text-slate-600 hover:text-indigo-600 hover:bg-slate-50 border border-slate-200 rounded-md font-extrabold transition-all cursor-pointer text-[10px]"
            title="Kembali ke Dashboard Utama"
          >
            <ArrowLeft size={11} />
            <span>Kembali</span>
          </button>
          <span className="hidden md:inline text-slate-300 font-light">/</span>

          <div className="flex items-center gap-2 min-w-0">
            <div className="w-5 h-5 rounded bg-indigo-650 bg-indigo-600 text-white flex items-center justify-center font-black text-[10px]">
              P
            </div>
            <div className="hidden md:block font-extrabold text-[12px] text-slate-800 tracking-wider uppercase">
              Papan Produksi
            </div>
            <span className="hidden md:inline text-slate-300 mx-1">|</span>
            <div className="text-[10px] font-extrabold text-slate-500 tracking-wider uppercase flex items-center gap-1">
              <span className="hidden md:inline text-slate-400 text-[9px]">DIVISI:</span>
              <span className="bg-indigo-50 text-indigo-650 text-indigo-600 px-2 py-0.5 rounded font-black text-[9px] uppercase border border-indigo-100">
                {['owner', 'manager', 'admin'].includes(user?.role)
                  ? 'ADMIN'
                  : user?.divisi_nama || 'UMUM'}
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-4 text-[10px] shrink-0">
          <span className="hidden md:flex bg-[#f8fafc] border border-[#e2e8f0] px-3 py-1 rounded-full font-bold items-center gap-1.5 text-slate-700 capitalize">
            <span className="w-1.5 h-1.5 bg-emerald-500 rounded-full animate-pulse"></span>
            <span>
              {user?.username} ({user?.role})
            </span>
          </span>
          <span className="font-extrabold text-slate-800 tracking-wider">{timeString}</span>
        </div>
      </div>

      {/* THREE-COLUMN GRID */}
      <div
        className="flex-1 min-h-0 grid grid-cols-1 md:[grid-template-columns:var(--kolom-papan)] gap-2 transition-all duration-300 relative"
        style={{
          '--kolom-papan': `${leftCollapsed ? '60px' : '220px'} 1fr ${rightCollapsed ? '0px' : '220px'}`,
        }}
      >
        {/* ================= PANEL KIRI ================= */}
        <div className="relative flex flex-col gap-2 min-h-0 md:overflow-y-auto md:pr-0.5">
          <button
            onClick={() => setLeftCollapsed(!leftCollapsed)}
            className="hidden md:flex absolute top-1 right-[-4px] z-10 w-4 h-4 rounded-full border border-slate-200 bg-white shadow-sm items-center justify-center font-extrabold text-slate-400 hover:text-indigo-600 hover:border-indigo-600 transition-all cursor-pointer"
          >
            {leftCollapsed ? <ChevronRight size={10} /> : <ChevronLeft size={10} />}
          </button>

          {!leftCollapsed ? (
            <>
              {/* Profile & Absensi Card -- di HP disembunyikan (absensi lewat menu utama). */}
              <div className="hidden md:flex bg-white border border-[#e2e8f0] rounded-lg p-3 flex-col gap-2 shadow-sm shrink-0">
                <div className="flex items-center gap-2">
                  <div className="w-8 h-8 rounded-full bg-indigo-600 text-white flex items-center justify-center font-extrabold text-sm uppercase">
                    {user?.username?.[0] || 'U'}
                  </div>
                  <div>
                    <h4 className="text-[11px] font-bold text-slate-800 leading-tight capitalize">
                      {user?.username}
                    </h4>
                    <p className="text-[8.5px] text-slate-400 font-extrabold uppercase tracking-wider">
                      {user?.role}
                    </p>
                  </div>
                </div>
                <div className="bg-slate-50 border border-[#e2e8f0] rounded-md p-2 flex flex-col gap-1.5">
                  <div className="flex items-center justify-between text-[8.5px] font-extrabold text-slate-400 tracking-wider">
                    <span>ABSEN HARI INI</span>
                    <span className="bg-emerald-100 text-emerald-800 px-1.5 py-0.5 rounded font-black uppercase text-[8px]">
                      CLOCKED-IN
                    </span>
                  </div>
                  <button
                    onClick={() => {
                      window.location.href = '/attendance';
                    }}
                    className="w-full text-center py-1 bg-white border border-slate-200 hover:bg-slate-50 text-[10px] font-bold rounded-md transition-all cursor-pointer"
                  >
                    ABSENSI PANEL
                  </button>
                </div>
              </div>

              {/* Navigation Menu */}
              <div className="bg-white border border-[#e2e8f0] rounded-lg p-1.5 md:p-3 flex flex-row md:flex-col gap-1 shadow-sm overflow-x-auto">
                <div className="hidden md:block text-[8.5px] font-extrabold uppercase tracking-wide text-slate-400 border-b border-slate-100 pb-1.5 mb-1">
                  NAVIGASI {isAdminMode ? 'ADMIN' : (['spv', 'kordiv'].includes(user?.role?.toLowerCase()) ? 'TIM' : 'STAFF')}
                </div>
                {menuItems.map((item) => {
                  const Icon = item.icon;
                  const isActive = activeTab === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => handleTabChange(item.id)}
                      className={`shrink-0 whitespace-nowrap md:w-full flex items-center gap-2 p-2 rounded-md transition-all text-left text-[10.5px] cursor-pointer ${
                        isActive
                          ? 'bg-indigo-50 text-indigo-600 font-bold md:border-l-2 border-indigo-600'
                          : 'hover:bg-slate-50 text-slate-500 hover:text-slate-800'
                      }`}
                    >
                      <Icon size={14} className={isActive ? 'text-indigo-600' : 'text-slate-400'} />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </div>

              {/* Sub-menu Kanban Personal -- klik kategori -> panel tengah
                  full render kategori itu saja (bukan 4 kolom sekaligus). */}
              {!isAdminMode && activeTab === 'kanban_personal' && (
                <div className="bg-white border border-[#e2e8f0] rounded-lg p-1.5 md:p-3 flex flex-row md:flex-col gap-1 shadow-sm overflow-x-auto">
                  <div className="hidden md:block text-[8.5px] font-extrabold uppercase tracking-wide text-slate-400 border-b border-slate-100 pb-1.5 mb-1">
                    KANBAN PERSONAL
                  </div>
                  {[
                    { id: 'todo', label: 'Antrean Kerja', dot: 'bg-amber-500', count: jobs.filter((j) => j.status_pekerjaan === 'antrean').length },
                    { id: 'progress', label: 'Sedang Dikerjakan', dot: 'bg-indigo-500', count: jobs.filter((j) => j.status_pekerjaan === 'dikerjakan').length },
                    { id: 'done', label: 'Selesai', dot: 'bg-emerald-500', count: doneJobsCount },
                    { id: 'failed', label: 'Gagal/Batal/Kendala', dot: 'bg-rose-500', count: jobs.filter((j) => ['gagal', 'batal', 'kendala'].includes(j.status_pekerjaan)).length },
                  ].map((cat) => {
                    const isActive = kanbanCategory === cat.id;
                    return (
                      <button
                        key={cat.id}
                        onClick={() => { setSelectedWorkspaceJob(null); setKanbanCategory(cat.id); }}
                        className={`shrink-0 whitespace-nowrap md:w-full flex items-center gap-2 p-2 rounded-md transition-all text-left text-[10.5px] cursor-pointer ${
                          isActive
                            ? 'bg-indigo-50 text-indigo-600 font-bold md:border-l-2 border-indigo-600'
                            : 'hover:bg-slate-50 text-slate-500 hover:text-slate-800'
                        }`}
                      >
                        <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${cat.dot}`} />
                        <span className="md:flex-1">{cat.label}</span>
                        <span className={`text-[9px] font-black px-1.5 py-0.5 rounded-full shrink-0 ${isActive ? 'bg-indigo-100 text-indigo-700' : 'bg-slate-100 text-slate-500'}`}>
                          {cat.count}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}
            </>
          ) : (
            // Collapsed Icons
            <div className="bg-white border border-[#e2e8f0] rounded-lg p-2 flex flex-col gap-2 items-center shadow-sm h-full">
              <div className="w-8 h-8 rounded-full bg-indigo-600 text-white flex items-center justify-center font-bold text-xs mb-2">
                {user?.username?.[0]?.toUpperCase() || 'U'}
              </div>
              <div className="w-full border-t border-slate-100 my-1"></div>
              {menuItems.map((item) => {
                const Icon = item.icon;
                const isActive = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    onClick={() => setActiveTab(item.id)}
                    title={item.label}
                    className={`w-8 h-8 flex items-center justify-center rounded-lg transition-all cursor-pointer ${
                      isActive
                        ? 'bg-indigo-50 text-indigo-600 font-bold'
                        : 'hover:bg-slate-50 text-slate-400 hover:text-slate-650'
                    }`}
                  >
                    <Icon size={16} />
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* ================= PANEL TENGAH (WORKSPACE UTAMA) ================= */}
        <div className="bg-white border border-[#e2e8f0] rounded-lg p-2 md:p-3 shadow-md flex flex-col min-h-[60vh] md:min-h-0 md:overflow-y-auto">
          {/* Stats Bar */}
          {activeTab === 'global_list' && isAdminMode && (
            <div className="grid grid-cols-3 gap-2 mb-3 shrink-0">
              <div className="bg-blue-50/50 border border-blue-100 rounded-lg p-2 flex flex-col justify-center">
                <span className="text-[8.5px] font-extrabold uppercase tracking-wider text-blue-500">
                  SPK AKTIF GLOBAL
                </span>
                <div className="text-sm font-black text-blue-700 mt-0.5">
                  {globalJobs.filter((j) => j.status_pekerjaan !== 'selesai').length} SPK
                </div>
              </div>
              <div className="bg-rose-50/50 border border-rose-100 rounded-lg p-2 flex flex-col justify-center">
                <span className="text-[8.5px] font-extrabold uppercase tracking-wider text-rose-500">
                  DEADLINE KRITIS
                </span>
                <div className="text-sm font-black text-rose-700 mt-0.5">
                  {
                    globalJobs.filter(
                      (j) => j.status_pekerjaan !== 'selesai' && j.prioritas === 'tinggi'
                    ).length
                  }{' '}
                  JOB
                </div>
              </div>
              <div className="bg-emerald-50/50 border border-emerald-100 rounded-lg p-2 flex flex-col justify-center">
                <span className="text-[8.5px] font-extrabold uppercase tracking-wider text-emerald-500">
                  STAFF AKTIF
                </span>
                <div className="text-sm font-black text-emerald-700 mt-0.5">
                  {staffList.length} Org
                </div>
              </div>
            </div>
          )}

          <div className="flex-1 min-h-0">
            {selectedWorkspaceJob ? (
              <div className="flex h-full min-h-0 flex-col gap-2">
                <div className="shrink-0 px-1 flex flex-wrap gap-1">
                  <DeadlineBadge deadline={selectedWorkspaceJob.deadline} jam={selectedWorkspaceJob.deadline_jam} />
                  <JobMacetBadge job={selectedWorkspaceJob} ambangAntreanJam={ambangAntreanJam} ambangDikerjakanJam={ambangDikerjakanJam} />
                  {!isAdminMode && selectedWorkspaceJob.status_pekerjaan === 'dikerjakan' &&
                    selectedWorkspaceJob.bisa_dibagi_operator && (
                    <button
                      type="button"
                      onClick={() => setSelectedSplitJob(selectedWorkspaceJob)}
                      className="ml-auto inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-0.5 text-[10px] font-bold text-slate-600 hover:bg-slate-50 cursor-pointer"
                      title="Bagi sisa qty SPK ini ke operator lain satu divisi"
                    >
                      <Users size={11} /> Bagi ke Operator Lain
                    </button>
                  )}
                  {!isAdminMode &&
                    ['antrean', 'dikerjakan', 'kendala'].includes(selectedWorkspaceJob.status_pekerjaan) && (
                      <button
                        type="button"
                        onClick={() => setKembalikanJob(selectedWorkspaceJob)}
                        className={`inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-0.5 text-[10px] font-bold text-slate-600 hover:bg-slate-50 cursor-pointer ${selectedWorkspaceJob.status_pekerjaan === 'dikerjakan' ? '' : 'ml-auto'}`}
                        title="Kembalikan SPK ini ke tahap sebelumnya (perlu diterima divisi tujuan)"
                      >
                        <Undo2 size={11} /> Kembalikan ke Tahap Sebelumnya
                      </button>
                    )}
                </div>
                <div className="min-h-0 flex-1">
                  <WorkspaceSPK
                    job={selectedWorkspaceJob}
                    onClose={() => setSelectedWorkspaceJob(null)}
                    onStart={handleStart}
                    onComplete={handleComplete}
                    saving={savingAction}
                  />
                </div>
              </div>
            ) : (
              renderPanel()
            )}
          </div>
        </div>

        {/* ================= PANEL KANAN ================= */}
        {!rightCollapsed ? (
          <div className="relative flex flex-col gap-2 min-h-0 md:overflow-y-auto md:pl-0.5">
            <button
              onClick={() => setRightCollapsed(!rightCollapsed)}
              className="hidden md:flex absolute top-1 left-[-4px] z-10 w-4 h-4 rounded-full border border-slate-200 bg-white shadow-sm items-center justify-center font-extrabold text-slate-400 hover:text-indigo-600 hover:border-indigo-600 transition-all cursor-pointer"
            >
              <ChevronRight size={10} />
            </button>

            {/* Customer Details Context Widget -- di HP hanya saat ada tugas dipilih. */}
            <div className={`${selectedWorkspaceJob ? 'flex' : 'hidden md:flex'} bg-white border border-[#e2e8f0] rounded-lg p-3 flex-col gap-2 shadow-sm shrink-0`}>
              <div className="text-[8.5px] font-extrabold uppercase tracking-wide text-slate-400 border-b border-slate-100 pb-1.5">
                DATA KONSUMEN TERKAIT
              </div>
              {selectedWorkspaceJob ? (
                <div className="flex flex-col gap-1.5 text-[10.5px]">
                  <div>
                    <span className="text-[8.5px] text-slate-400 uppercase font-extrabold block">
                      Nama Pelanggan
                    </span>
                    <span className="font-bold text-slate-800">
                      {selectedWorkspaceJob.pelanggan_nama ||
                        selectedWorkspaceJob.customer_name ||
                        'Umum'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[8.5px] text-slate-400 uppercase font-extrabold block">
                      WhatsApp
                    </span>
                    <span className="font-bold text-indigo-600">
                      {selectedWorkspaceJob.pelanggan_wa || selectedWorkspaceJob.customer_wa || '-'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[8.5px] text-slate-400 uppercase font-extrabold block">
                      Order ID
                    </span>
                    <span className="font-bold text-slate-700">
                      #{selectedWorkspaceJob.order_id || '-'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[8.5px] text-slate-400 uppercase font-extrabold block">
                      Item Detail
                    </span>
                    <span className="text-slate-600 font-semibold leading-tight block">
                      {selectedWorkspaceJob.nama_produk || '-'} (
                      {selectedWorkspaceJob.ukuran || '-'})
                    </span>
                  </div>
                </div>
              ) : (
                <div className="text-slate-400 text-center py-3 italic text-[10px] leading-relaxed">
                  Pilih tugas di Layar Tengah untuk menampilkan info detail konsumen.
                </div>
              )}
            </div>

            {/* Calendar Widget */}
            <div className="hidden md:flex bg-white border border-[#e2e8f0] rounded-lg p-3 flex-col gap-2 shadow-sm shrink-0">
              <div className="text-[8.5px] font-extrabold uppercase tracking-wide text-slate-400 border-b border-slate-100 pb-1.5">
                JADWAL KALENDER
              </div>
              <MiniCalendar />
            </div>

            {/* Alert Deadline Pekerjaan (ganti Monitor Stok Kritis, fitur 2026-09-07) */}
            <div className="bg-white border border-[#e2e8f0] rounded-lg p-3 flex flex-col gap-2 shadow-sm flex-1 min-h-[150px]">
              <div className="text-[8.5px] font-extrabold uppercase tracking-wide text-slate-400 border-b border-slate-100 pb-1.5 flex items-center justify-between">
                <span>ALERT DEADLINE PEKERJAAN</span>
                <span className="bg-red-100 text-red-700 px-1 rounded font-black text-[7.5px] uppercase">
                  Alert
                </span>
              </div>
              <div className="flex flex-col gap-1.5 overflow-y-auto max-h-[220px] pr-0.5">
                {deadlineAlertJobs.length > 0 ? (
                  deadlineAlertJobs.map(({ job, tier }) => (
                    <button
                      key={job.id}
                      onClick={() => setSelectedWorkspaceJob(job)}
                      className={`border-l-[3px] p-2 rounded flex flex-col gap-0.5 text-left cursor-pointer hover:brightness-95 transition-all ${tier.alertClassName}`}
                      style={{ backgroundColor: tier.alertBg }}
                    >
                      <div className="flex justify-between items-start text-[10px] font-bold text-slate-800 leading-tight gap-2">
                        <span className="break-words flex-1">{job.nama_produk || job.tahap_nama || `Job #${job.id}`}</span>
                        <span className={`w-1.5 h-1.5 rounded-full shrink-0 mt-1 ${tier.dotClassName}`} />
                      </div>
                      <span className="text-[9px] text-slate-500 font-semibold truncate">
                        {job.pelanggan_nama || 'Umum'} &middot; {job.tahap_nama}
                      </span>
                      <span className="text-[8px] font-extrabold uppercase tracking-wider" style={{ color: 'inherit' }}>
                        {tier.label}
                      </span>
                    </button>
                  ))
                ) : (
                  <div className="text-slate-400 text-center py-6 italic text-[10px] flex flex-col items-center gap-1">
                    <span className="text-emerald-500 font-black text-[14px]">✓</span>
                    <span>Tidak ada pekerjaan mendekati deadline.</span>
                  </div>
                )}
              </div>
            </div>

            {/* Alert Pekerjaan Macet (PRD-10 UAT, 2026-09-29) */}
            <div className="bg-white border border-[#e2e8f0] rounded-lg p-3 flex flex-col gap-2 shadow-sm flex-1 min-h-[150px]">
              <div className="text-[8.5px] font-extrabold uppercase tracking-wide text-slate-400 border-b border-slate-100 pb-1.5 flex items-center justify-between">
                <span>ALERT PEKERJAAN MACET</span>
                <span className="bg-fuchsia-100 text-fuchsia-700 px-1 rounded font-black text-[7.5px] uppercase">
                  Alert
                </span>
              </div>
              <div className="flex flex-col gap-1.5 overflow-y-auto max-h-[220px] pr-0.5">
                {macetAlertJobs.length > 0 ? (
                  macetAlertJobs.map(({ job, info }) => (
                    <button
                      key={job.id}
                      onClick={() => setSelectedWorkspaceJob(job)}
                      className={`border-l-[3px] p-2 rounded flex flex-col gap-0.5 text-left cursor-pointer hover:brightness-95 transition-all ${info.alertClassName}`}
                      style={{ backgroundColor: info.alertBg }}
                    >
                      <div className="flex justify-between items-start text-[10px] font-bold text-slate-800 leading-tight gap-2">
                        <span className="break-words flex-1">{job.nama_produk || job.tahap_nama || `Job #${job.id}`}</span>
                        <span className={`w-1.5 h-1.5 rounded-full shrink-0 mt-1 ${info.dotClassName}`} />
                      </div>
                      <span className="text-[9px] text-slate-500 font-semibold truncate">
                        {job.pelanggan_nama || 'Umum'} &middot; {job.tahap_nama}
                      </span>
                      <span className="text-[8px] font-extrabold uppercase tracking-wider" style={{ color: 'inherit' }}>
                        {info.label}
                      </span>
                    </button>
                  ))
                ) : (
                  <div className="text-slate-400 text-center py-6 italic text-[10px] flex flex-col items-center gap-1">
                    <span className="text-emerald-500 font-black text-[14px]">✓</span>
                    <span>Tidak ada pekerjaan yang macet.</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        ) : (
          // Collapsed Right Handle
          <div className="hidden md:block w-0 relative">
            <button
              onClick={() => setRightCollapsed(!rightCollapsed)}
              className="absolute top-1 left-[-11px] z-10 w-4 h-4 rounded-full border border-slate-200 bg-white shadow-sm flex items-center justify-center font-extrabold text-slate-400 hover:text-indigo-600 hover:border-indigo-600 transition-all cursor-pointer"
            >
              <ChevronLeft size={10} />
            </button>
          </div>
        )}
      </div>

      {/* Forward/Complete Dialog */}
      {kembalikanJob && (
        <KembalikanJobModal
          job={kembalikanJob}
          onClose={() => setKembalikanJob(null)}
          onSuccess={() => {
            setKembalikanJob(null);
            setSelectedWorkspaceJob(null);
            fetchMyActiveJobs({}, true);
          }}
        />
      )}

      {selectedForwardJob && (
        <ForwardJobModal
          job={selectedForwardJob}
          orderMap={{ [selectedForwardJob.order_item]: selectedForwardJob.order_item_detail || {} }}
          tahapList={tahapList}
          staffList={staffList}
          saving={savingAction}
          onSubmit={handleForwardSubmit}
          onClose={() => setSelectedForwardJob(null)}
        />
      )}

      {selectedSplitJob && (
        <SplitOperatorModal
          job={selectedSplitJob}
          saving={savingAction}
          onSubmit={handleSplitSubmit}
          onClose={() => setSelectedSplitJob(null)}
        />
      )}
    </div>
  );
}

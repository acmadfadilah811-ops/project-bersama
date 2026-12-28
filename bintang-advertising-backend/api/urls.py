from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .views.pengembalian_job import KembalikanJobView, PengembalianJobListView, KeputusanPengembalianView
from .views.hr_hapus_bridge import HRBridgeHapusAkunView
from .views.hr_sandi_bridge import HRBridgeSandiView
from .views.hr_uang_makan_bridge import HRBridgeUangMakanView
from .views.hr_kirim_wa_bridge import HRBridgeKirimWAView
from .views.hr_aset_bridge import HRBridgeAsetView
from .views.hr_foto_bridge import HRBridgeFotoView
from .views.resi_digital import AspekSurveiViewSet, ResiPublikView, ResiSurveiView, SurveiKepuasanView
from .views.starfoto import (
    AntreanSesiView, JadwalSesiView, PaketFotoViewSet, PengaturanStarfotoView, PesananFotoViewSet, SesiAksiView,
    SesiJadwalView, SesiSayaView, SesiTerlewatView, UsulanTambahanDetailView,
)
from .views.web_push import KunciPublikPushView, LanggananPushView
from .views.serah_terima import AlihkanJobView, SerahkanJobView, SerahTerimaViewSet, TetapPegangJobView
from .views.dinas_luar import DinasLuarAktifView, DinasLuarListView, DinasLuarMulaiView, DinasLuarSelesaiView
from .views.starfoto_approval import (
    ApprovalFotoBerkasView, ApprovalPublikView, ApprovalStaffView, ApprovalTertundaView, EditFotoAntreanView,
    KirimApprovalView, KirimUlangLinkView, PratinjauHapusView, PratinjauUnggahView,
)
from .views.hr_kredensial_bridge import HRBridgeKredensialView
from .views.hr_organisasi_bridge import HROrganisasiView
from .views.insentif import JenisInsentifViewSet, InsentifProdukViewSet, JobInsentifView, InsentifPekerjaanDetailView
from .views import DashboardView, DashboardPenjualanView, LeaderboardStaffView, CreateUserView, AssignOrderView, ForwardJobView, InventoryRestockView, JobMaterialDeductView, EvolutionWebhookView, BusinessSettingsView, StaffPerformanceReportView, HealthCheckView, KomplainViewSet, ContactStatsView, ProductionCustomerLiteView
from .export_views import ExportOrdersView, ExportInventoryView, ExportJobsView, ExportContactsView, ExportAbsensiView, ExportStaffPerformanceView, ExportStockMovementView, ExportCustomersView, ExportProductsView, ExportCustomerNotesView, ExportCashTransactionsView, ExportSalesItemsByBrandView, ExportSalesDetailsView
from . import product_views
from . import production_views
from . import marketing_views
from .marketing_views import PromoPreviewView
from . import customer_views
from .views.external_bot import ExternalBotToolView, ExternalBotBuatOrderView
from .views.hr_bridge import HRBridgeCreateAccountView, HRBridgeSetStatusView, AbsensiStatusView, KinerjaStaffView, NotifikasiKeuanganBridgeView
from .views.chatbotx_bridge import ChatbotXToolCallView, ChatbotXToolSchemasView
from .views.notifikasi_stok import NotifikasiStokBacaView, NotifikasiStokListView
from .views.crm_bridge import CrmOrderStatusView, CrmOrderView, CrmPelangganDormanView, CrmProdukView, CrmLaporanPenjualanView, CrmRekapSalesView, CrmRiwayatPelangganView
from . import finance_views
from .report_views import ReportDataView, ReportExportView
from .views.purchase_workflow import PurchaseWorkflowView
from .views.material_requisition import MaterialRequisitionViewSet
from .views.purchase_reports import PurchaseReportView
from .views.laporan_produksi import LaporanTargetProduksiViewSet, RingkasanProduksiSpvView, RingkasanPimpinanView, ExportLaporanProduksiView
from .views.laporan_keuangan import LaporanTargetKeuanganViewSet, RingkasanKeuanganFinanceView, ExportLaporanKeuanganView
from .views.qz import QZCertificateView, QZSignView
from .views.tanggungan_reorder import (
    NotaHumanErrorTandaiDipotongView, NotaHumanErrorView, TanggunganReorderBridgeView,
    TanggunganReorderTandaiBridgeView,
)
from .views.wa_pricelist import (
    WaPricelistListView, WaPricelistDetailView, WaPricelistTemplateView, WaPricelistImportView,
)
from .views.wa_bot_config import (
    WaBotPromptView, WaBotToolsListView, WaBotToolDetailView,
    WaBotAiCredentialsView, WaBotAiTestConnectionView,
)
from .views.wa_bot_stats import WaBotStatsView
from .protected_media import serve_protected_media

router = DefaultRouter()

router.register(r'divisi', views.DivisiViewSet)
router.register(r'jenis-insentif', JenisInsentifViewSet)
router.register(r'insentif-produk', InsentifProdukViewSet, basename='insentif-produk')
router.register(r'unit-bisnis', views.UnitBisnisViewSet)
router.register(r'tahap-proses', views.TahapProsesViewSet)
router.register(r'users', views.CustomUserViewSet)
router.register(r'contacts', views.ContactViewSet)
router.register(r'orders',      views.OrderViewSet,    basename='order')
router.register(r'order-items', views.OrderItemViewSet)
router.register(r'order-void-requests', views.OrderVoidRequestViewSet, basename='order-void-request')
router.register(r'order-return-requests', views.OrderReturnRequestViewSet, basename='order-return-request')
router.register(r'pengembalian', views.PengembalianOrderViewSet, basename='pengembalian')
router.register(r'jobs',        views.JobBoardViewSet, basename='job')
router.register(r'serah-terima', SerahTerimaViewSet, basename='serah-terima')

router.register(r'inventory', views.InventoryItemViewSet, basename='inventory')
router.register(r'product-prices', views.ProductPriceViewSet)
router.register(r'app-config', views.SystemConfigViewSet)
router.register(r'faq', views.FAQViewSet)
router.register(r'komplain', views.KomplainViewSet, basename='komplain')
router.register(r'customer-activities', views.CustomerActivityViewSet, basename='customer-activity')
router.register(r'bom', views.BillOfMaterialsViewSet, basename='bom')
router.register(r'bom-items', views.BoMItemViewSet, basename='bom-item')
router.register(r'shift-timing', views.ShiftTimingViewSet, basename='shift-timing')
router.register(r'pos-antrian-device', views.POSAntrianDeviceViewSet, basename='pos-antrian-device')
router.register(r'saldo-kas-harian', views.SaldoKasHarianViewSet, basename='saldo-kas-harian')
router.register(r'ringkasan-shift', views.RingkasanShiftViewSet, basename='ringkasan-shift')
router.register(r'pos-payment-methods', views.POSPaymentMethodViewSet, basename='pos-payment-method')
router.register(r'mesin', views.MesinViewSet, basename='mesin')
router.register(r'material-requisitions', MaterialRequisitionViewSet, basename='material-requisition')
router.register(r'laporan-produksi/target', LaporanTargetProduksiViewSet, basename='laporan-target-produksi')
router.register(r'laporan-keuangan/target', LaporanTargetKeuanganViewSet, basename='laporan-target-keuangan')
router.register(r'penggunaan-mesin', views.PenggunaanMesinViewSet, basename='penggunaan-mesin')
router.register(r'maintenance-mesin', views.MaintenanceMesinViewSet, basename='maintenance-mesin')

# Product & Inventory Phase 1
router.register(r'product-categories', product_views.ProductCategoryViewSet, basename='product-category')
router.register(r'brands', product_views.BrandViewSet, basename='brand')
router.register(r'special-types', product_views.SpecialTypeViewSet, basename='special-type')
router.register(r'collections', product_views.CollectionViewSet, basename='collection')
router.register(r'products', product_views.ProductViewSet, basename='product')
router.register(r'product-images', product_views.ProductImageViewSet, basename='product-image')
router.register(r'product-variants', product_views.ProductVariantViewSet, basename='product-variant')
router.register(r'product-packages', product_views.ProductPackageViewSet, basename='product-package')
router.register(r'addons', product_views.AddonViewSet, basename='addon')
router.register(r'specifications', product_views.SpecificationViewSet, basename='specification')
router.register(r'product-spec-values', product_views.ProductSpecValueViewSet, basename='product-spec-value')
router.register(r'product-stock-movements', product_views.ProductStockMovementViewSet, basename='product-stock-movement')
router.register(r'purchases', product_views.PurchaseViewSet, basename='purchase')
router.register(r'cash-transaction-types', finance_views.CashTransactionTypeViewSet, basename='cash-transaction-type')
router.register(r'cash-transactions', finance_views.CashTransactionViewSet, basename='cash-transaction')
router.register(r'stock-in-documents', product_views.StockInDocumentViewSet, basename='stock-in-document')
router.register(r'stock-out-documents', product_views.StockOutDocumentViewSet, basename='stock-out-document')
router.register(r'stock-production-documents', product_views.StockProductionDocumentViewSet, basename='stock-production-document')
router.register(r'production-costs', production_views.ProductionCostViewSet, basename='production-cost')
router.register(r'stock-production-costs', production_views.StockProductionDocumentCostViewSet, basename='stock-production-cost')
router.register(r'stock-opname-documents', product_views.StockOpnameDocumentViewSet, basename='stock-opname-document')

# Marketing (Voucher & Diskon & Loyalty Point)
router.register(r'sales-discounts', marketing_views.SalesDiscountViewSet, basename='sales-discount')
router.register(r'discount-coupons', marketing_views.DiscountCouponViewSet, basename='discount-coupon')
router.register(r'pos-promotions', marketing_views.POSPromotionViewSet, basename='pos-promotion')
router.register(r'loyalty-point-settings', marketing_views.LoyaltyPointSettingViewSet, basename='loyalty-point-setting')
router.register(r'loyalty-point-redemptions', marketing_views.LoyaltyPointRedemptionViewSet, basename='loyalty-point-redemption')


# Pelanggan & Supplier
router.register(r'customer-groups', customer_views.CustomerGroupViewSet, basename='customer-group')
router.register(r'customers', customer_views.CustomerViewSet, basename='customer')
router.register(r'customer-notes', customer_views.CustomerNoteViewSet, basename='customer-note')
router.register(r'customer-note-entries', customer_views.CustomerNoteEntryViewSet, basename='customer-note-entry')
router.register(r'customer-note-documents', customer_views.CustomerNoteDocumentViewSet, basename='customer-note-document')
router.register(r'customer-note-tags', customer_views.CustomerNoteTagViewSet, basename='customer-note-tag')
router.register(r'customer-reviews', customer_views.CustomerReviewViewSet, basename='customer-review')
router.register(r'suppliers', customer_views.SupplierViewSet, basename='supplier')

# POS Cashier Terminal
from . import ai_business_analyst_views
from . import executive_dashboard_views
from .views.insights import CombinedInsightsView
from .views.kpi import KpiSayaView, MetrikKpiBridgeView
from .views import finance_dashboard as finance_dashboard_views
from . import pos_views
router.register(r'pos/sales', pos_views.POSSaleViewSet, basename='pos-sale')
router.register(r'pos-void-requests', views.POSVoidRequestViewSet, basename='pos-void-request')
router.register(r'aspek-survei', AspekSurveiViewSet, basename='aspek-survei')
router.register(r'starfoto/paket', PaketFotoViewSet, basename='starfoto-paket')
router.register(r'starfoto/pesanan', PesananFotoViewSet, basename='starfoto-pesanan')


urlpatterns = [
    # Proteksi media privat (kontrak HR, lampiran transaksi, dokumen catatan
    # pelanggan) - lihat api/protected_media.py.
    path('media-protected/<str:token>/', serve_protected_media, name='media-protected'),
    path('purchases/<int:pk>/workflow/<str:action>/', PurchaseWorkflowView.as_view(), name='purchase-workflow'),
    path('contacts/stats/', ContactStatsView.as_view(), name='contact-stats'),
    # BE-24: endpoint sempit papan produksi (nama + no. WA saja, tanpa finansial).
    path('contacts/production-lite/', ProductionCustomerLiteView.as_view(), name='contact-production-lite'),
    path('', include(router.urls)),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('dashboard/leaderboard/', LeaderboardStaffView.as_view(), name='dashboard-leaderboard'),
    path('dashboard/penjualan/', DashboardPenjualanView.as_view(), name='dashboard-penjualan'),
    # Dashboard eksekutif (manajemen) — terpisah dari dashboard operasional di atas.
    path('executive-dashboard/', executive_dashboard_views.ExecutiveDashboardView.as_view(), name='executive-dashboard'),
    path('executive-dashboard/export/', executive_dashboard_views.ExecutiveDashboardExportView.as_view(), name='executive-dashboard-export'),
    path('insights/combined/', CombinedInsightsView.as_view(), name='insights-combined'),
    path('finance/dashboard-admin-finance/', finance_dashboard_views.AdminFinanceDashboardView.as_view(), name='finance-dashboard-admin'),
    path('finance/dashboard-spv-finance/', finance_dashboard_views.SpvFinanceDashboardView.as_view(), name='finance-dashboard-spv'),
    # AI Business Analyst — dashboard analisis lintas modul, dibatasi owner/manager (sama dengan di atas).
    path('ai-business-analyst/', ai_business_analyst_views.AiBusinessAnalystView.as_view(), name='ai-business-analyst'),
    path('ai-business-analyst/chat/', ai_business_analyst_views.AiBusinessAnalystChatView.as_view(), name='ai-business-analyst-chat'),
    path('auth/create-user/', CreateUserView.as_view(), name='create_user'),
    path('orders/<str:order_id>/invoice-whatsapp/', views.OrderInvoiceWhatsAppView.as_view(), name='order-invoice-whatsapp'),
    path('orders/<str:order_id>/kirim-id-whatsapp/', views.OrderIdLacakWhatsAppView.as_view(), name='order-id-lacak-whatsapp'),
    path('orders/<str:order_id>/assign/', AssignOrderView.as_view(), name='assign_order'),
    path('jobs/<int:job_id>/forward/', ForwardJobView.as_view(), name='forward_job'),
    # Serah terima SPK antar shift (2026-12-20, F1 approved).
    path('jobs/<int:job_id>/serahkan/', SerahkanJobView.as_view(), name='serahkan_job'),
    path('jobs/<int:job_id>/alihkan/', AlihkanJobView.as_view(), name='alihkan_job'),
    path('jobs/<int:job_id>/tetap-pegang/', TetapPegangJobView.as_view(), name='tetap_pegang_job'),
    # Pengembalian pekerjaan ke tahap sebelumnya (PRD-05 UAT, 2026-09-29).
    path('jobs/<int:job_id>/kembalikan/', KembalikanJobView.as_view(), name='kembalikan_job'),
    path('jobs/<int:job_id>/insentif/', JobInsentifView.as_view(), name='job_insentif'),
    path('insentif-pekerjaan/<int:pk>/', InsentifPekerjaanDetailView.as_view(), name='insentif_pekerjaan_detail'),
    path('pengembalian-job/', PengembalianJobListView.as_view(), name='pengembalian_job_list'),
    path('pengembalian-job/<int:pk>/terima/', KeputusanPengembalianView.as_view(aksi='terima'), name='pengembalian_job_terima'),
    path('pengembalian-job/<int:pk>/tolak/', KeputusanPengembalianView.as_view(aksi='tolak'), name='pengembalian_job_tolak'),
    path('jobs/<int:job_id>/use-materials/', JobMaterialDeductView.as_view(), name='job-use-materials'),
    
    # Export Endpoints
    path('export/orders/', ExportOrdersView.as_view(), name='export-orders'),
    path('export/inventory/', ExportInventoryView.as_view(), name='export-inventory'),
    path('export/jobs/', ExportJobsView.as_view(), name='export-jobs'),
    path('export/contacts/', ExportContactsView.as_view(), name='export-contacts'),
    path('export/customers/', ExportCustomersView.as_view(), name='export-customers'),
    path('export/absensi/', ExportAbsensiView.as_view(), name='export-absensi'),
    path('export/staff-performance/', ExportStaffPerformanceView.as_view(), name='export-staff-performance'),
    path('export/stock-movement/', ExportStockMovementView.as_view(), name='export-stock-movement'),
    path('export/products/', ExportProductsView.as_view(), name='export-products'),
    path('export/customer-notes/', ExportCustomerNotesView.as_view(), name='export-customer-notes'),
    path('export/cash-transactions/', ExportCashTransactionsView.as_view(), name='export-cash-transactions'),
    path('export/sales-items-by-brand/', ExportSalesItemsByBrandView.as_view(), name='export-sales-items-by-brand'),
    path('export/sales-details/', ExportSalesDetailsView.as_view(), name='export-sales-details'),
    path('export/laporan-produksi/', ExportLaporanProduksiView.as_view(), name='export-laporan-produksi'),
    path('export/laporan-keuangan/', ExportLaporanKeuanganView.as_view(), name='export-laporan-keuangan'),
    path('stock-fifo/sync/', product_views.StockFifoSyncView.as_view(), name='stock-fifo-sync'),
    path('stock-fifo/status/', product_views.StockFifoStatusView.as_view(), name='stock-fifo-status'),

    # Reports Endpoints
    path('reports/staff-performance/', StaffPerformanceReportView.as_view(), name='staff-performance-report'),
    path('laporan-produksi/ringkasan/', RingkasanProduksiSpvView.as_view(), name='laporan-produksi-ringkasan'),
    path('laporan-produksi/ringkasan-pimpinan/', RingkasanPimpinanView.as_view(), name='laporan-produksi-ringkasan-pimpinan'),
    path('laporan-keuangan/ringkasan/', RingkasanKeuanganFinanceView.as_view(), name='laporan-keuangan-ringkasan'),
    path('reports/purchases/<str:report_id>/', PurchaseReportView.as_view(), name='purchase-report-data'),
    # Laporan generik — HARUS setelah route reports/ yang spesifik di atas,
    # karena <str:report_id> akan menangkap segmen apa pun.
    path('reports/<str:report_id>/export/', ReportExportView.as_view(), name='report-export'),
    path('reports/<str:report_id>/', ReportDataView.as_view(), name='report-data'),

    # Laporan generik — HARUS setelah route reports/ yang spesifik di atas,
    # karena <str:report_id> akan menangkap segmen apa pun.
    path('reports/<str:report_id>/export/', ReportExportView.as_view(), name='report-export'),
    path('reports/<str:report_id>/', ReportDataView.as_view(), name='report-data'),

    # Explicit restock URL — standalone APIView, tidak pakai @action ViewSet
    path('inventory/<str:pk>/restock/', InventoryRestockView.as_view(), name='inventory-restock'),
    

    # Webhook Bot WA (Evolution API)
    path('webhook/evolution/', EvolutionWebhookView.as_view(), name='webhook-evolution'),

    # Webhook Bot WA (Local Baileys Gateway)
    path('wa/webhook/', views.WAWebhookView.as_view(), name='webhook-wa'),

    # API untuk agent/bot EKSTERNAL (n8n, Chatwoot Agent Bot, dsb) -- otak
    # percakapan boleh di luar Django, data produk/harga/order tetap lewat
    # sini (2026-09-10, lihat api/views/external_bot.py).
    path('external-bot/tool/', ExternalBotToolView.as_view(), name='external-bot-tool'),
    path('external-bot/buat-order/', ExternalBotBuatOrderView.as_view(), name='external-bot-buat-order'),

    # Jembatan HR (Horilla) -> Bintang: auto-provision akun karyawan saat HR
    # buat karyawan baru/approve rekrutmen (lihat api/views/hr_bridge.py).
    path('bridge/hr-employee/', HRBridgeCreateAccountView.as_view(), name='hr-bridge-create-account'),
    path('bridge/hr-organisasi/', HROrganisasiView.as_view(), name='hr-bridge-organisasi'),
    path('bridge/hr-employee-hapus/', HRBridgeHapusAkunView.as_view(), name='hr-bridge-hapus-akun'),
    path('bridge/hr-employee-kredensial/', HRBridgeKredensialView.as_view(), name='hr-bridge-kredensial'),
    path('bridge/hr-employee-sandi/', HRBridgeSandiView.as_view(), name='hr-bridge-sandi'),
    path('bridge/hr-uang-makan/', HRBridgeUangMakanView.as_view(), name='hr-bridge-uang-makan'),
    path('bridge/hr-kirim-wa/', HRBridgeKirimWAView.as_view(), name='hr-bridge-kirim-wa'),
    path('bridge/hr-aset/', HRBridgeAsetView.as_view(), name='hr-bridge-aset'),
    path('bridge/hr-employee-foto/', HRBridgeFotoView.as_view(), name='hr-bridge-foto'),
    # Struk online + survei kepuasan (publik, token bertanda tangan) -- 2026-10-06.
    path('resi/<str:token>/', ResiPublikView.as_view(), name='resi-publik'),
    path('resi/<str:token>/survei/', ResiSurveiView.as_view(), name='resi-survei'),
    path('survei-kepuasan/', SurveiKepuasanView.as_view(), name='survei-kepuasan'),
    # Pesanan sesi foto StarFoto -- 2026-10-11.
    path('starfoto/pengaturan/', PengaturanStarfotoView.as_view(), name='starfoto-pengaturan'),
    path('starfoto/usulan/<int:pk>/', UsulanTambahanDetailView.as_view(), name='starfoto-usulan'),
    path('starfoto/sesi-saya/', SesiSayaView.as_view(), name='starfoto-sesi-saya'),
    path('starfoto/sesi-terlewat/', SesiTerlewatView.as_view(), name='starfoto-sesi-terlewat'),
    # Notifikasi Web Push per perangkat (2026-10-21).
    path('push/kunci-publik/', KunciPublikPushView.as_view(), name='push-kunci-publik'),
    path('push/langganan/', LanggananPushView.as_view(), name='push-langganan'),
    path('starfoto/sesi/<int:pk>/jadwal/', SesiJadwalView.as_view(), name='starfoto-sesi-jadwal'),
    path('starfoto/sesi/<int:pk>/<str:aksi>/', SesiAksiView.as_view(), name='starfoto-sesi-aksi'),
    path('starfoto/jadwal/', JadwalSesiView.as_view(), name='starfoto-jadwal'),
    # Dinas luar staff (2026-10-11).
    path('starfoto/dinas-luar/', DinasLuarListView.as_view(), name='dinas-luar'),
    path('starfoto/dinas-luar/aktif/', DinasLuarAktifView.as_view(), name='dinas-luar-aktif'),
    path('starfoto/dinas-luar/mulai/', DinasLuarMulaiView.as_view(), name='dinas-luar-mulai'),
    path('starfoto/dinas-luar/<int:pk>/selesai/', DinasLuarSelesaiView.as_view(), name='dinas-luar-selesai'),
    # Approval hasil edit oleh pelanggan (2026-10-11).
    path('starfoto/edit-foto/', EditFotoAntreanView.as_view(), name='starfoto-edit-foto'),
    path('starfoto/pesanan/<int:pk>/pratinjau/', PratinjauUnggahView.as_view(), name='starfoto-pratinjau-unggah'),
    path('starfoto/pratinjau/<int:pk>/', PratinjauHapusView.as_view(), name='starfoto-pratinjau-hapus'),
    path('starfoto/pesanan/<int:pk>/kirim-approval/', KirimApprovalView.as_view(), name='starfoto-kirim-approval'),
    path('starfoto/pesanan/<int:pk>/approval/', ApprovalStaffView.as_view(), name='starfoto-approval-staff'),
    path('starfoto/pesanan/<int:pk>/kirim-ulang-link/', KirimUlangLinkView.as_view(), name='starfoto-kirim-ulang'),
    path('starfoto/approval-tertunda/', ApprovalTertundaView.as_view(), name='starfoto-approval-tertunda'),
    path('approval-foto/<str:token>/', ApprovalPublikView.as_view(), name='approval-foto-publik'),
    path('approval-foto/<str:token>/foto/<int:pk>/', ApprovalFotoBerkasView.as_view(), name='approval-foto-berkas'),
    path('starfoto/antrean-sesi/', AntreanSesiView.as_view(), name='starfoto-antrean-sesi'),
    path('starfoto/antrean-sesi/<int:pesanan_id>/klaim/', AntreanSesiView.as_view(), name='starfoto-klaim-sesi'),
    path('bridge/hr-employee-status/', HRBridgeSetStatusView.as_view(), name='hr-bridge-set-status'),
    path('bridge/absensi-status/', AbsensiStatusView.as_view(), name='hr-bridge-absensi-status'),
    path('bridge/kinerja-staff/', KinerjaStaffView.as_view(), name='hr-bridge-kinerja-staff'),
    path('bridge/metrik-kpi/', MetrikKpiBridgeView.as_view(), name='hr-bridge-metrik-kpi'),
    path('kpi-saya/', KpiSayaView.as_view(), name='kpi-saya'),
    path('bridge/tanggungan-reorder/', TanggunganReorderBridgeView.as_view(), name='hr-bridge-tanggungan-reorder'),
    path('bridge/tanggungan-reorder/tandai/', TanggunganReorderTandaiBridgeView.as_view(), name='hr-bridge-tanggungan-reorder-tandai'),
    path('bridge/notifikasi-keuangan/', NotifikasiKeuanganBridgeView.as_view(), name='hr-bridge-notifikasi-keuangan'),
    # Jembatan ChatbotX -> Bintang: bungkus 9 tool AI WA bot yang sudah ada
    # (lihat api/views/chatbotx_bridge.py + services/wa_ai_tools.py).
    # Jembatan CRM -> Bintang: order dari Sales (lihat api/views/crm_bridge.py).
    path('bridge/crm/produk/', CrmProdukView.as_view(), name='crm-bridge-produk'),
    path('bridge/crm/order/', CrmOrderView.as_view(), name='crm-bridge-order'),
    path('notifikasi-stok/', NotifikasiStokListView.as_view(), name='notifikasi-stok'),
    path('notifikasi-stok/baca/', NotifikasiStokBacaView.as_view(), name='notifikasi-stok-baca'),
    path('bridge/crm/order-status/', CrmOrderStatusView.as_view(), name='crm-bridge-order-status'),
    path('bridge/crm/rekap-sales/', CrmRekapSalesView.as_view(), name='crm-bridge-rekap-sales'),
    path('bridge/crm/riwayat-pelanggan/', CrmRiwayatPelangganView.as_view(), name='crm-bridge-riwayat-pelanggan'),
    path('bridge/crm/laporan-penjualan/', CrmLaporanPenjualanView.as_view(), name='crm-bridge-laporan-penjualan'),
    path('bridge/crm/pelanggan-dorman/', CrmPelangganDormanView.as_view(), name='crm-bridge-pelanggan-dorman'),
    path('bridge/chatbotx-tool/', ChatbotXToolCallView.as_view(), name='chatbotx-bridge-tool-call'),
    path('bridge/chatbotx-tool-schemas/', ChatbotXToolSchemasView.as_view(), name='chatbotx-bridge-tool-schemas'),

    # Business Settings (mirip OrgSettings di Django CRM)
    path('business-settings/', BusinessSettingsView.as_view(), name='business-settings'),
    path('nota-human-error/', NotaHumanErrorView.as_view(), name='nota-human-error'),
    path('nota-human-error/<int:pk>/tandai-dipotong/', NotaHumanErrorTandaiDipotongView.as_view(), name='nota-human-error-tandai'),
    path('wa-pricelist/', WaPricelistListView.as_view(), name='wa-pricelist-list'),
    path('wa-pricelist/<str:slug>/', WaPricelistDetailView.as_view(), name='wa-pricelist-detail'),
    path('wa-pricelist/<str:slug>/template/', WaPricelistTemplateView.as_view(), name='wa-pricelist-template'),
    path('wa-pricelist/<str:slug>/import/', WaPricelistImportView.as_view(), name='wa-pricelist-import'),
    path('wa-bot-config/prompt/', WaBotPromptView.as_view(), name='wa-bot-config-prompt'),
    path('wa-bot-config/tools/', WaBotToolsListView.as_view(), name='wa-bot-config-tools'),
    path('wa-bot-config/tools/<str:nama>/', WaBotToolDetailView.as_view(), name='wa-bot-config-tool-detail'),
    path('wa-bot-config/stats/', WaBotStatsView.as_view(), name='wa-bot-config-stats'),
    path('wa-bot-config/ai-credentials/', WaBotAiCredentialsView.as_view(), name='wa-bot-config-ai-credentials'),
    path('wa-bot-config/ai-credentials/test/', WaBotAiTestConnectionView.as_view(), name='wa-bot-config-ai-test'),
    path('integrations/qz/certificate/', QZCertificateView.as_view(), name='qz-certificate'),
    path('integrations/qz/sign/', QZSignView.as_view(), name='qz-sign'),
    # WhatsApp Chat Integration
    path('whatsapp/status/', views.WhatsAppStatusView.as_view(), name='whatsapp-status'),
    path('whatsapp/chats/', views.WhatsAppChatsView.as_view(), name='whatsapp-chats'),
    path('whatsapp/messages/', views.WhatsAppMessagesView.as_view(), name='whatsapp-messages'),
    path('whatsapp/send/', views.WhatsAppSendMessageView.as_view(), name='whatsapp-send'),
    path('whatsapp/send-media/', views.WhatsAppSendMediaView.as_view(), name='whatsapp-send-media'),

    # Client Error Logging
    path('log-client-error/', views.ClientLogView.as_view(), name='log-client-error'),

    # Public upload design susulan
    path('public/get-order-details/', views.PublicOrderDetailsView.as_view(), name='public-get-order-details'),
    path('public/submit-design/', views.PublicSubmitDesignView.as_view(), name='public-submit-design'),

    # Health check
    path('health/', HealthCheckView.as_view(), name='health-check'),

    # Promo Preview (pratinjau kupon + diskon penjualan tanpa menyimpan)
    path('promo/preview/', PromoPreviewView.as_view(), name='promo-preview'),
]

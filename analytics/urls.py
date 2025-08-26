from django.urls import path
from .views import (
    MPIByRegionView,
    MPIView,
    SystemLevelReportView,
    ClusterLevelReportView,
    SelfHelpGroupLevelReportView,
    DashboardMetricsView,
    LoanSavingReportView,
    MemberDataReportView,
    FacilitatorAnalyticsView,
    LocationLevelAnalyticsPDFView,
    LocationLevelReportView,
    RegionLevelReportView,
    ZoneLevelReportView,
    WoredaLevelReportView,
    GroupFinancialSupportTotalAPIView,
    FilteredSummaryReportView,
    FilteredMemberListAPIView,
    FilteredSHGListAPIView,
    DownloadFullDatabaseAPIView,
    PPIScoreChartView
)
from .graph_views import LocationAnalyticsGraphsPDFView, GroupLevelFinancialMetricsAPIView, DownloadReportAPIView

urlpatterns = [
    path('reports/system/', SystemLevelReportView.as_view(), name='system-level-report'),
    path('reports/cluster/<uuid:cluster_id>/', ClusterLevelReportView.as_view(), name='cluster-level-report'),
    path('reports/location/<str:location>/', LocationLevelReportView.as_view(), name='location-level-report'),
    path('reports/region/<str:region>/', RegionLevelReportView.as_view(), name='region-level-report'),
    path('reports/zone/<str:zone>/', ZoneLevelReportView.as_view(), name='woreda-level-report'),
    path('reports/woreda/<str:woreda>/', WoredaLevelReportView.as_view(), name='zone-level-report'),
    path('reports/facilitator/<uuid:facilitator_id>/', FacilitatorAnalyticsView.as_view(), name='facilitator-level-report'),
    path('reports/group/<uuid:group_id>/', SelfHelpGroupLevelReportView.as_view(), name='group-level-report'),
    path('reports/dashboard/', DashboardMetricsView.as_view(), name='dashboard-report'),
    path('reports/loan-saving/<str:entity_type>/<uuid:entity_id>/', LoanSavingReportView.as_view(), name='loan_saving_report'),
    path('reports/member-data/group/<uuid:group_id>/', MemberDataReportView.as_view(), name="group_member_report"),
    path('reports/member-data/cluster/<uuid:cluster_id>/', MemberDataReportView.as_view(), name="cluster_member_report"),
    path('reports/member-data/member/<uuid:member_id>/', MemberDataReportView.as_view(), name="member_specific_report"),
    path('reports/pdf/table/', LocationLevelAnalyticsPDFView.as_view(), name="pdf_table_report"),
    path('reports/pdf/graph/highlevel', LocationAnalyticsGraphsPDFView.as_view(), name="pdf_graph_heigh_level_report"),
    path('reports/pdf/graph/quality-control', GroupLevelFinancialMetricsAPIView.as_view(), name="pdf_graph_quality_control_report"),
    path('reports/dump-report-csv', DownloadReportAPIView.as_view(), name="dump_report_data"),
    path('reports/dump-all-data/', DownloadFullDatabaseAPIView.as_view(), name='download_full_database'),
    path('reports/ppi/', PPIScoreChartView.as_view(), name='generate_ppi_score_chart'),
    path('reports/mpi', MPIView.as_view(), name='mpi_calculatons'), 
    path('reports/mpi-by-region', MPIByRegionView.as_view(), name='mpi_calculatons'), 

    path('reports/group-financial-support/', GroupFinancialSupportTotalAPIView.as_view(), name='group-financial-support'),
    path('reports/filtered-summary/', FilteredSummaryReportView.as_view(), name='filtered-summary-report'),
    path('reports/filtered-members/', FilteredMemberListAPIView.as_view(), name='filtered-members'),
    path('reports/filtered-groups/', FilteredSHGListAPIView.as_view(), name='filtered-groups')
]

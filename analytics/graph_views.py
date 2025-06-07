import io
from datetime import datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from django.http import HttpResponse
from django.utils.dateparse import parse_datetime
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .utils.graph_analytics import get_location_level_graph_data, get_group_level_financial_metrics
import csv
import zipfile
from io import BytesIO, StringIO
from rest_framework.permissions import IsAuthenticated
from cluster_management.models import Member, SelfHelpGroup, Cluster
from data_collection.models import AnnualData, SixMonthData, AnnualChildrenStatus, AnnualSelfHelpGroupData
from django.db.models import Avg, Max, Min, Sum, Count, Q
from user_management.models import WEEMAEntities

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
import uuid
import datetime


class LocationAnalyticsGraphsPDFView(APIView):
    """
    API view to generate a PDF file containing three graphs based on location-level analytics:
      1. Stacked bar graph: x-axis is location; bottom stack = total groups, top stack = total members.
      2. Grouped bar chart: three bars per location representing total savings, total capital, and total loan circulated.
      3. Line chart: two lines for each location representing max loan taken and total loan from other sources.
    Accepts optional query parameters: start_date, end_date, cluster.
    """

    def get(self, request):
        # Parse optional query parameters
        start_date_str = request.query_params.get("start_date", None)
        end_date_str = request.query_params.get("end_date", None)
        cluster = request.query_params.get("cluster", None)
        region = request.query_params.get("region", None)
        zone = request.query_params.get("zone", None)
        woreda = request.query_params.get("woreda", None)
        json = request.query_params.get("json", None)
        facilitator = request.query_params.get("facilitator", None)
        group = request.query_params.get("group", None)

        start_date = parse_datetime(start_date_str) if start_date_str else None
        end_date = parse_datetime(end_date_str) if end_date_str else None

        # Get aggregated analytics per location
        analytics = get_location_level_graph_data(
            user=request.user,
            start_date=start_date,
            end_date=end_date,
            cluster=cluster,
            region=region,
            zone=zone,
            woreda=woreda,
            facilitator=facilitator,
            group=group
        )
        if "error" in analytics:
            return Response(analytics, status=status.HTTP_400_BAD_REQUEST)
        if json:
            return Response(analytics, status=status.HTTP_200_OK)

        # Sort locations for consistent ordering
        locations = sorted(analytics.keys())

        # Prepare arrays for plotting
        total_groups = [analytics[loc]["total_groups"] for loc in locations]
        total_members = [analytics[loc]["total_members"] for loc in locations]
        total_savings = [analytics[loc]["total_savings"] for loc in locations]
        total_capital = [analytics[loc]["total_capital"] for loc in locations]
        total_loan_circulated = [analytics[loc]["total_loan_circulated"] for loc in locations]
        max_loan_taken = [analytics[loc]["max_loan_taken"] for loc in locations]
        total_loan_other_sources = [analytics[loc]["total_loan_other_sources"] for loc in locations]

        # Create a BytesIO buffer to save the PDF
        buffer = io.BytesIO()

        # Create a PdfPages object to compile multiple pages into a single PDF
        with PdfPages(buffer) as pdf:

            # Graph 1: Stacked Bar Graph (Groups and Members)
            fig1, ax1 = plt.subplots(figsize=(8, 6))
            x = np.arange(len(locations))
            # Plot total groups (bottom of the bar)
            bar1 = ax1.bar(x, total_groups, label="Total Groups", color="skyblue")
            # Plot total members on top of groups (stacked)
            bar2 = ax1.bar(x, total_members, bottom=total_groups, label="Total Members", color="orange")
            ax1.set_title("Number of Groups & Members by Location")
            ax1.set_xticks(x)
            ax1.set_xticklabels(locations, rotation=45, ha="right")
            ax1.set_ylabel("Count")
            ax1.legend()
            fig1.tight_layout()
            pdf.savefig(fig1)
            plt.close(fig1)

            # -------------------
            # Graph 2: Grouped Bar Chart for Financial Metrics
            fig2, ax2 = plt.subplots(figsize=(8, 6))
            x = np.arange(len(locations))
            width = 0.25  # width of the bars
            ax2.bar(x - width, total_savings, width, label="Total Savings", color="green")
            ax2.bar(x, total_capital, width, label="Total Capital", color="blue")
            ax2.bar(x + width, total_loan_circulated, width, label="Total Loan Circulated", color="red")
            ax2.set_title("Financial Metrics by Location")
            ax2.set_xticks(x)
            ax2.set_xticklabels(locations, rotation=45, ha="right")
            ax2.set_ylabel("Amount")
            ax2.legend()
            fig2.tight_layout()
            pdf.savefig(fig2)
            plt.close(fig2)

            # -------------------
            # Graph 3: Line Chart for Loan Data
            fig3, ax3 = plt.subplots(figsize=(8, 6))
            x = np.arange(len(locations))
            ax3.plot(x, max_loan_taken, marker="o", linestyle="-", label="Max Loan Taken", color="purple")
            ax3.plot(x, total_loan_other_sources, marker="o", linestyle="-", label="Total Loan from Other Sources", color="brown")
            ax3.set_title("Loan Metrics by Location")
            ax3.set_xticks(x)
            ax3.set_xticklabels(locations, rotation=45, ha="right")
            ax3.set_ylabel("Loan Amount")
            ax3.legend()
            fig3.tight_layout()
            pdf.savefig(fig3)
            plt.close(fig3)

        # Get PDF data from buffer
        pdf_data = buffer.getvalue()
        buffer.close()

        # Return PDF as response
        return HttpResponse(pdf_data, content_type="application/pdf")
  

class GroupLevelFinancialMetricsAPIView(APIView):
    
    def get(self, request):
        # Get optional date range from query parameters
        start_date_str = request.query_params.get('start_date', None)
        end_date_str = request.query_params.get('end_date', None)
        start_date = parse_datetime(start_date_str) if start_date_str else None
        end_date = parse_datetime(end_date_str) if end_date_str else None
        group_age = request.query_params.get('group_age', None)
        region = request.query_params.get('region', None)
        zone = request.query_params.get('zone', None)
        woreda = request.query_params.get('woreda', None)
        facilitator = request.query_params.get('facilitator', None)
        group = request.query_params.get('group', None)

        # Get the cluster parameter (if provided) and convert to a Cluster instance
        cluster_id = request.query_params.get('cluster', None)
        cluster_obj = None
        if cluster_id:
            try:
                cluster_obj = Cluster.objects.get(id=cluster_id)
            except Cluster.DoesNotExist:
                return Response({"error": "Cluster not found"}, status=status.HTTP_404_NOT_FOUND)
        
        # Call the aggregation function with the provided filters
        analytics_result = get_group_level_financial_metrics(
            start_date=start_date,   
            end_date=end_date,
            cluster=cluster_obj ,
            group_age = group_age,
            user=request.user,
            region=region,
            zone=zone,
            woreda=woreda,
            facilitator=facilitator,   
            group=group    
        )
        
        return Response(analytics_result, status=status.HTTP_200_OK)


# class DownloadReportAPIView(APIView):
#     # permission_classes = [IsAuthenticated]

#     def get(self, request):
#         user = request.user
#         entity = WEEMAEntities.objects.filter(user_id=user.id).first()
#         entity_id = entity.id if entity else None
#         user_type = getattr(user, "user_type", None)

#         cluster = request.query_params.get('cluster')
#         shg = request.query_params.get('self_help_group')
#         region = request.query_params.get('region')
#         zone = request.query_params.get('zone')
#         woreda = request.query_params.get('woreda')
#         start_date = request.query_params.get('start_date')
#         end_date = request.query_params.get('end_date')
#         facilitator = request.query_params.get('facilitator')

#         # Build filters for SHG and Member
#         shg_filters = Q()
#         member_filters = Q()

#         # SHG filtering logic
#         if cluster:
#             shg_filters &= Q(cluster__id=cluster)
#             if shg:
#                 shg_filters &= Q(id=shg)
#         elif facilitator:
#             facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator).first()
#             facilitator_id = facilitator_entity.id if facilitator_entity else None
#             shg_filters &= Q(facilitator=facilitator_id)
#             if shg:
#                 shg_filters &= Q(id=shg)
#         elif region:
#             shg_filters &= Q(region__iexact=region)
#             if zone:
#                 shg_filters &= Q(Zone__iexact=zone)
#             if woreda:
#                 shg_filters &= Q(woreda__iexact=woreda)
#         if start_date and end_date:
#             shg_filters &= Q(created_at__range=[start_date, end_date])

#         # Get filtered SHGs
#         shgs = SelfHelpGroup.objects.filter(shg_filters)

#         # Member filtering logic (based on filtered SHGs)
#         member_filters &= Q(group__in=shgs)
#         if start_date and end_date:
#             member_filters &= Q(created_at__range=[start_date, end_date])
#         members = Member.objects.filter(member_filters)

#         # AnnualData, SixMonthData, AnnualChildrenStatus, AnnualSelfHelpGroupData filter by members or SHGs
#         annual_data = AnnualData.objects.filter(member__in=members)
#         six_month_data = SixMonthData.objects.filter(member__in=members)
#         children_status = AnnualChildrenStatus.objects.filter(member__in=members)
#         group_status = AnnualSelfHelpGroupData.objects.filter(group__in=shgs)

#         # --- Filtering logic for each model ---
#         def get_member_queryset():
#             queryset = Member.objects.select_related('group').all()
#             if user_type in ["super_admin", "head_office_admin"]:
#                 return queryset
#             if not entity_id:
#                 return Member.objects.none()
#             if user_type == "facilitator":
#                 return queryset.filter(group__facilitator=entity_id)
#             elif user_type == "cluster_manager":
#                 return queryset.filter(group__cluster__cluster_manager=entity_id)
#             elif user_type == "report_super_admin":
#                 return queryset.filter(group__cluster__office_level_admin=entity_id)
#             return Member.objects.none()

#         def get_shg_queryset():
#             queryset = SelfHelpGroup.objects.all()
#             if user_type in ["super_admin", "head_office_admin"]:
#                 return queryset
#             if not entity_id:
#                 return SelfHelpGroup.objects.none()
#             if user_type == "facilitator":
#                 return queryset.filter(facilitator=entity_id)
#             elif user_type == "cluster_manager":
#                 return queryset.filter(cluster__cluster_manager=entity_id)
#             elif user_type == "report_super_admin":
#                 return queryset.filter(cluster__office_level_admin=entity_id)
#             return SelfHelpGroup.objects.none()

#         # Create the HttpResponse object with CSV header.
#         response = HttpResponse(content_type='text/csv')
#         response['Content-Disposition'] = 'attachment; filename="report.csv"'
#         writer = csv.writer(response)

#         # --- 1. Household Data Table ---
#         writer.writerow(['Household Data'])
#         writer.writerow([
#             'Created Date', 'Location', 'Total Household Size', 'Average Meals Per Day',
#             'Total Child Mortality', 'Total Child Morbidity', '% School Age Children In School'
#         ])
#         for member in get_member_queryset():
#             created_date = member.created_at.date() if member.created_at else ''
#             location = member.group.location if member.group else ''
#             hh_size = member.hh_size or 0

#                         # Meals per day (average of children and adults if available)
#             annual = AnnualData.objects.filter(member=member).first()
#             avg_meals = ''
#             if annual:
#                 meals = []
#                 if hasattr(annual, 'meals_per_day_for_children'):
#                     meals.append(getattr(annual, 'meals_per_day_for_children', 0))
#                 if hasattr(annual, 'meals_per_day_for_adults'):
#                     meals.append(getattr(annual, 'meals_per_day_for_adults', 0))
#                 avg_meals = round(sum(meals) / len(meals), 2) if meals else ''


#             # Child mortality and morbidity
#             total_child_mortality = annual.mortality_children_under_5 if annual else ''
#             total_child_morbidity = getattr(annual, 'days_other_illness_children', '')

#             # % of school age children in school
#             children_status = AnnualChildrenStatus.objects.filter(member=member).first()
#             percent_in_school = ''
#             if children_status:
#                 total = 0
#                 in_school = 0
#                 for i in range(1, 6):
#                     status = getattr(children_status, f'child_{i}_school_status', None)
#                     if status:
#                         total += 1
#                         if status == 'enrolled':
#                             in_school += 1
#                 percent_in_school = round((in_school / total) * 100, 2) if total else ''

#             writer.writerow([
#                 created_date, location, hh_size, avg_meals,
#                 total_child_mortality, total_child_morbidity, percent_in_school
#             ])
#         writer.writerow([])  # Blank line between tables

#         # --- 2. Member Data Table ---
#         writer.writerow(['Member Data'])
#         writer.writerow([
#             'Created Date', 'Location', 'No of SHG Members', 'Max Loan Round Taken',
#             'Range of Individual IGA Capital', 'Amount of Loan from Other Sources',
#             'Loan Taken Per Category (Purpose)', "Range of Member's Regular Saving"
#         ])
#         for member in get_member_queryset():
#             created_date = member.created_at.date() if member.created_at else ''
#             location = member.group.location if member.group else ''
#             # No of SHG members in the same group
#             no_shg_members = member.group.members.count() if member.group else 0

#             # Max loan round taken
#             max_loan_round = AnnualData.objects.filter(member=member).aggregate(max_round=Max('loan_rounds_taken'))['max_round'] or 0

#             # Range of individual IGA capital (min, max from SixMonthData)
#             iga_capitals = SixMonthData.objects.filter(member=member).aggregate(
#                 min_cap=Min('iga_capital'), max_cap=Max('iga_capital')
#             )
#             iga_range = f"{iga_capitals['min_cap'] or 0} - {iga_capitals['max_cap'] or 0}"

#             # Amount of loan from other sources (sum)
#             loan_other_sources = SixMonthData.objects.filter(member=member).aggregate(
#                 total=Sum('loan_amount_from_other_sources')
#             )['total'] or 0

#             # Loan taken per category (purpose)
#             purposes = SixMonthData.objects.filter(member=member).values('purpose_of_loan').annotate(
#                 total=Sum('loan_amount_received_shg')
#             )
#             loan_per_category = "; ".join([f"{p['purpose_of_loan']}: {p['total']}" for p in purposes if p['total']])

#             # Range of member's regular saving (min, max from AnnualData)
#             savings = AnnualData.objects.filter(member=member).aggregate(
#                 min_saving=Min('total_savings'), max_saving=Max('total_savings')
#             )
#             saving_range = f"{savings['min_saving'] or 0} - {savings['max_saving'] or 0}"

#             writer.writerow([
#                 created_date, location, no_shg_members, max_loan_round,
#                 iga_range, loan_other_sources, loan_per_category, saving_range
#             ])
#         writer.writerow([])  # Blank line between tables

#         # --- 3. SHG Data Table ---
#         writer.writerow(['SHG Data'])
#         writer.writerow([
#             'Location', 'No of SHG', 'No of Members', 'Total HH Size',
#             'Total Saving', 'Total Capital', 'Total Loan Circulated',
#             'Average Group IGA Capital', 'Total Expenditure on Social Saving'
#         ])
#         for location in get_shg_queryset().exclude(location__isnull=True).exclude(location="").values_list('location', flat=True).distinct():
#             shgs = get_shg_queryset().filter(location=location)
#             no_shg = shgs.count()
#             members = Member.objects.filter(group__in=shgs)
#             no_members = members.count()
#             total_hh_size = members.aggregate(total=Sum('hh_size'))['total'] or 0
#             total_saving = AnnualData.objects.filter(member__in=members).aggregate(total=Sum('total_savings'))['total'] or 0
#             total_capital = SixMonthData.objects.filter(member__in=members).aggregate(total=Sum('iga_capital'))['total'] or 0
#             total_loan_circulated = SixMonthData.objects.filter(member__in=members).aggregate(total=Sum('loan_amount_received_shg'))['total'] or 0
#             avg_group_iga_capital = SixMonthData.objects.filter(member__in=members).aggregate(avg=Avg('iga_capital'))['avg'] or 0
#             total_expenditure_social = AnnualSelfHelpGroupData.objects.filter(group__in=shgs).aggregate(
#                 total=Sum('expenditure_social_savings')
#             )['total'] or 0

#             writer.writerow([
#                 location, no_shg, no_members, total_hh_size, total_saving,
#                 total_capital, total_loan_circulated, avg_group_iga_capital, total_expenditure_social
#             ])

#         return response

# ...existing code... 

# class DownloadReportAPIView(APIView):
#     # permission_classes = [IsAuthenticated]

#     def get(self, request):
#         user = request.user
#         entity = WEEMAEntities.objects.filter(user_id=user.id).first()
#         entity_id = entity.id if entity else None
#         user_type = getattr(user, "user_type", None)

#         cluster = request.query_params.get('cluster')
#         shg = request.query_params.get('self_help_group')
#         region = request.query_params.get('region')
#         zone = request.query_params.get('zone')
#         woreda = request.query_params.get('woreda')
#         start_date = request.query_params.get('start_date')
#         end_date = request.query_params.get('end_date')
#         facilitator = request.query_params.get('facilitator')

#         # Build filters for SHG and Member
#         shg_filters = Q()
#         member_filters = Q()

#         # SHG filtering logic
#         if cluster:
#             shg_filters &= Q(cluster__id=cluster)
#             if shg:
#                 shg_filters &= Q(id=shg)
#         elif facilitator:
#             # facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator).first()
#             # facilitator_id = facilitator_entity.id if facilitator_entity else None
#             shg_filters &= Q(facilitator=facilitator)
#             if shg:
#                 shg_filters &= Q(id=shg)
#         elif region:
#             shg_filters &= Q(region__iexact=region)
#             if zone:
#                 shg_filters &= Q(Zone__iexact=zone)
#             if woreda:
#                 shg_filters &= Q(woreda__iexact=woreda)
#         if start_date and end_date:
#             shg_filters &= Q(created_at__range=[start_date, end_date])

#         # Get filtered SHGs
#         shgs = SelfHelpGroup.objects.filter(shg_filters)

#         # Member filtering logic (based on filtered SHGs)
#         member_filters &= Q(group__in=shgs)
#         if start_date and end_date:
#             member_filters &= Q(created_at__range=[start_date, end_date])
#         members = Member.objects.filter(member_filters)

#         # AnnualData, SixMonthData, AnnualChildrenStatus, AnnualSelfHelpGroupData filter by members or SHGs
#         annual_data = AnnualData.objects.filter(member__in=members)
#         six_month_data = SixMonthData.objects.filter(member__in=members)
#         children_status = AnnualChildrenStatus.objects.filter(member__in=members)
#         group_status = AnnualSelfHelpGroupData.objects.filter(group__in=shgs)

#         # --- Filtering logic for each model ---
#         def get_member_queryset():
#             queryset = members.select_related('group')
#             if user_type in ["super_admin", "head_office_admin"]:
#                 return queryset
#             if not entity_id:
#                 return Member.objects.none()
#             if user_type == "facilitator":
#                 return queryset.filter(group__facilitator=entity_id)
#             elif user_type == "cluster_manager":
#                 return queryset.filter(group__cluster__cluster_manager=entity_id)
#             elif user_type == "report_super_admin":
#                 return queryset.filter(group__cluster__office_level_admin=entity_id)
#             return Member.objects.none()

#         def get_shg_queryset():
#             queryset = shgs
#             if user_type in ["super_admin", "head_office_admin"]:
#                 return queryset
#             if not entity_id:
#                 return SelfHelpGroup.objects.none()
#             if user_type == "facilitator":
#                 return queryset.filter(facilitator=entity_id)
#             elif user_type == "cluster_manager":
#                 return queryset.filter(cluster__cluster_manager=entity_id)
#             elif user_type == "report_super_admin":
#                 return queryset.filter(cluster__office_level_admin=entity_id)
#             return SelfHelpGroup.objects.none()

#         # Create the HttpResponse object with CSV header.
#         response = HttpResponse(content_type='text/csv')
#         response['Content-Disposition'] = 'attachment; filename="report.csv"'
#         writer = csv.writer(response)

#         # --- 1. Household Data Table ---
#         writer.writerow(['Household Data'])
#         writer.writerow([
#             'Created Date', 'Location', 'Total Household Size', 'Average Meals Per Day',
#             'Total Child Mortality', 'Total Child Morbidity', '% School Age Children In School'
#         ])
#         for member in get_member_queryset():
#             created_date = member.created_at.date() if member.created_at else ''
#             location = member.group.location if member.group else ''
#             hh_size = member.hh_size or 0

#             # Meals per day (average of children and adults if available)
#             annual = AnnualData.objects.filter(member=member).first()
#             avg_meals = ''
#             if annual:
#                 meals = []
#                 if hasattr(annual, 'meals_per_day_for_children'):
#                     meals.append(getattr(annual, 'meals_per_day_for_children', 0))
#                 if hasattr(annual, 'meals_per_day_for_adults'):
#                     meals.append(getattr(annual, 'meals_per_day_for_adults', 0))
#                 avg_meals = round(sum(meals) / len(meals), 2) if meals else ''

#             # Child mortality and morbidity
#             total_child_mortality = annual.mortality_children_under_5 if annual else ''
#             total_child_morbidity = getattr(annual, 'days_other_illness_children', '')

#             # % of school age children in school
#             children_status = AnnualChildrenStatus.objects.filter(member=member).first()
#             percent_in_school = ''
#             if children_status:
#                 total = 0
#                 in_school = 0
#                 for i in range(1, 6):
#                     status = getattr(children_status, f'child_{i}_school_status', None)
#                     if status:
#                         total += 1
#                         if status == 'enrolled':
#                             in_school += 1
#                 percent_in_school = round((in_school / total) * 100, 2) if total else ''

#             writer.writerow([
#                 created_date, location, hh_size, avg_meals,
#                 total_child_mortality, total_child_morbidity, percent_in_school
#             ])
#         writer.writerow([])  # Blank line between tables

#         # --- 2. Member Data Table ---
#         writer.writerow(['Member Data'])
#         writer.writerow([
#             'Created Date', 'Location', 'No of SHG Members', 'Max Loan Round Taken',
#             'Range of Individual IGA Capital', 'Amount of Loan from Other Sources',
#             'Loan Taken Per Category (Purpose)', "Range of Member's Regular Saving"
#         ])
#         for member in get_member_queryset():
#             created_date = member.created_at.date() if member.created_at else ''
#             location = member.group.location if member.group else ''
#             # No of SHG members in the same group
#             no_shg_members = member.group.members.count() if member.group else 0

#             # Max loan round taken
#             max_loan_round = AnnualData.objects.filter(member=member).aggregate(max_round=Max('loan_rounds_taken'))['max_round'] or 0

#             # Range of individual IGA capital (min, max from SixMonthData)
#             iga_capitals = SixMonthData.objects.filter(member=member).aggregate(
#                 min_cap=Min('iga_capital'), max_cap=Max('iga_capital')
#             )
#             iga_range = f"{iga_capitals['min_cap'] or 0} - {iga_capitals['max_cap'] or 0}"

#             # Amount of loan from other sources (sum)
#             loan_other_sources = SixMonthData.objects.filter(member=member).aggregate(
#                 total=Sum('loan_amount_from_other_sources')
#             )['total'] or 0

#             # Loan taken per category (purpose)
#             purposes = SixMonthData.objects.filter(member=member).values('purpose_of_loan').annotate(
#                 total=Sum('loan_amount_received_shg')
#             )
#             loan_per_category = "; ".join([f"{p['purpose_of_loan']}: {p['total']}" for p in purposes if p['total']])

#             # Range of member's regular saving (min, max from AnnualData)
#             savings = AnnualData.objects.filter(member=member).aggregate(
#                 min_saving=Min('total_savings'), max_saving=Max('total_savings')
#             )
#             saving_range = f"{savings['min_saving'] or 0} - {savings['max_saving'] or 0}"

#             writer.writerow([
#                 created_date, location, no_shg_members, max_loan_round,
#                 iga_range, loan_other_sources, loan_per_category, saving_range
#             ])
#         writer.writerow([])  # Blank line between tables

#         # --- 3. SHG Data Table ---
#         writer.writerow(['SHG Data'])
#         writer.writerow([
#             'Location', 'No of SHG', 'No of Members', 'Total HH Size',
#             'Total Saving', 'Total Capital', 'Total Loan Circulated',
#             'Average Group IGA Capital', 'Total Expenditure on Social Saving'
#         ])
#         for location in get_shg_queryset().exclude(location__isnull=True).exclude(location="").values_list('location', flat=True).distinct():
#             shgs = get_shg_queryset().filter(location=location)
#             no_shg = shgs.count()
#             members = Member.objects.filter(group__in=shgs)
#             no_members = members.count()
#             total_hh_size = members.aggregate(total=Sum('hh_size'))['total'] or 0
#             total_saving = AnnualData.objects.filter(member__in=members).aggregate(total=Sum('total_savings'))['total'] or 0
#             total_capital = SixMonthData.objects.filter(member__in=members).aggregate(total=Sum('iga_capital'))['total'] or 0
#             total_loan_circulated = SixMonthData.objects.filter(member__in=members).aggregate(total=Sum('loan_amount_received_shg'))['total'] or 0
#             avg_group_iga_capital = SixMonthData.objects.filter(member__in=members).aggregate(avg=Avg('iga_capital'))['avg'] or 0
#             total_expenditure_social = AnnualSelfHelpGroupData.objects.filter(group__in=shgs).aggregate(
#                 total=Sum('expenditure_social_savings')
#             )['total'] or 0

#             writer.writerow([
#                 location, no_shg, no_members, total_hh_size, total_saving,
#                 total_capital, total_loan_circulated, avg_group_iga_capital, total_expenditure_social
#             ])

#         return response

# ...existing code...

class DownloadReportAPIView(APIView):
    def get(self, request):
        user = request.user
        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        entity_id = entity.id if entity else None
        user_type = getattr(user, "user_type", None)

        cluster = request.query_params.get('cluster')
        shg = request.query_params.get('self_help_group')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        facilitator = request.query_params.get('facilitator')

        shg_filters = Q()
        member_filters = Q()

        if cluster:
            shg_filters &= Q(cluster__id=cluster)
            if shg:
                shg_filters &= Q(id=shg)
        elif facilitator:
            shg_filters &= Q(facilitator=facilitator)
            if shg:
                shg_filters &= Q(id=shg)
        elif region:
            shg_filters &= Q(region__iexact=region)
            if zone:
                shg_filters &= Q(Zone__iexact=zone)
            if woreda:
                shg_filters &= Q(woreda__iexact=woreda)
        if start_date and end_date:
            shg_filters &= Q(created_at__range=[start_date, end_date])

        shgs = SelfHelpGroup.objects.filter(shg_filters)
        member_filters &= Q(group__in=shgs)
        if start_date and end_date:
            member_filters &= Q(created_at__range=[start_date, end_date])
        members = Member.objects.filter(member_filters).select_related('group')

        def get_member_queryset():
            queryset = members
            if user_type in ["super_admin", "head_office_admin"]:
                return queryset
            if not entity_id:
                return Member.objects.none()
            if user_type == "facilitator":
                return queryset.filter(group__facilitator=entity_id)
            elif user_type == "cluster_manager":
                return queryset.filter(group__cluster__cluster_manager=entity_id)
            elif user_type == "report_super_admin":
                return queryset.filter(group__cluster__office_level_admin=entity_id)
            return Member.objects.none()

        def get_shg_queryset():
            queryset = shgs
            if user_type in ["super_admin", "head_office_admin"]:
                return queryset
            if not entity_id:
                return SelfHelpGroup.objects.none()
            if user_type == "facilitator":
                return queryset.filter(facilitator=entity_id)
            elif user_type == "cluster_manager":
                return queryset.filter(cluster__cluster_manager=entity_id)
            elif user_type == "report_super_admin":
                return queryset.filter(cluster__office_level_admin=entity_id)
            return SelfHelpGroup.objects.none()

        wb = Workbook()
        wb.remove(wb.active)  # Remove default sheet

        # --- 1. SHG Data Sheet ---
        ws_shg = wb.create_sheet(title='SHG Data')
        ws_shg.append([
            'Location', 'No of SHG', 'No of Members', 'Total HH Size',
            'Total Saving', 'Total Capital', 'Total Loan Circulated',
            'Average Group IGA Capital', 'Total Expenditure on Social Saving'
        ])
        locations = list(get_shg_queryset().exclude(location__isnull=True).exclude(location="").values_list('location', flat=True).distinct())
        for location in locations:
            shgs_loc = get_shg_queryset().filter(location=location)
            shg_ids = list(shgs_loc.values_list('id', flat=True))
            members_loc = Member.objects.filter(group_id__in=shg_ids)
            member_ids_loc = list(members_loc.values_list('id', flat=True))

            no_shg = len(shg_ids)
            no_members = members_loc.count()
            total_hh_size = members_loc.aggregate(total=Sum('hh_size'))['total'] or 0
            total_saving = AnnualData.objects.filter(member_id__in=member_ids_loc).aggregate(total=Sum('total_savings'))['total'] or 0 # check
            # total_capital = SixMonthData.objects.filter(member_id__in=member_ids_loc).aggregate(total=Sum('shg_capital'))['total'] or 0
            total_capital = AnnualSelfHelpGroupData.objects.filter(group_id__in=shg_ids).aggregate(total=Sum('shg_capital'))['total'] or 0
            total_loan_circulated = SixMonthData.objects.filter(member_id__in=member_ids_loc).aggregate(total=Sum('loan_amount_received_shg'))['total'] or 0 #chec from
            avg_group_iga_capital = SixMonthData.objects.filter(member_id__in=member_ids_loc).aggregate(avg=Avg('iga_capital'))['avg'] or 0
            total_expenditure_social = AnnualSelfHelpGroupData.objects.filter(group_id__in=shg_ids).aggregate(total=Sum('expenditure_social_savings') )['total'] or 0

            ws_shg.append([
                location, no_shg, no_members, total_hh_size, total_saving,
                total_capital, total_loan_circulated, avg_group_iga_capital, total_expenditure_social
            ])

        # --- 2. Member Data Sheet ---
        ws_member = wb.create_sheet(title='Member Data')
        ws_member.append([
            'Created Date', 'Location', 'No of SHG Members', 'Max Loan Round Taken',
            'Range of Individual IGA Capital', 'Amount of Loan from Other Sources',
            'Loan Taken Per Category (Purpose)', "Range of Member's Regular Saving"
        ])
        member_ids = list(get_member_queryset().values_list('id', flat=True))
        six_month_data = SixMonthData.objects.filter(member_id__in=member_ids)
        six_month_map = {}
        for sm in six_month_data:
            six_month_map.setdefault(sm.member_id, []).append(sm)
        annual_data_agg = AnnualData.objects.filter(member_id__in=member_ids).values('member_id').annotate(
            min_saving=Min('total_savings'), max_saving=Max('total_savings'), max_round=Max('loan_rounds_taken')  
        )
        annual_agg_map = {a['member_id']: a for a in annual_data_agg}

        for member in get_member_queryset().iterator():
            created_date = member.created_at.date() if member.created_at else ''
            location = member.group.location if member.group else ''
            no_shg_members = member.group.members.count() if member.group else 0
            max_loan_round = annual_agg_map.get(member.id, {}).get('max_round', 0) or 0

            # Range of individual IGA capital
            sm_list = six_month_map.get(member.id, [])
            if sm_list:
                min_cap = min([sm.iga_capital or 0 for sm in sm_list])
                max_cap = max([sm.iga_capital or 0 for sm in sm_list])
            else:
                min_cap = max_cap = 0
            iga_range = f"{min_cap} - {max_cap}"

            # Amount of loan from other sources
            loan_other_sources = sum([sm.loan_amount_from_other_sources or 0 for sm in sm_list])

            # Loan taken per category (purpose)
            purpose_totals = {}
            for sm in sm_list:
                if sm.purpose_of_loan:
                    purpose_totals.setdefault(sm.purpose_of_loan, 0)
                    purpose_totals[sm.purpose_of_loan] += sm.loan_amount_received_shg or 0
            loan_per_category = "; ".join([f"{k}: {v}" for k, v in purpose_totals.items() if v])

            # Range of member's regular saving
            min_saving = annual_agg_map.get(member.id, {}).get('min_saving', 0) or 0
            max_saving = annual_agg_map.get(member.id, {}).get('max_saving', 0) or 0
            saving_range = f"{min_saving} - {max_saving}"

            ws_member.append([
                created_date, location, no_shg_members, max_loan_round,
                iga_range, loan_other_sources, loan_per_category, saving_range
            ])

        # --- 3. Household Data Sheet ---
        ws_household = wb.create_sheet(title='Household Data')
        ws_household.append([
            'Created Date', 'Location', 'Total Household Size',
            'Total Child Mortality',
            # 'Total Child Morbidity',
            '% School Age Children In School'
        ])
        annual_data_map = {a.member_id: a for a in AnnualData.objects.filter(member_id__in=member_ids)}
        children_status_map = {c.member_id: c for c in AnnualChildrenStatus.objects.filter(member_id__in=member_ids)}

        for member in get_member_queryset().iterator():
            created_date = member.created_at.date() if member.created_at else ''
            location = member.group.location if member.group else ''
            hh_size = member.hh_size or 0

            annual = annual_data_map.get(member.id)
            # avg_meals = ''
            # if annual:
            #     meals = []
            #     if hasattr(annual, 'meals_per_day_for_children'):
            #         meals.append(getattr(annual, 'meals_per_day_for_children', 0))
            #     if hasattr(annual, 'meals_per_day_for_adults'):
            #         meals.append(getattr(annual, 'meals_per_day_for_adults', 0))
            #     avg_meals = round(sum(meals) / len(meals), 2) if meals else ''

            total_child_mortality = annual.mortality_children_under_5 if annual else ''
            # total_child_morbidity = getattr(annual, 'days_other_illness_children', '') if annual else ''  # check

            children_status = children_status_map.get(member.id)
            percent_in_school = ''
            if children_status:
                total = 0
                in_school = 0
                for i in range(1, 6):
                    status = getattr(children_status, f'child_{i}_school_status', None)
                    if status:
                        total += 1
                        if status == 'enrolled':
                            in_school += 1
                percent_in_school = round((in_school / total) * 100, 2) if total else ''

            ws_household.append([
                created_date, location, hh_size, 
                total_child_mortality, 
                # total_child_morbidity,
                # avg_meals
                 percent_in_school
            ])

        # Set column widths for readability (optional)
        for ws in [ws_shg, ws_member, ws_household]:
            for i, _ in enumerate(ws[1], 1):
                ws.column_dimensions[get_column_letter(i)].width = 22

        # Save workbook to BytesIO
        from io import BytesIO
        output = BytesIO()
        wb.save(output)
        output.seek(0)

        response = HttpResponse(
            output,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="report.xlsx"'
        return response  
        
# ...existing code...      
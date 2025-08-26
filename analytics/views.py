from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count, Sum, Avg, Max, Min, F, Q
from data_collection.models import SixMonthData, AnnualData, AnnualChildrenStatus, AnnualSelfHelpGroupData
from user_management.models import WEEMAEntities, CustomUser
from cluster_management.models import SelfHelpGroup, Cluster, Member
from django.utils.dateparse import parse_datetime
from django.contrib.auth.models import AnonymousUser
from django.db.models.functions import TruncMonth
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
import csv
from django.http import HttpResponse
# ReportLab imports
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import zipfile
from io import BytesIO, StringIO

from io import BytesIO
from datetime import datetime

from collections import defaultdict
from collections import Counter

from .utils.analytics_util import get_location_level_group_report, get_location_level_loan_saving_report, get_location_level_hh_report  
import os
from django.conf import settings
from django.utils.dateparse import parse_date
from data_collection.models import AnnualData, SixMonthData, AnnualSelfHelpGroupData
from cluster_management.serializers import MemberSerializer, SelfHelpGroupSerializer

from django.db.models import Model
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill
import uuid
import datetime

class SystemLevelReportView(APIView):
    """
    System-level report aggregating data across all clusters, groups, and members with optional date range filtering.
    """

    def get(self, request):
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_shgs = SelfHelpGroup.objects.filter(**filters).count()
        total_members = Member.objects.filter(**filters).count()
        total_household_size = Member.objects.filter(**filters).aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(**filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(**filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(**filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(**filters).aggregate(avg=Avg('iga_capital'))['avg']

        return Response({
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_size': total_household_size,
            'total_savings': total_savings,
            'total_capital': total_capital,
            'total_loan_circulated': total_loan_circulated,
            'average_iga_capital': average_iga_capital,
        }, status=status.HTTP_200_OK)

class ClusterLevelReportView(APIView):
    """
    Cluster-level report, aggregated for a given cluster.
    """
    def get(self, request, cluster_id):
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Get the cluster
        try:
            cluster = Cluster.objects.get(id=cluster_id)
        except Cluster.DoesNotExist:
            return Response({"error": "Cluster not found"}, status=status.HTTP_404_NOT_FOUND)

        # Get all groups and members in the cluster
        groups = SelfHelpGroup.objects.filter(cluster=cluster)
        members = Member.objects.filter(group__in=groups)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_shgs = groups.count()
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(avg=Avg('iga_capital'))['avg']

        return Response({
            'cluster': cluster.cluster_name,
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_size': total_household_size,
            'total_savings': total_savings,
            'total_capital': total_capital,
            'total_loan_circulated': total_loan_circulated,
            'average_iga_capital': average_iga_capital,
        }, status=status.HTTP_200_OK)


class SelfHelpGroupLevelReportView(APIView):
    """
    Self-help group-level report, aggregated for a given self-help group.
    """
    def get(self, request, group_id):
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Get the self-help group
        try:
            group = SelfHelpGroup.objects.get(id=group_id)
        except SelfHelpGroup.DoesNotExist:
            return Response({"error": "SelfHelpGroup not found"}, status=status.HTTP_404_NOT_FOUND)

        # Get all members in the group
        members = Member.objects.filter(group=group)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(avg=Avg('iga_capital'))['avg']
        
        # Prepare data response
        json_report_data = {
            "group_name": group.group_name,
            "total_members": total_members,
            "total_household_size": total_household_size,
            "total_savings": total_savings,
            "total_capital": total_capital,
            "total_loan_circulated": total_loan_circulated,
            "average_iga_capital": average_iga_capital,
        }
        
        response_format = request.query_params.get('format', 'json')

        if response_format == 'csv':
            csv_data = [
                ['Group Name', 'Total Members', 'Total Household Size', 'Total Savings', 'Total Capital', 'Total Loan Circulated', 'Average IGA Capital'],
                [group.group_name, total_members, total_household_size, total_savings, total_capital, total_loan_circulated, average_iga_capital],
            ]

            # Create the CSV response
            csv_response = HttpResponse(content_type='text/csv')
            csv_response['Content-Disposition'] = f'attachment; filename="{group.group_name}_report.csv"'
            
            writer = csv.writer(csv_response)
            writer.writerows(csv_data)

            return csv_response
        
        return Response(json_report_data, status=status.HTTP_200_OK)
            
        
class DashboardMetricsView(APIView):
    """
    Dashboard metrics based on user role (Super Admin, Cluster Admin, Group Admin).
    """

    def get(self, request):
        # Determine user type
        user = request.user
        
        user_type = 'super_admin'
        if not isinstance(request.user, AnonymousUser):
            user_type = user.user_type
        
        # Extract cluster_id or group_id from request query parameters
        cluster_id = request.query_params.get('cluster_id', None)
        group_id = request.query_params.get('group_id', None)
        location = request.query_params.get('location', None)

        # Parse date range (optional for growth metrics)
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Super Admin: System-wide data
        if user_type == 'super_admin':
            data = {
                "total_clusters": Cluster.objects.count(),
                "total_groups": SelfHelpGroup.objects.count(),
                "total_members": Member.objects.count(),
                "total_savings": AnnualData.objects.aggregate(total_savings=Sum('total_savings'))['total_savings'],
                "member_growth": self.get_member_growth_graph(
                                                            start_date=start_date, 
                                                            end_date=end_date, 
                                                            cluster_id=cluster_id, 
                                                            group_id=group_id
                                                        ),
                "entities": self.get_entity_growth_graph(start_date=start_date, end_date=end_date,cluster_id=cluster_id )
            }
            return Response(data, status=status.HTTP_200_OK)

        # Cluster Admin: Data for the specified cluster
        elif user_type == 'cluster_manager':
            if not cluster_id:
                return Response({"error": "Cluster ID is required for cluster managers."}, status=status.HTTP_400_BAD_REQUEST)

            data = {
                "total_groups": SelfHelpGroup.objects.filter(cluster=cluster_id).count(),
                "total_members": Member.objects.filter(group__cluster=cluster_id).count(),
                "total_savings": AnnualData.objects.filter(member__group__cluster=cluster_id).aggregate(
                    total_savings=Sum('total_savings')
                )['total_savings'],
                "member_growth": self.get_member_growth_graph(
                                                            start_date=start_date, 
                                                            end_date=end_date, 
                                                            cluster_id=cluster_id, 
                                                            group_id=group_id
                                                        ),
            }
            return Response(data, status=status.HTTP_200_OK)

        # Group Admin: Data for the specified group
        elif user_type == 'shg_lead':
            if not group_id:
                return Response({"error": "Group ID is required for group admins."}, status=status.HTTP_400_BAD_REQUEST)

            data = {
                "total_members": Member.objects.filter(group_id=group_id).count(),
                "total_savings": AnnualData.objects.filter(member__group_id=group_id).aggregate(
                    total_savings=Sum('total_savings')
                )['total_savings'],
                "member_growth": self.get_member_growth_graph(
                                                            start_date=start_date, 
                                                            end_date=end_date, 
                                                            cluster_id=cluster_id, 
                                                            group_id=group_id
                                                        ),
            }
            return Response(data, status=status.HTTP_200_OK)

        return Response({"error": "Invalid user type"}, status=status.HTTP_400_BAD_REQUEST)
    
    def get_entity_growth_graph(self, start_date, end_date, cluster_id=None):
        """
        Generate data for entity growth graph over time (e.g., monthly), divided by user type.
        """
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        growth_data = (
            CustomUser.objects.filter(user_type__in=['facilitator', 'cluster_manager'], **filters)
            .annotate(month=TruncMonth('created_at'))
            .values('month', 'user_type')
            .annotate(total_users=Count('id'))
            .order_by('month', 'user_type')
        )

        # Convert to a list of dictionaries for graph consumption
        return [
            {
                "month": entry['month'].strftime('%Y-%m'),
                "user_type": entry['user_type'],
                "total_users": entry['total_users']
            }
            for entry in growth_data
        ]

    def get_member_growth(self, start_date, end_date, cluster_id=None, group_id=None):
        """
        Calculate member growth over time, optionally filtered by cluster or group.
        """
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]
        if cluster_id:
            filters['group__cluster'] = cluster_id
        if group_id:
            filters['group_id'] = group_id

        growth_data = Member.objects.filter(**filters).values('gender').annotate(
            count=Count('id')
        )
        return list(growth_data)

    def get_entity_counts(self, cluster_id=None):
        """
        Count entities (facilitators, cluster managers, SHG leads), optionally filtered by cluster.
        """
        # Fetch all relevant users
        users = CustomUser.objects.filter(user_type__in=['facilitator', 'cluster_manager', 'shg_lead'])

        # Calculate counts
        return {
            "facilitators": users.filter(user_type='facilitator').count(),
            "cluster_managers": users.filter(user_type='cluster_manager').count(),
            "shg_leads": users.filter(user_type='shg_lead').count(),
        }

    
    def get_member_growth_graph(self, start_date, end_date, cluster_id=None, group_id=None):
        """
        Generate data for member growth graph over time (e.g., monthly).
        """
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]
        if cluster_id:
            filters['group__cluster'] = cluster_id
        if group_id:
            filters['group'] = group_id

        # Group by month and count new members
        growth_data = (
            Member.objects.filter(**filters)
            .annotate(month=TruncMonth('created_at'))
            .values('month')
            .annotate(total_members=Count('id'))
            .order_by('month')
        )

        # Convert to a list of dictionaries for graph consumption
        return [
            {"month": entry['month'].strftime('%Y-%m'), "total_members": entry['total_members']}
            for entry in growth_data
        ]

class LoanSavingReportView(APIView):
    """
    Loan and Saving Report, aggregated for a given cluster or self-help group.
    """

    def get(self, request, entity_type, entity_id):
        """
        Handles reports for either a cluster or a self-help group based on entity_type.
        
        entity_type: 'cluster' or 'group'
        entity_id: ID of the cluster or group
        """
        if entity_type == 'cluster':
            try:
                entity = Cluster.objects.get(id=entity_id)
                groups = SelfHelpGroup.objects.filter(cluster=entity)
                members = Member.objects.filter(group__in=groups)
                entity_name = entity.cluster_name
                total_groups = groups.count()
            except Cluster.DoesNotExist:
                return Response({"error": "Cluster not found"}, status=status.HTTP_404_NOT_FOUND)
        elif entity_type == 'group':
            try:
                entity = SelfHelpGroup.objects.get(id=entity_id)
                members = Member.objects.filter(group=entity)
                entity_name = entity.group_name
                total_groups = None  
            except SelfHelpGroup.DoesNotExist:
                return Response({"error": "SelfHelpGroup not found"}, status=status.HTTP_404_NOT_FOUND)
        else:
            return Response({"error": "Invalid entity type. Use 'cluster' or 'group'."}, status=status.HTTP_400_BAD_REQUEST)

        max_loan_round = SixMonthData.objects.filter(member__in=members).aggregate(max_loan=Max('loan_amount_received_shg'))['max_loan']

        iga_capital_range = SixMonthData.objects.filter(member__in=members).aggregate(
            min_iga=Min('iga_capital'), max_iga=Max('iga_capital')
        )

        # Amount of loan received from other sources
        total_loan_other_sources = SixMonthData.objects.filter(member__in=members).aggregate(
            total_loan_other_sources=Sum('loan_amount_from_other_sources')
        )['total_loan_other_sources']

        # Amount of loan taken per category (purpose of loan)
        loan_by_purpose = SixMonthData.objects.filter(member__in=members).values('loan_purpose').annotate(
            total_loan=Sum('loan_amount_received_shg')
        )

        # Range of member’s regular saving
        savings_range = AnnualData.objects.filter(member__in=members).aggregate(
            min_savings=Min('total_savings'), max_savings=Max('total_savings')
        )
        
        # Prepare CSV data
        csv_data = [
            ['Entity', 'Total Members', 'Max Loan Round', 'Min IGA Capital', 'Max IGA Capital', 
             'Total Loan from Other Sources', 'Loan by Purpose', 'Min Savings', 'Max Savings'],
            [
                entity_name,
                members.count(),
                max_loan_round,
                iga_capital_range['min_iga'],
                iga_capital_range['max_iga'],
                total_loan_other_sources,
                ', '.join([f"{item['loan_purpose']}: {item['total_loan']}" for item in loan_by_purpose]),
                savings_range['min_savings'],
                savings_range['max_savings'],
            ],
        ]

        # Create the CSV response
        csv_response = HttpResponse(content_type='text/csv')
        csv_response['Content-Disposition'] = f'attachment; filename="{entity_name}_loan_saving_report.csv"'
        
        writer = csv.writer(csv_response)
        writer.writerows(csv_data)

        return csv_response


class MemberDataReportView(APIView):
    """
    API to fetch member-level report for a group, cluster, or a specific member.
    """

    def get(self, request, *args, **kwargs):
        try:
            # Determine the type of report based on URL parameters
            group_id = kwargs.get("group_id")
            cluster_id = kwargs.get("cluster_id")
            member_id = kwargs.get("member_id")

            if group_id:
                # Fetch members for the given group
                group = get_object_or_404(SelfHelpGroup, id=group_id)
                context = {"group_id": group_id}
                location = group.location
                members = Member.objects.filter(group=group)

            elif cluster_id:
                # Fetch members for the given cluster
                cluster = get_object_or_404(Cluster, id=cluster_id)
                groups = SelfHelpGroup.objects.filter(cluster=cluster)
                members = Member.objects.filter(group__in=groups)
                context = {"cluster_id": cluster_id}
                location =  cluster.location

            elif member_id:
                # Fetch a single member
                member = get_object_or_404(Member, id=member_id)
                members = [member]
                context = {"member_id": member_id} 
                location = member.group.location

            else:
                return Response(
                    {"error": "Invalid request. Provide either group_id, cluster_id, or member_id."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not members:
                return Response({"error": "No members found."}, status=status.HTTP_404_NOT_FOUND)

            # Prepare data
            data = self.get_member_data(members,location = location)

            # Generate CSV response
            return self.generate_csv_response(data)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get_member_data(self, members, location):
        """
        Helper method to fetch and aggregate member-level data.
        """
        data = []
        for member in members:
            data.append(self.get_single_member_data(member,location))
        return data

    def get_single_member_data(self, member,location):
        """
        Helper method to fetch data for a single member.
        """
        six_month_data = SixMonthData.objects.filter(member=member).order_by('-created_at').first()
        annual_data = AnnualData.objects.filter(member=member).order_by('-created_at').first()
        children_status = AnnualChildrenStatus.objects.filter(member=member).order_by('-created_at').first()

        total_household_size = annual_data.household_size if annual_data else None
        
        total_child_morbidity = (
            six_month_data.aggregate(
                morbidity=Sum(F("days_diarrhea_children") + F("days_other_illness_children"))
            )["morbidity"]
            if six_month_data != None
            else None
        )
        total_child_mortality = annual_data.mortality_children_under_5 if annual_data else None

        school_age_children = 0
        enrolled_children = 0

        if children_status:
            for i in range(1, 6):  # Assuming up to 5 children per member
                school_status = getattr(children_status, f"child_{i}_school_status", None)
                if school_status:
                    school_age_children += 1
                    if school_status == "enrolled":
                        enrolled_children += 1

        percentage_school_enrollment = (
            (enrolled_children / school_age_children) * 100 if school_age_children > 0 else None
        )

        return {
            "member_id": member.id,
            "member_name": member.first_name + " " + member.last_name,
            "location": location,
            "total_household_size": total_household_size,
            "average_meals_per_day": avg_meals_per_day,
            "total_child_morbidity": total_child_morbidity,
            "total_child_mortality": total_child_mortality,
            "percentage_school_enrollment": percentage_school_enrollment,
        }
    
    def generate_csv_response(self, data):
        """
        Generate CSV response from data.
        """
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="member_data_report.csv"'

        writer = csv.writer(response)
        headers = [
            "Member ID",
            "Member Name",
            "Location",
            "Total Household Size",
            "Average Meals Per Day",
            "Total Child Morbidity",
            "Total Child Mortality",
            "Percentage School Enrollment",
        ]
        writer.writerow(headers)

        for row in data:
            writer.writerow([
                row["member_id"],
                row["member_name"],
                row["location"],
                row["total_household_size"],
                row["average_meals_per_day"],
                row["total_child_morbidity"],
                row["total_child_mortality"],
                row["percentage_school_enrollment"],
            ])

        return response



class FacilitatorAnalyticsView(APIView):
    """
    Facilitator-level report, aggregated for a given facilitator.
    """
    def get(self, request, facilitator_id):
        
        try:
            weema_entity = WEEMAEntities.objects.get(id=facilitator_id)
        except WEEMAEntities.DoesNotExist:
            return Response({"error": "Facilitator not found"}, status=status.HTTP_404_NOT_FOUND)
        
        if weema_entity== None or weema_entity.user.user_type != "facilitator":
            return Response({"error": "User is not a facilitator"}, status=status.HTTP_403_FORBIDDEN)
        
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)


        # Get all groups and members in the cluster
        groups = SelfHelpGroup.objects.filter(facilitator_id=facilitator_id)
        members = Member.objects.filter(group__in=groups)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_shgs = groups.count()
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(avg=Avg('iga_capital'))['avg']

        return Response({
            'facilitator': weema_entity.user.first_name + " " + weema_entity.user.last_name, 
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_size': total_household_size,
            'total_savings': total_savings,
            'total_capital': total_capital,
            'total_loan_circulated': total_loan_circulated,
            'average_iga_capital': average_iga_capital,
        }, status=status.HTTP_200_OK)


class LocationLevelAnalyticsPDFView(APIView):
    """
    API View that compiles three location-level analytics reports (household, loan-saving, and group)
    into one PDF file with styled tables. The header row is bold and has a background color.
    Accepts optional query parameters: start_date, end_date, and cluster.
    """

    def get(self, request, *args, **kwargs):
        # Parse optional query parameters
        start_date_str = request.query_params.get('start_date', None)
        end_date_str = request.query_params.get('end_date', None)
        cluster = request.query_params.get('cluster', None)  # This might be an ID or a string
        hh_data = request.query_params.get('hh_data', None)
        shg_data = request.query_params.get('shg_data', None)
        member_data = request.query_params.get('member_data', None)
        region = request.query_params.get('region', None)
        zone = request.query_params.get('zone', None)
        woreda = request.query_params.get('woreda', None)

        # Parse dates if provided
        start_date = parse_datetime(start_date_str) if start_date_str else None
        end_date = parse_datetime(end_date_str) if end_date_str else None

        hh_report = None
        loan_saving_report = None
        group_report = None
        # Get the 2D array reports from the three functions
        if hh_data:
            hh_report = get_location_level_hh_report(start_date=start_date, end_date=end_date, cluster=cluster, region= region, zone = zone, woreda = woreda)
        if member_data:
            loan_saving_report = get_location_level_loan_saving_report(start_date=start_date, end_date=end_date, cluster=cluster, region= region, zone = zone, woreda = woreda)
        if shg_data:
            group_report = get_location_level_group_report(start_date=start_date, end_date=end_date, cluster=cluster, region= region, zone = zone, woreda = woreda)

        # Create a BytesIO buffer for the PDF
        # Create a buffer for PDF output
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), leftMargin=40, rightMargin=40, topMargin=0, bottomMargin=30)
        elements = []
        styles = getSampleStyleSheet()

        # Define a centered title style
        title_style = ParagraphStyle(
            'CenteredTitle',
            parent=styles['Heading2'],
            alignment=1,  # Centered
            spaceAfter=6  # Reduce space after the title
        )

        # Define an improved table style
        table_style = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#B6D7A8")),  # Light green header
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),  # Reduced font size for better fit
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('WORDWRAP', (0, 0), (-1, -1), True),
        ])

        # ======= Add HEADER with Logo, Company Name, Title & Date =======
        logo_left_path = os.path.join(settings.BASE_DIR, 'logo_real.png')  # Change to your actual logo path
        logo_right_path = logo_left_path  # Change to your actual logo path

        # Load logos
        logo_left = Image(logo_left_path, width=110, height=110)

        # Company Name & Report Details
        company_name = Paragraph("<b>WEEMA</b>", styles["Title"])
        report_title = Paragraph("<b>Self Help Group (SHG) Data Summary Report</b>", styles["Heading2"])
        report_date = Paragraph(f"Date of Report: {datetime.now().strftime('%Y-%m-%d')}", styles["Normal"])

        # Create Header Table
        header_data = [
            [logo_left],  # Row 1: Logos & Company Name
            [report_title],  # Row 2: Report Title
            [report_date]  # Row 3: Report Date
        ]

        header_table = Table(header_data, colWidths=[800])
        header_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor("#B6D7A8")),  # Light green background
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),  # Reduced font size for better fit
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F5F5")]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('WORDWRAP', (0, 0), (-1, -1), True),
        ]))

        # Add header table to the document
        elements.append(header_table)
        elements.append(Spacer(1, 12))  # Add some space after the header

        # ======= Add Reports =======
        def add_section(title, data):
            if not data:
                return
            elements.append(Paragraph(title, title_style))
            elements.append(Spacer(1, 6))
            table = Table(data)
            table.setStyle(table_style)
            elements.append(table)
            elements.append(Spacer(1, 12))# Add each report as a section
        if  hh_report: add_section("Member Household Report", hh_report)
        if loan_saving_report: add_section("Member Loan & Saving Report", loan_saving_report)
        if group_report: add_section("SHG Data Report", group_report)

        # Build the PDF document
        doc.build(elements)
        pdf = buffer.getvalue()
        buffer.close()

        return HttpResponse(pdf, content_type='application/pdf')



class LocationLevelReportView(APIView):
    """
    Location-level report, aggregated for a given cluster.
    """
    def get(self, request, location):
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Get all groups and members in the cluster
        groups = SelfHelpGroup.objects.filter(location=location)
        members = Member.objects.filter(group__in=groups)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_shgs = groups.count()
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(avg=Avg('iga_capital'))['avg']

        return Response({
            'location': location,
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_size': total_household_size,
            'total_savings': total_savings,
            'total_capital': total_capital,
            'total_loan_circulated': total_loan_circulated,
            'average_iga_capital': average_iga_capital,
        }, status=status.HTTP_200_OK)


class RegionLevelReportView(APIView):
    """
    Location-level report, aggregated for a given cluster.
    """
    def get(self, request, region):
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Get all groups and members in the cluster
        groups = SelfHelpGroup.objects.filter(region=region)
        members = Member.objects.filter(group__in=groups)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_shgs = groups.count()
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(avg=Avg('iga_capital'))['avg']

        return Response({
            'region': region,
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_size': total_household_size,
            'total_savings': total_savings,
            'total_capital': total_capital,
            'total_loan_circulated': total_loan_circulated,
            'average_iga_capital': average_iga_capital,
        }, status=status.HTTP_200_OK)


class ZoneLevelReportView(APIView):
    """
    Location-level report, aggregated for a given cluster.
    """
    def get(self, request, zone):
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Get all groups and members in the cluster
        groups = SelfHelpGroup.objects.filter(Zone=zone)
        members = Member.objects.filter(group__in=groups)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_shgs = groups.count()
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(avg=Avg('iga_capital'))['avg']

        return Response({
            'zone': zone,
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_size': total_household_size,
            'total_savings': total_savings,
            'total_capital': total_capital,
            'total_loan_circulated': total_loan_circulated,
            'average_iga_capital': average_iga_capital,
        }, status=status.HTTP_200_OK)

class WoredaLevelReportView(APIView):
    """
    Location-level report, aggregated for a given cluster.
    """
    def get(self, request, woreda):
        # Parsing date range parameters
        start_date = request.query_params.get('start_date', None)
        end_date = request.query_params.get('end_date', None)

        if start_date:
            start_date = parse_datetime(start_date)
        if end_date:
            end_date = parse_datetime(end_date)

        # Get all groups and members in the cluster
        groups = SelfHelpGroup.objects.filter(woreda=woreda)
        members = Member.objects.filter(group__in=groups)

        # Filtering data based on the time range
        filters = {}
        if start_date and end_date:
            filters['created_at__range'] = [start_date, end_date]

        # Aggregating data
        total_shgs = groups.count()
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total']
        total_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(total=Sum('total_savings'))['total']
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('iga_capital'))['total']
        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **filters).aggregate(total=Sum('loan_amount_received_shg'))['total']
        average_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(avg=Avg('iga_capital'))['avg']

        return Response({
            'woreda': woreda,
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_size': total_household_size,
            'total_savings': total_savings,
            'total_capital': total_capital,
            'total_loan_circulated': total_loan_circulated,
            'average_iga_capital': average_iga_capital,
        }, status=status.HTTP_200_OK)


class GroupFinancialSupportTotalAPIView(APIView):
    def get(self, request, *args, **kwargs):  
        cluster = request.query_params.get('cluster')
        shg = request.query_params.get('group_ids')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        facilitator = request.query_params.get('facilitator')

        shg_filters = Q()
        member_filters = Q()

        user = request.user
        user_type = getattr(user, "user_type", None)
        # if user.user_type == "super_admin" or user.user_type == "head_office_admin":
        #     return queryset
        
        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
           return Response({"error": "No WEEMA entity found for user."}, status=400)
        entity_id = entity.id


        # User-based access control
        if user_type == "facilitator":
            facilitated_groups = SelfHelpGroup.objects.filter(facilitator=entity_id)
            shg_filters &= Q(id__in=facilitated_groups.values_list('id', flat=True))
        elif user_type == "cluster_manager":
            managed_clusters = Cluster.objects.filter(cluster_manager=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
        elif user_type == "report_super_admin":
            managed_clusters = Cluster.objects.filter(office_level_admin=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
        # Super admin and head office admin: no restriction

        # Cluster/group filtering
        if cluster:
            shg_filters &= Q(cluster__id=cluster)
            if shg:
                shg_filters &= Q(id=shg)
        
        elif facilitator:
            # facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator).first()
            # facilitator_id = facilitator_entity.id if facilitator_entity else None
            # print("facilitator id", facilitator_id)
            shg_filters &= Q(facilitator=facilitator)
            member_filters &= Q(group__facilitator=facilitator)
            if shg:
                shg_filters &= Q(id=shg)
                member_filters &= Q(group__id=shg)
        # Region/zone/woreda filtering
        elif region:
            shg_filters &= Q(region__iexact=region)
            if zone:
                shg_filters &= Q(Zone__iexact=zone)
            if woreda:
                shg_filters &= Q(woreda__iexact=woreda)
        # Only date filtering (if no cluster or region)
        if start_date and end_date:
            shg_filters &= Q(created_at__range=[start_date, end_date])

        # Query filtered SHGs
        shgs = SelfHelpGroup.objects.filter(shg_filters)

        # Filter AnnualSelfHelpGroupData by SHGs
        queryset = AnnualSelfHelpGroupData.objects.filter(group__in=shgs)

        # Optional: filter by created_at date range on AnnualSelfHelpGroupData
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)

        # Aggregate the required fields
        data = queryset.aggregate(
            total_social_support_for_members=Sum('num_shg_members_social_support', default=0),
            total_social_support_for_outside=Sum('num_people_outside_shg_social_support', default=0),
            total_community_needs_expenditure=Sum('other_social_need_amount', default=0),
            total_other_insurance_need=Sum('other_insurance_need_amount', default=0),
        )

        return Response(data, status=status.HTTP_200_OK)
       

class FilteredSummaryReportView(APIView):
    """
    Returns totals for SHGs, Members, Capital, Expenditure, and Household Number,
    filtered by cluster/group or region/zone/woreda, and/or date range.
    """

    def get(self, request):
        cluster = request.query_params.get('cluster')
        shg = request.query_params.get('group')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        facilitator = request.query_params.get('facilitator')

        shg_filters = Q()
        member_filters = Q()

        user = request.user
        # print(user)
        user_type = getattr(user, "user_type", None)
        # if user.user_type == "super_admin" or user.user_type == "head_office_admin":
        #     return queryset

        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
           return Response({"error": "No WEEMA entity found for user."}, status=400)
        entity_id = entity.id


        # User-based access control
        if user_type == "facilitator":
            facilitated_groups = SelfHelpGroup.objects.filter(facilitator=entity_id)
            shg_filters &= Q(id__in=facilitated_groups.values_list('id', flat=True))
            member_filters &= Q(group__in=facilitated_groups)
        elif user_type == "cluster_manager":
            managed_clusters = Cluster.objects.filter(cluster_manager=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
            member_filters &= Q(group__in=groups_in_clusters)
        elif user_type == "report_super_admin":
            managed_clusters = Cluster.objects.filter(office_level_admin=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
            member_filters &= Q(group__in=groups_in_clusters)
        # Super admin and head office admin: no restriction

        # Cluster/group filtering
        if cluster:
            shg_filters &= Q(cluster__id=cluster)
            member_filters &= Q(group__cluster__id=cluster)
        elif facilitator:
            # facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator).first()
            # facilitator_id = facilitator_entity.id if facilitator_entity else None
            # print("facilitator id", facilitator_id)
            shg_filters &= Q(facilitator__id=facilitator)
            member_filters &= Q(group__facilitator__id=facilitator)
        # Region/zone/woreda filtering
        elif region:
            shg_filters &= Q(region__iexact=region)
            member_filters &= Q(group__region__iexact=region)
            if zone:
                shg_filters &= Q(Zone__iexact=zone)
                member_filters &= Q(group__Zone__iexact=zone)
            if woreda:
                shg_filters &= Q(woreda__iexact=woreda)
                member_filters &= Q(group__woreda__iexact=woreda)
        # Only date filtering (if no cluster or region)
        if start_date and end_date:
            shg_filters &= Q(created_at__range=[start_date, end_date])
            member_filters &= Q(created_at__range=[start_date, end_date])
        
        if shg:
            shg_filters &= Q(id=shg)
            member_filters &= Q(group__id=shg)

        # Query filtered SHGs and Members
        shgs = SelfHelpGroup.objects.filter(shg_filters)
        members = Member.objects.filter(member_filters)

        # Totals
        total_shgs = shgs.count()
        total_members = members.count()
        total_household_size = members.aggregate(total=Sum('hh_size'))['total'] or 0

        # Capital and Expenditure from related tables, filtered by members
        annual_shg_data = AnnualSelfHelpGroupData.objects.filter(group__in=shgs)

        total_capital = annual_shg_data.aggregate(total=Sum('shg_capital'))['total'] or 0
        total_expenditure = annual_shg_data.aggregate(total=Sum('expenditure_social_savings'))['total'] or 0
                
        return Response({
            'total_shgs': total_shgs,
            'total_members': total_members,
            'total_household_number': total_household_size,
            'total_capital': total_capital,
            'total_expenditure': total_expenditure,
        }, status=status.HTTP_200_OK)
    
class FilteredMemberListAPIView(APIView):
    """
    Returns all member fields as JSON, filtered by cluster/group or region/zone/woreda, and/or date range,
    with user-type based access control.
    """

    def get(self, request):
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

        user = request.user
        user_type = getattr(user, "user_type", None)

        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
           return Response({"error": "No WEEMA entity found for user."}, status=400)
        entity_id = entity.id


        # User-based access control
        if user_type == "facilitator":
            facilitated_groups = SelfHelpGroup.objects.filter(facilitator=entity_id)
            shg_filters &= Q(id__in=facilitated_groups.values_list('id', flat=True))
            member_filters &= Q(group__in=facilitated_groups)
        elif user_type == "cluster_manager":
            managed_clusters = Cluster.objects.filter(cluster_manager=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
            member_filters &= Q(group__in=groups_in_clusters)
        elif user_type == "report_super_admin":
            managed_clusters = Cluster.objects.filter(office_level_admin=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
            member_filters &= Q(group__in=groups_in_clusters)
        # Super admin and head office admin: no restriction

        # Cluster/group filtering
        if cluster:
            shg_filters &= Q(cluster__id=cluster)
            member_filters &= Q(group__cluster__id=cluster)
            if shg:
                shg_filters &= Q(id=shg)
                member_filters &= Q(group__id=shg)

        elif facilitator:
            # facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator).first()
            # facilitator_id = facilitator_entity.id if facilitator_entity else None
            # print("facilitator id", facilitator_id)
            shg_filters &= Q(facilitator=facilitator)
            member_filters &= Q(group__facilitator=facilitator)
            if shg:
                shg_filters &= Q(id=shg)
                member_filters &= Q(group__id=shg)
        # Region/zone/woreda filtering
        elif region:
            shg_filters &= Q(region__iexact=region)
            member_filters &= Q(group__region__iexact=region)
            if zone:
                shg_filters &= Q(Zone__iexact=zone)
                member_filters &= Q(group__Zone__iexact=zone)
            if woreda:
                shg_filters &= Q(woreda__iexact=woreda)
                member_filters &= Q(group__woreda__iexact=woreda)
        # Only date filtering (if no cluster or region)
        if start_date and end_date:
            member_filters &= Q(created_at__range=[start_date, end_date])

        # Query filtered Members
        members = Member.objects.filter(member_filters).select_related('group')

        response_data = list(
            members.values(
                'id',
                'first_name',
                'last_name',
                'created_at',
                'group_id',
                'group__group_creation_date',  # This is the group's creation date
            )
        )

        for item in response_data:
            item['group_creation_date'] = item.pop('group__group_creation_date', None)

        return Response(response_data, status=status.HTTP_200_OK)
    
class FilteredSHGListAPIView(APIView):
    """
    Returns all SHG fields as JSON, filtered by cluster/group or region/zone/woreda, and/or date range,
    with user-type based access control.
    """

    def get(self, request):
        cluster = request.query_params.get('cluster')
        shg = request.query_params.get('group_ids')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        facilitator = request.query_params.get('facilitator')

        shg_filters = Q()
        # member_filters = Q()

        user = request.user
        user_type = getattr(user, "user_type", None)

        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
           return Response({"error": "No WEEMA entity found for user."}, status=400)
        
        entity_id = entity.id

        # User-based access control
        if user_type == "facilitator":
            facilitated_groups = SelfHelpGroup.objects.filter(facilitator=entity_id)
            shg_filters &= Q(id__in=facilitated_groups.values_list('id', flat=True))
        elif user_type == "cluster_manager":
            managed_clusters = Cluster.objects.filter(cluster_manager=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
        elif user_type == "report_super_admin":
            managed_clusters = Cluster.objects.filter(office_level_admin=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            shg_filters &= Q(id__in=groups_in_clusters.values_list('id', flat=True))
        # Super admin and head office admin: no restriction

        # Cluster/group filtering
        if cluster:
            shg_filters &= Q(cluster__id=cluster)
            if shg:
                shg_filters &= Q(id=shg)
        # Region/zone/woreda filtering
        elif facilitator:
            # facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator).first()
            # facilitator_id = facilitator_entity.id if facilitator_entity else None
            # print("facilitator id", facilitator_id)
            shg_filters &= Q(facilitator=facilitator)
            if shg:
                shg_filters &= Q(id=shg)
        elif region:
            shg_filters &= Q(region__iexact=region)
            if zone:
                shg_filters &= Q(Zone__iexact=zone)
            if woreda:
                shg_filters &= Q(woreda__iexact=woreda)
        # Only date filtering (if no cluster or region)
        if start_date and end_date:
            shg_filters &= Q(created_at__range=[start_date, end_date])

        # Query filtered Members
        shgs = SelfHelpGroup.objects.filter(shg_filters)

        # Serialize all fields 
        serializer = SelfHelpGroupSerializer(shgs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

# class DownloadFullDatabaseAPIView(APIView):
#     """
#     Endpoint to download all major tables as CSVs in a single ZIP file,
#     applying filters from query params to all tables.
#     """
#     def get(self, request):
#         # Collect filter params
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

#         # Cluster filtering (if cluster param given)
#         cluster_filters = Q()
#         if cluster:
#             cluster_filters &= Q(id=cluster)
#         clusters = Cluster.objects.filter(cluster_filters) if cluster else Cluster.objects.all()

#         # Create a BytesIO stream to hold the ZIP file
#         zip_buffer = BytesIO()

#         with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
#             # Helper to write a queryset to CSV and add to ZIP
#             def add_model_to_zip(queryset, filename, fields):
#                 csv_file = StringIO()
#                 writer = csv.writer(csv_file)
#                 writer.writerow(fields)
#                 for obj in queryset:
#                     row = [getattr(obj, field, '') for field in fields]
#                     writer.writerow(row)
#                 zip_file.writestr(filename, csv_file.getvalue().encode('utf-8'))

#             # Cluster
#             cluster_fields = [f.name for f in Cluster._meta.fields]
#             add_model_to_zip(clusters, 'clusters.csv', cluster_fields)

#             # SelfHelpGroup
#             shg_fields = [f.name for f in SelfHelpGroup._meta.fields]
#             add_model_to_zip(shgs, 'self_help_groups.csv', shg_fields)

#             # Member
#             member_fields = [f.name for f in Member._meta.fields]
#             add_model_to_zip(members, 'members.csv', member_fields)

#             # AnnualData
#             annual_fields = [f.name for f in AnnualData._meta.fields]
#             add_model_to_zip(annual_data, 'annual_data.csv', annual_fields)

#             # SixMonthData
#             six_month_fields = [f.name for f in SixMonthData._meta.fields]
#             add_model_to_zip(six_month_data, 'six_month_data.csv', six_month_fields)

#             # AnnualChildrenStatus
#             children_status_fields = [f.name for f in AnnualChildrenStatus._meta.fields]
#             add_model_to_zip(children_status, 'children_status.csv', children_status_fields)

#             # AnnualSelfHelpGroupData
#             group_status_fields = [f.name for f in AnnualSelfHelpGroupData._meta.fields]
#             add_model_to_zip(group_status, 'group_status.csv', group_status_fields)

#         zip_buffer.seek(0)
#         response = HttpResponse(zip_buffer, content_type='application/zip')
#         response['Content-Disposition'] = 'attachment; filename="full_database_export.zip"'
#         return response
class DownloadFullDatabaseAPIView(APIView):
    """
    Endpoint to download all major tables as Excel sheets in a single XLSX file,
    applying filters from query params to all tables.
    """
    MAX_RECORDS = 20000  # Limit records if no filters for safety

    def get(self, request):
        cluster = request.query_params.get('cluster')
        shg = request.query_params.get('self_help_group')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        facilitator = request.query_params.get('facilitator')  # This is WEEMAEntities.id

        shg_filters = Q()
        member_filters = Q()

        # SHG filtering logic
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

        # Get filtered SHGs
        shgs = SelfHelpGroup.objects.filter(shg_filters)

        # Member filtering logic (based on filtered SHGs)
        member_filters &= Q(group__in=shgs)
        if start_date and end_date:
            member_filters &= Q(created_at__range=[start_date, end_date])
        members = Member.objects.filter(member_filters)

        # AnnualData, SixMonthData, AnnualChildrenStatus, AnnualSelfHelpGroupData filter by members or SHGs
        annual_data = AnnualData.objects.filter(member__in=members)
        six_month_data = SixMonthData.objects.filter(member__in=members)
        children_status = AnnualChildrenStatus.objects.filter(member__in=members)
        group_status = AnnualSelfHelpGroupData.objects.filter(group__in=shgs)

        # Cluster filtering (if cluster param given)
        cluster_filters = Q()
        if cluster:
            cluster_filters &= Q(id=cluster)
        clusters = Cluster.objects.filter(cluster_filters) if cluster else Cluster.objects.all()

        # If no filters, limit records for safety/performance
        no_filters = not any([cluster, shg, region, zone, woreda, start_date, end_date, facilitator])
        record_limit = self.MAX_RECORDS if no_filters else None

        wb = Workbook()
        wb.remove(wb.active)  # Remove the default sheet

        header_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
        header_font = Font(bold=True)

        def add_model_to_sheet(queryset, sheet_name, fields):
            ws = wb.create_sheet(title=sheet_name)
            ws.append(fields)
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
            count = 0
            for obj in queryset.iterator(chunk_size=1000):
                if record_limit and count >= record_limit:
                    break
                row = []
                for field in fields:
                    value = getattr(obj, field, '')
                    # UUIDs
                    if isinstance(value, uuid.UUID):
                        value = str(value)
                    # Related model instances
                    elif isinstance(value, Model):
                        value = str(getattr(value, 'id', value))
                    # Lists, tuples, sets
                    elif isinstance(value, (list, tuple, set)):
                        value = ', '.join(str(v) for v in value)
                    # Datetime/time with timezone
                    elif isinstance(value, (datetime.datetime, datetime.time)):
                        if getattr(value, 'tzinfo', None) is not None:
                            value = value.replace(tzinfo=None)
                    # Decimal, float, int, bool
                    elif isinstance(value, (float, int, bool)):
                        value = str(value)
                    # None
                    elif value is None:
                        value = ''
                    # Fallback for other types
                    else:
                        try:
                            value = str(value)
                        except Exception:
                            value = repr(value)
                    row.append(value)
                ws.append(row)
                count += 1
            for i, _ in enumerate(fields, 1):
                ws.column_dimensions[get_column_letter(i)].width = 18

        # Cluster
        cluster_fields = [f.name for f in Cluster._meta.fields]
        add_model_to_sheet(clusters, 'Clusters', cluster_fields)

        # Facilitators Sheet (filtered by WEEMAEntities.id if facilitator param is present)
        facilitator_qs = WEEMAEntities.objects.filter(user__user_type='facilitator')
        if facilitator:
            facilitator_qs = facilitator_qs.filter(id=facilitator)
        facilitator_qs = facilitator_qs.select_related('user')
        ws_facilitator = wb.create_sheet(title='Facilitators')
        ws_facilitator.append([
            'facilitator_id', 'user_id', 'first_name', 'last_name', 'email', 'user_name'
        ])
        for cell in ws_facilitator[1]:
            cell.fill = header_fill
            cell.font = header_font
        for facilitator_obj in facilitator_qs.iterator(chunk_size=1000):
            row = [
                str(facilitator_obj.id),  # WEEMAEntities primary key
                str(facilitator_obj.user_id),  # Related CustomUser ID
                facilitator_obj.user.first_name if facilitator_obj.user else '',
                facilitator_obj.user.last_name if facilitator_obj.user else '',
                facilitator_obj.user.email if facilitator_obj.user else '',
                facilitator_obj.user.username if facilitator_obj.user else '',
            ]
            ws_facilitator.append(row)
        for i, _ in enumerate(ws_facilitator[1], 1):
            ws_facilitator.column_dimensions[get_column_letter(i)].width = 18

        # SelfHelpGroup
        shg_fields = [f.name for f in SelfHelpGroup._meta.fields]
        add_model_to_sheet(shgs, 'SelfHelpGroups', shg_fields)

        # Member
        member_fields = [f.name for f in Member._meta.fields]
        add_model_to_sheet(members, 'Members', member_fields)

        # AnnualData
        annual_fields = [f.name for f in AnnualData._meta.fields]
        add_model_to_sheet(annual_data, 'AnnualData', annual_fields)

        # SixMonthData
        six_month_fields = [f.name for f in SixMonthData._meta.fields]
        add_model_to_sheet(six_month_data, 'SixMonthData', six_month_fields)

        # AnnualChildrenStatus
        children_status_fields = [f.name for f in AnnualChildrenStatus._meta.fields]
        add_model_to_sheet(children_status, 'ChildrenStatus', children_status_fields)

        # AnnualSelfHelpGroupData
        group_status_fields = [f.name for f in AnnualSelfHelpGroupData._meta.fields]
        add_model_to_sheet(group_status, 'GroupStatus', group_status_fields)

        # Save workbook to BytesIO
        output = BytesIO()
        wb.save(output)
        output.seek(0)

        response = HttpResponse(
            output,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="full_database_export.xlsx"'
        if no_filters:
            response['X-Warning'] = f"Export limited to {self.MAX_RECORDS} records per table for performance."
        return response
        
class PPIScoreChartView(APIView):
    LOOKUP_TABLE = [
        ((0, 4), 74.8), ((5, 9), 74.8), ((10, 14), 57.4), ((15, 19), 52.2),
        ((20, 24), 47.0), ((25, 29), 36.5), ((30, 34), 31.8), ((35, 39), 25.8),
        ((40, 44), 16.1), ((45, 49), 12.3), ((50, 54), 11.9), ((55, 59), 8.4),
        ((60, 64), 4.5), ((65, 69), 3.1), ((70, 74), 2.7), ((75, 79), 1.4),
        ((80, 84), 0.9), ((85, 89), 0.9), ((90, 94), 0.0), ((95, 100), 0.0)
    ]

    def calculate_ppi_score(self, instance):
        score = 0

        # Q1: Region
        region_scores = {
            "Tigray": 2, "Afar": 6, "Amhara": 6, "Oromia": 12, "Somali": 0,
            "Benishangul Gumuz": 6, "SNNP": 0, "Central Ethiopia": 0,
            "South West": 0, "Gambela": 3, "Harar": 3, "Addis Ababa": 3,
            "Dire Dawa": 4
        }
        # score += region_scores.get(instance.region, 0)
        score += 0


        # Q2: Household size
        if instance.household_size <= 4:
            score += 11
        elif 5 <= instance.household_size <= 6:
            score += 6
        else:
            score += 0

        # Q3: Household members under 14
        if instance.family_size == 0:
            score += 10
        elif 1 <= instance.family_size <= 2:
            score += 6
        else:
            score += 0

        # Q4: Floor material
        floor_scores = {
            "Mud/Dung": 0,
            "Bamboo/Reed": 12,
            "Wood planks": 12,
            "Parquet or polished wood": 12,
            "Cement screed": 12,
            "Plastic tiles": 12,
            "Cement tiles": 12,
            "Brick tiles": 12,
            "Ceramic/Marble tiles": 12,
            "Other": 12,
        }
        score += floor_scores.get(instance.floor_material, 0)

        # Q5: Main light source
        light_scores = {
            "Electricity meter - Private": 7,
            "Electricity meter - Shared": 7,
            "Electricity from generator": 7,
            "Solar energy": 5,
            "Bio-gas": 5,
            "Flashlight, Rechargeable battery": 5,
            "Lantern, Lamp": 0,
            "Flashlight, Regular batteries": 5,
            "Lantern, covered flame": 0,
            "Lantern, uncovered flame": 0,
            "Candle/Wax": 0,
            "Firewood": 0,
            "Other": 0
        }
        score += light_scores.get(instance.main_light_source, 0)

        if instance.consumed_tomatoes == "yes":
            score += 9
        if instance.consumed_potatoes == "yes":
            score += 9
        if instance.consumed_tea == "yes":
            score += 11
        if instance.bought_soap == "yes":
            score += 9
        if instance.bought_charcoal == "yes":
            score += 10

        return score
    def get_likelihood(self, score):
        for (min_s, max_s), likelihood in self.LOOKUP_TABLE:
            if min_s <= score <= max_s:
                return likelihood
        return 0.0

    def get(self, request):

        print("request.user:", request.user)
        print("request.user.is_authenticated:", request.user.is_authenticated)
        print("request.auth:", getattr(request, "auth", None))
        print("user_type:", getattr(request.user, "user_type", None))
        
        cluster = request.query_params.get('cluster')
        shg = request.query_params.get('self_help_group')
        region = request.query_params.get('region')
        zone = request.query_params.get('zone')
        woreda = request.query_params.get('woreda')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        facilitator = request.query_params.get('facilitator')

        member_filters = Q()

        user = request.user
        user_type = getattr(user, "user_type", None)
        print("user: ", user.id)

        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
           return Response({"error": "No WEEMA entity found for user."}, status=400)
        print("weema: ", entity)
        entity_id = entity.id


        # User-based access control
        if user_type == "facilitator":
            facilitated_groups = SelfHelpGroup.objects.filter(facilitator=entity_id)
            member_filters &= Q(group__in=facilitated_groups)
        elif user_type == "cluster_manager":
            managed_clusters = Cluster.objects.filter(cluster_manager=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            member_filters &= Q(group__in=groups_in_clusters)
        elif user_type == "report_super_admin":
            managed_clusters = Cluster.objects.filter(office_level_admin=entity_id)
            groups_in_clusters = SelfHelpGroup.objects.filter(cluster__in=managed_clusters)
            member_filters &= Q(group__in=groups_in_clusters)
        # Super admin and head office admin: no restriction

        # Cluster/group filtering
        if cluster:
            member_filters &= Q(group__cluster__id=cluster)
            if shg:
                member_filters &= Q(group__id=shg)

        elif facilitator:
            member_filters &= Q(group__facilitator=facilitator)
            if shg:
                member_filters &= Q(group__id=shg)
        # Region/zone/woreda filtering
        elif region:
            member_filters &= Q(group__region__iexact=region)
            if zone:
                member_filters &= Q(group__Zone__iexact=zone)
            if woreda:
                member_filters &= Q(group__woreda__iexact=woreda)
        # Only date filtering (if no cluster or region)
        if start_date and end_date:
            member_filters &= Q(created_at__range=[start_date, end_date])

        # Query filtered Members
        members = Member.objects.filter(member_filters)
        annual_data = AnnualData.objects.filter(member__in=members)

        results = defaultdict(int)

        for instance in annual_data:
            score = self.calculate_ppi_score(instance)
            likelihood = self.get_likelihood(score)
            results[likelihood] += 1

        chart_data = [{"likelihood": k, "count": v} for k, v in sorted(results.items())]
        return Response({"scores": chart_data}, status=status.HTTP_200_OK)


class MPIView(APIView):
    """
    Returns multidimensional poverty metrics:
    H (headcount), A (intensity), MPI (composite index),
    dimension contributions, indicator deprivation rates,
    and distribution by number of deprivations.
    """

    def get(self, request, format=None):
        households = AnnualData.objects.all()
        total_households = households.count()
        if total_households == 0:
            return Response({"error": "No data available"}, status=404)

        poor_count = 0
        total_intensity = 0

        # Initialize dimension sums
        dimension_sums = {
            "education": 0,
            "health": 0,
            "standard_of_living": 0
        }

        # Initialize indicator deprivation counters
        indicator_deprivation = {
            "mpi_years_of_schooling": 0,
            "mpi_school_attendance": 0,
            "mpi_child_mortality": 0,
            "mpi_nutrition": 0,
            "mpi_electricity": 0,
            "mpi_water": 0,
            "mpi_sanitation": 0,
            "mpi_flooring": 0,
            "mpi_cooking_fuel": 0,
            "mpi_asset_ownership": 0
        }

        # Deprivation counts for distribution
        deprivation_counts = []

        for hh in households:
            mpi_score = 0
            deprivation_count = 0

            # EDUCATION (2 indicators, 1/6 each)
            edu = 0
            if hh.mpi_years_of_schooling == "no":
                mpi_score += 1/6
                edu += 1/6
                indicator_deprivation["mpi_years_of_schooling"] += 1
                deprivation_count += 1
            if hh.mpi_school_attendance == "no":
                mpi_score += 1/6
                edu += 1/6
                indicator_deprivation["mpi_school_attendance"] += 1
                deprivation_count += 1
            dimension_sums["education"] += edu

            # HEALTH (2 indicators, 1/6 each)
            health = 0
            if hh.mpi_child_mortality == "yes":
                mpi_score += 1/6
                health += 1/6
                indicator_deprivation["mpi_child_mortality"] += 1
                deprivation_count += 1
            if hh.mpi_nutrition == "yes":
                mpi_score += 1/6
                health += 1/6
                indicator_deprivation["mpi_nutrition"] += 1
                deprivation_count += 1
            dimension_sums["health"] += health

            # STANDARD OF LIVING (6 indicators, 1/18 each)
            sol = 0
            if hh.mpi_electricity == "no":
                mpi_score += 1/18
                sol += 1/18
                indicator_deprivation["mpi_electricity"] += 1
                deprivation_count += 1
            if hh.mpi_water == "no":
                mpi_score += 1/18
                sol += 1/18
                indicator_deprivation["mpi_water"] += 1
                deprivation_count += 1
            if hh.mpi_sanitation in ["shared_improved", "unimproved", "no_toilet"]:
                mpi_score += 1/18
                sol += 1/18
                indicator_deprivation["mpi_sanitation"] += 1
                deprivation_count += 1
            if hh.mpi_flooring == "earth_mud":
                mpi_score += 1/18
                sol += 1/18
                indicator_deprivation["mpi_flooring"] += 1
                deprivation_count += 1
            if hh.mpi_cooking_fuel == "firewood_charcoal_other":
                mpi_score += 1/18
                sol += 1/18
                indicator_deprivation["mpi_cooking_fuel"] += 1
                deprivation_count += 1
            if hh.mpi_asset_ownership == "owns_0_or_1":
                mpi_score += 1/18
                sol += 1/18
                indicator_deprivation["mpi_asset_ownership"] += 1
                deprivation_count += 1
            dimension_sums["standard_of_living"] += sol

            deprivation_counts.append(deprivation_count)

            if mpi_score >= 0.33:
                poor_count += 1
                total_intensity += mpi_score

        # Compute metrics
        H = poor_count / total_households
        A = total_intensity / poor_count if poor_count > 0 else 0
        MPI_composite = H * A

        # Compute dimension contributions among the poor
        dimension_contributions = {k: v / total_intensity if total_intensity > 0 else 0 for k, v in dimension_sums.items()}

        # Compute deprivation rate by indicator
        indicator_rates = {k: v / total_households for k, v in indicator_deprivation.items()}

        # Compute distribution by number of deprivations
        deprivation_distribution = dict(Counter(deprivation_counts))

        return Response({
            "H": round(H, 4),
            "A": round(A, 4),
            "MPI": round(MPI_composite, 4),
            "dimension_contributions": dimension_contributions,
            "indicator_deprivation_rates": indicator_rates,
            "deprivation_distribution": deprivation_distribution
        })
    

class MPIByRegionView(APIView):
    """
    Returns H, A, and MPI composite index values per region.
    """

    def get(self, request, format=None):
        data = AnnualData.objects.select_related("member__group").all()
        
        if not data.exists():
            return Response({"error": "No data available"}, status=404)

        # Organize households by region
        regions = defaultdict(list)
        for hh in data:
            region = hh.member.group.region if hh.member and hh.member.group else "Unknown"
            regions[region].append(hh)

        result = {}

        for region, households in regions.items():
            poor_count = 0
            total_intensity = 0

            for hh in households:
                mpi_score = 0

                # EDUCATION
                if hh.mpi_years_of_schooling == "no":
                    mpi_score += 1/6
                if hh.mpi_school_attendance == "no":
                    mpi_score += 1/6

                # HEALTH
                if hh.mpi_child_mortality == "yes":
                    mpi_score += 1/6
                if hh.mpi_nutrition == "yes":
                    mpi_score += 1/6

                # STANDARD OF LIVING
                if hh.mpi_electricity == "no":
                    mpi_score += 1/18
                if hh.mpi_water == "no":
                    mpi_score += 1/18
                if hh.mpi_sanitation in ["shared_improved", "unimproved", "no_toilet"]:
                    mpi_score += 1/18
                if hh.mpi_flooring == "earth_mud":
                    mpi_score += 1/18
                if hh.mpi_cooking_fuel == "firewood_charcoal_other":
                    mpi_score += 1/18
                if hh.mpi_asset_ownership == "owns_0_or_1":
                    mpi_score += 1/18

                if mpi_score >= 0.33:
                    poor_count += 1
                    total_intensity += mpi_score

            total_households = len(households)
            H = poor_count / total_households if total_households else 0
            A = total_intensity / poor_count if poor_count else 0
            MPI_composite = H * A

            result[region] = {
                "H": round(H, 4),
                "A": round(A, 4),
                "MPI": round(MPI_composite, 4),
                "total_households": total_households,
                "poor_households": poor_count
            }

        return Response(result)





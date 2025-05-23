from django.db.models import Sum, Max, Avg, DecimalField, F
from django.db.models.functions import Coalesce, Cast
from cluster_management.models import SelfHelpGroup, Member
from data_collection.models import AnnualData, SixMonthData, AnnualSelfHelpGroupData, AnnualSelfHelpGroupData
from django.utils.dateparse import parse_datetime
from django.utils.timezone import now
from dateutil.relativedelta import relativedelta
from datetime import timedelta
from user_management.models import WEEMAEntities
from rest_framework.response import Response

def get_location_level_graph_data(user, start_date=None, end_date=None, cluster=None, region=None, zone=None, woreda=None, facilitator=None, group=None):
    date_filters = {}

    queryset = SelfHelpGroup.objects.all()
    if start_date and end_date:
        queryset = queryset.filter(created_at__range=[start_date, end_date])
    if user.user_type in ["super_admin", "head_office_admin"]:
        groups_qs = queryset
    else:
        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
            return {"error": "No entity found for user."}
        entity_id = entity.id
        user_type = entity.user.user_type

        if user_type == "facilitator":
            groups_qs = queryset.filter(facilitator=entity_id)
        elif user_type == "cluster_manager":
            groups_qs = queryset.filter(cluster__cluster_manager=entity_id)
        elif user_type == "report_super_admin":
            groups_qs = queryset.filter(cluster__office_level_admin=entity_id)
        else:
            groups_qs = SelfHelpGroup.objects.none()

    group_field = 'region'
    if cluster:
        groups_qs = groups_qs.filter(cluster=cluster)
    if region:
        group_field = 'Zone'
        groups_qs = groups_qs.filter(region=region)
    if woreda:
        group_field = 'woreda'
        groups_qs = groups_qs.filter(woreda=woreda)
    if zone:
        group_field = 'woreda'
        groups_qs = groups_qs.filter(Zone=zone)
    if facilitator:
            # facilitator_user_id = facilitator
            # if facilitator_user_id:
            #     facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator_user_id).first()
            #     if facilitator_entity:
            #         facilitator_id = facilitator_entity.id
        groups_qs = groups_qs.filter(facilitator=facilitator)
    if group:
        groups_qs = groups_qs.filter(id=group)
      

    locations = (
        groups_qs
        .exclude(**{f"{group_field}__isnull": True})
        .exclude(**{f"{group_field}__exact": ""})
        .values_list(group_field, flat=True)
        .distinct()
    )

    results = {}

    for loc in locations:
        groups = groups_qs.filter(**{group_field: loc})
        total_groups = groups.count()
        members = Member.objects.filter(group__in=groups)
        total_members = members.count()

        total_savings = AnnualData.objects.filter(member__in=members, **date_filters).aggregate(
            total=Sum('total_savings')
        )['total'] or 0

        total_capital = SixMonthData.objects.filter(member__in=members, **date_filters).aggregate(
            total=Sum('iga_capital')
        )['total'] or 0

        total_loan_circulated = SixMonthData.objects.filter(member__in=members, **date_filters).aggregate(
            total=Sum('loan_amount_received_shg')
        )['total'] or 0

        max_loan_taken = SixMonthData.objects.filter(member__in=members, **date_filters).aggregate(
            maximum=Max('loan_amount_received_shg')
        )['maximum'] or 0

        total_loan_other_sources = SixMonthData.objects.filter(member__in=members, **date_filters).aggregate(
            total=Sum('loan_amount_from_other_sources')
        )['total'] or 0

        results[loc] = {
            "total_groups": total_groups,
            "total_members": total_members,
            "total_savings": total_savings,
            "total_capital": total_capital,
            "total_loan_circulated": total_loan_circulated,
            "max_loan_taken": max_loan_taken,
            "total_loan_other_sources": total_loan_other_sources,
        }

    return results


def get_group_level_financial_metrics(
    user, start_date=None, end_date=None, cluster=None, group_age=None, region=None, zone=None, woreda=None, facilitator=None, group=None
):
    # Build date filters if provided
    filters = {}
    if start_date and end_date:
        filters['created_at__range'] = [start_date, end_date]

    queryset = SelfHelpGroup.objects.all()

    # Apply user-based filtering
    print("user: ", user)
    if user.user_type in ["super_admin", "head_office_admin"]:
        groups_qs = queryset
    else:
        entity = WEEMAEntities.objects.filter(user_id=user.id).first()
        if not entity:
            return {"error": "No entity found for user."}
        entity_id = entity.id
        user_type = entity.user.user_type

        if user_type == "facilitator":
            groups_qs = queryset.filter(facilitator=entity_id)
        elif user_type == "cluster_manager":
            groups_qs = queryset.filter(cluster__cluster_manager=entity_id)
        elif user_type == "report_super_admin":
            groups_qs = queryset.filter(cluster__office_level_admin=entity_id)
        else:
            groups_qs = SelfHelpGroup.objects.none()

    # Apply additional filters
    if cluster:
        groups_qs = groups_qs.filter(cluster=cluster)
    if region:
        groups_qs = groups_qs.filter(region=region)
    if zone:
        groups_qs = groups_qs.filter(Zone=zone)
    if woreda:
        groups_qs = groups_qs.filter(woreda=woreda)
    if group:
        groups_qs = groups_qs.filter(id=group) 
    if facilitator:
        # facilitator_user_id = facilitator
        # if facilitator_user_id:
        #     facilitator_entity = WEEMAEntities.objects.filter(user_id=facilitator_user_id).first()
        #     if facilitator_entity:
        #         facilitator_id = facilitator_entity.id
        groups_qs = groups_qs.filter(facilitator=facilitator)
    if start_date and end_date:
        groups_qs = groups_qs.filter(created_at__range=[start_date, end_date])

    if group_age is not None:
        group_age = int(group_age)
        today = now().date()
        min_date = today - relativedelta(years=group_age + 1) + timedelta(days=1)
        max_date = today - relativedelta(years=group_age)
        groups_qs = groups_qs.filter(created_at__range=(min_date, max_date))

    results = {}

    for group in groups_qs:
        members = Member.objects.filter(group=group)

        # Aggregate monthly savings from AnnualData for these members.
        total_monthly_savings = AnnualData.objects.filter(member__in=members, **filters).aggregate(
            total=Sum('total_savings')
        )['total'] or 0

        # Convert monthly savings to weekly saving (if needed, adjust logic)
        weekly_saving = total_monthly_savings

        # Total Capital from SixMonthData: sum of iga_capital
        total_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(
            total=Sum('iga_capital')
        )['total'] or 0

        # Total Expenditure from AnnualSelfHelpGroupData: sum of expenditure_social_savings
        total_expenditure = AnnualSelfHelpGroupData.objects.filter(group=group, **filters).aggregate(
            total=Sum('expenditure_social_savings')
        )['total'] or 0

        # IGA Capital: average of iga_capital
        avg_iga_capital = SixMonthData.objects.filter(member__in=members, **filters).aggregate(
            avg=Avg('iga_capital')
        )['avg'] or 0

        # Approximate Monthly Income: average of approx_monthly_personal_income
        avg_monthly_income = SixMonthData.objects.filter(member__in=members, **filters).aggregate(
            avg=Avg('approx_monthly_personal_income')
        )['avg'] or 0

        results[group.group_name] = {
            "weekly_saving": round(weekly_saving, 2),
            "total_capital": round(total_capital, 2),
            "total_expenditure": round(total_expenditure, 2),
            "iga_capital": round(avg_iga_capital, 2),
            "approx_monthly_income": round(avg_monthly_income, 2)
        }

    return results

from data_collection.models import AnnualData, SixMonthData, AnnualChildrenStatus, AnnualSelfHelpGroupData
from datetime import timedelta
from django.utils import timezone

def deactivate_old_records():
    one_year_ago = timezone.now() - timedelta(days=365)
    for model in [AnnualData, SixMonthData, AnnualChildrenStatus, AnnualSelfHelpGroupData]:
        updated = model.objects.filter(is_active=True, created_at__lt=one_year_ago).update(is_active=False)
        print(f"{model.__name__}: {updated} records deactivated.") 
